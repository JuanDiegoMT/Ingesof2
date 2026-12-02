"""Farm-scoped IoT writes using existing PostgreSQL tables."""
import re
import uuid
from datetime import datetime
from decimal import Decimal, InvalidOperation
import psycopg
from psycopg.rows import dict_row
from .dominio import ErrorAPI

ROUTE = re.compile(r'^/api/v2/farms/([1-9][0-9]*)/(devices|deployments)(?:/([1-9][0-9]*)(?:/(observations)(?:/([1-9][0-9]*))?)?)?$')

def fail(message, status=400):
    raise ErrorAPI(status, 'iot_invalid' if status==400 else 'iot_unavailable', message)

def number(value, low, high):
    try:
        if isinstance(value, bool): raise ValueError
        n=Decimal(str(value))
        if not n.is_finite() or not low<=n<=high: raise ValueError
        return n
    except (ValueError, InvalidOperation): fail('Valor numerico fuera de rango.')

def text(value):
    if not isinstance(value,str) or not 1<=len(value.strip())<=100: fail('Nombre requerido (1-100 caracteres).')
    return value.strip()

def timestamp(value):
    try:
        d=datetime.fromisoformat(value.replace('Z','+00:00'))
        if d.utcoffset() is None: raise ValueError
        return d
    except (AttributeError,ValueError,TypeError): fail('Fecha ISO-8601 con zona horaria requerida.')

def fields(body, required, optional=()):
    if not isinstance(body,dict) or not set(required)<=body.keys() or body.keys()-set(required)-set(optional): fail('Campos incorrectos.')

def handle(controller, user, env, method, path):
    m=ROUTE.fullmatch(path)
    if not m: return None
    farm,kind,ident,child,obs=m.groups(); farm=int(farm); ident=int(ident) if ident else None; obs=int(obs) if obs else None
    uid=user['user_id']
    with psycopg.connect(controller.database_dsn,row_factory=dict_row) as conn, conn.cursor() as cur:
        cur.execute('SELECT 1 FROM farm.farm_members WHERE farm_id=%s AND user_id=%s FOR SHARE',(farm,uid))
        if not cur.fetchone(): fail('Finca no accesible.',404)
        if kind=='devices' and ident is None and method=='POST':
            b=controller._json_body(env); fields(b,['plot_id','name','depth_cm','sensor_type_id'])
            for key in ('plot_id','sensor_type_id'):
                if type(b[key]) is not int or not 0<b[key]<2**63: fail('Identificador invalido.')
            cur.execute('SELECT 1 FROM farm.plots WHERE plot_id=%s AND farm_id=%s AND is_active FOR SHARE',(b['plot_id'],farm))
            if not cur.fetchone(): fail('Parcela no accesible.',404)
            cur.execute('SELECT 1 FROM monitor.sensor_types WHERE sensor_type_id=%s',(b['sensor_type_id'],))
            if not cur.fetchone(): fail('Tipo de sensor inexistente.')
            cur.execute('INSERT INTO monitor.devices(device_code,device_name) VALUES(%s,%s) RETURNING device_id',('WEB-'+uuid.uuid4().hex,text(b['name'])))
            did=cur.fetchone()['device_id']
            cur.execute('INSERT INTO monitor.sensors(device_id,sensor_type_id,installed_at) VALUES(%s,%s,now()) RETURNING sensor_id',(did,b['sensor_type_id']))
            sid=cur.fetchone()['sensor_id']
            cur.execute('INSERT INTO monitor.device_deployments(device_id,plot_id,sensor_depth_cm,deployed_at) VALUES(%s,%s,%s,now()) RETURNING deployment_id',(did,b['plot_id'],number(b['depth_cm'],0,9999)))
            return 201,dict(cur.fetchone(),device_id=did,sensor_id=sid)
        if kind=='devices' and ident is None and method=='GET':
            cur.execute('SELECT sensor_type_id,sensor_type_name FROM monitor.sensor_types ORDER BY sensor_type_id'); return 200,{'sensor_types':cur.fetchall()}
        if kind!='deployments' or ident is None: fail('Ruta no disponible.',404)
        cur.execute('''SELECT dd.*,d.device_name FROM monitor.device_deployments dd JOIN farm.plots p ON p.plot_id=dd.plot_id JOIN monitor.devices d ON d.device_id=dd.device_id WHERE dd.deployment_id=%s AND p.farm_id=%s FOR UPDATE OF dd''',(ident,farm))
        dep=cur.fetchone()
        if not dep: fail('Despliegue no accesible.',404)
        if not child:
            if method=='GET': return 200,dep
            if dep['removed_at'] is not None: fail('Despliegue retirado.',409)
            if method=='PATCH':
                b=controller._json_body(env); fields(b,['depth_cm'])
                cur.execute('UPDATE monitor.device_deployments SET sensor_depth_cm=%s WHERE deployment_id=%s RETURNING deployment_id,sensor_depth_cm',(number(b['depth_cm'],0,9999),ident)); return 200,cur.fetchone()
            if method=='DELETE':
                cur.execute('UPDATE monitor.device_deployments SET removed_at=now() WHERE deployment_id=%s',(ident,)); return 200,{'retired':True,'deployment_id':ident}
        else:
            if method=='GET':
                if obs:
                    cur.execute('SELECT * FROM iot.iot_observations WHERE deployment_id=%s AND observation_id=%s',(ident,obs)); row=cur.fetchone()
                    if not row: fail('Observacion no accesible.',404)
                    return 200,row
                cur.execute('SELECT * FROM iot.iot_observations WHERE deployment_id=%s ORDER BY observed_at DESC,observation_id DESC LIMIT 100',(ident,)); return 200,{'items':cur.fetchall()}
            if dep['removed_at'] is not None: fail('Despliegue retirado.',409)
            if obs:
                cur.execute('SELECT * FROM iot.iot_observations WHERE deployment_id=%s AND observation_id=%s FOR UPDATE',(ident,obs)); old=cur.fetchone()
                if not old: fail('Observacion no accesible.',404)
                if method=='DELETE':
                    cur.execute('DELETE FROM iot.iot_observations WHERE observation_id=%s',(obs,)); return 200,{'deleted':True}
            if (method=='POST' and not obs) or (method=='PATCH' and obs):
                b=controller._json_body(env); keys=['soil_moisture_vwc_pct','soil_temperature_c','soil_ph_calibrated']; fields(b,['observed_at',*keys]); dt=timestamp(b['observed_at']); vals=[number(b[k],lo,hi) if b[k] is not None else None for k,lo,hi in zip(keys,[0,-100,0],[100,100,14])]
                if all(v is None for v in vals): fail('Ingrese al menos una medicion.')
                if dep['deployed_at'] and dt<dep['deployed_at']: fail('Fecha anterior al despliegue.')
                cur.execute('SELECT 1 FROM iot.iot_observations WHERE deployment_id=%s AND observed_at=%s AND plant_id IS NOT DISTINCT FROM %s AND observation_id<>%s',(ident,dt,old['plant_id'] if obs else None,obs or 0))
                if cur.fetchone(): fail('Observacion duplicada.',409)
                if obs:
                    cur.execute('UPDATE iot.iot_observations SET observed_at=%s,soil_moisture_vwc_pct=%s,soil_temperature_c=%s,soil_ph_calibrated=%s WHERE observation_id=%s RETURNING observation_id',(dt,*vals,obs))
                else:
                    cur.execute('INSERT INTO iot.iot_observations(deployment_id,observed_at,soil_moisture_vwc_pct,soil_temperature_c,soil_ph_calibrated) VALUES(%s,%s,%s,%s,%s) RETURNING observation_id',(ident,dt,*vals))
                return (200 if obs else 201),cur.fetchone()
        fail('Metodo no permitido.',405)
