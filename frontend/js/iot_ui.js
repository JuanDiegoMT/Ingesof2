(function(root){
'use strict';
function mount({host,http,farm,plots,sensors,refresh,current}){
  host.replaceChildren();
  const base='/api/v2/farms/'+encodeURIComponent(farm);
  const el=(tag,value)=>{const n=document.createElement(tag);if(value!==undefined)n.textContent=value;return n;};
  const panel=el('article');panel.className='panel';panel.dataset.iotPanel='true';host.append(panel);
  panel.append(el('h2','Gestionar dispositivos y mediciones'));
  const status=el('p');status.setAttribute('role','status');status.dataset.iotStatus='true';panel.append(status);
  panel.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.tagName==='INPUT'){e.preventDefault();}});
  const input=(label,type='text',value='')=>{const l=el('label',label),n=el('input');n.type=type;n.value=value;l.append(n);panel.append(l);return n;};
  const select=(label,options)=>{const l=el('label',label),n=el('select');for(const [v,t] of options){const o=el('option',t);o.value=v;n.append(o);}l.append(n);panel.append(l);return n;};
  let busy=false;
  const button=(label,fn)=>{const b=el('button',label);b.type='button';panel.append(b);b.addEventListener('click',async()=>{if(busy||!current())return;busy=true;panel.querySelectorAll('button').forEach(x=>x.disabled=true);status.textContent='Procesando…';try{await fn();if(current())status.textContent='Operación completada.';}catch(e){if(current())status.textContent=e.status===403?'403 · '+e.message:e.message;}finally{busy=false;panel.querySelectorAll('button').forEach(x=>x.disabled=false);}});return b;};
  const post=(path,body)=>http.request('POST',base+path,body),patch=(path,body)=>http.request('PATCH',base+path,body),del=path=>http.request('DELETE',base+path);
  const name=input('Nombre del nuevo dispositivo'),plot=select('Parcela',plots.map(p=>[p.plot_id,p.plot_name||p.plot_code])),depth=input('Profundidad (cm)','number','20'),type=select('Tipo de sensor',[]);
  http.get(base+'/devices').then(r=>{if(current())for(const t of r.sensor_types){const o=el('option',t.sensor_type_name);o.value=t.sensor_type_id;type.append(o);}}).catch(e=>{if(current())status.textContent=e.message;});
  button('Registrar dispositivo',async()=>{if(!name.value.trim()||!plot.value||!type.value||depth.value==='')throw new Error('Complete los campos.');await post('/devices',{name:name.value,plot_id:Number(plot.value),sensor_type_id:Number(type.value),depth_cm:Number(depth.value)});await refresh();});
  panel.append(el('hr'));
  const deployments=[...new Map(sensors.map(s=>[String(s.deployment_id),s])).values()];
  if(!deployments.length){panel.append(el('p','No hay despliegues activos.'));return;}
  const dep=select('Despliegue activo',deployments.map(s=>[s.deployment_id,s.device_name||s.device_code]));
  const path=()=>'/deployments/'+encodeURIComponent(dep.value);
  const newDepth=input('Nueva profundidad (cm)','number',String(deployments[0].depth_cm??''));
  dep.addEventListener('change',()=>{newDepth.value=deployments.find(s=>String(s.deployment_id)===dep.value)?.depth_cm??'';observations.replaceChildren();configureTime();});
  button('Actualizar profundidad',async()=>{if(newDepth.value==='')throw new Error('Ingrese profundidad.');await patch(path(),{depth_cm:Number(newDepth.value)});await refresh();});
  button('Retirar despliegue',async()=>{if(!confirm('¿Retirar este despliegue? Se conserva el histórico.'))return;await del(path());await refresh();});
  panel.append(el('hr'),el('h3','Mediciones manuales'));
  const observations=select('Observación existente',[]),time=input('Fecha y hora local','datetime-local'),moisture=input('Humedad (%)','number'),temp=input('Temperatura (°C)','number'),ph=input('pH','number');
  for(const n of [moisture,temp,ph,newDepth,depth])n.step='0.01';
  time.step='1';moisture.min='0';moisture.max='100';temp.min='-100';temp.max='100';ph.min='0';ph.max='14';
  const localTime=d=>new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19);
  const deploymentStart=()=>Date.parse(String(deployments.find(s=>String(s.deployment_id)===dep.value)?.deployed_at??'').replace(' ','T'));
  function configureTime(){const start=deploymentStart();time.min=Number.isFinite(start)?localTime(new Date(Math.ceil(start/1000)*1000)):'';time.value=localTime(new Date(Math.max(Math.floor(Date.now()/1000)*1000,Number.isFinite(start)?Math.ceil(start/1000)*1000:0)));}
  configureTime();
  const load=async()=>{const selected=dep.value,r=await http.get(base+path()+'/observations');if(!current()||dep.value!==selected)return;observations.replaceChildren();for(const row of r.items){const o=el('option',row.observed_at+' · #'+row.observation_id);o.value=row.observation_id;o.dataset.row=JSON.stringify(row);observations.append(o);}};
  const payload=()=>{if(!time.value)throw new Error('Ingrese fecha y hora.');const d=new Date(time.value),start=deploymentStart();if(!Number.isFinite(d.getTime())|| (Number.isFinite(start)&&d.getTime()<start))throw new Error('La fecha debe ser igual o posterior al despliegue.');if([moisture,temp,ph].every(n=>n.value===''))throw new Error('Ingrese al menos una medición.');for(const n of [moisture,temp,ph])if(!n.checkValidity())throw new Error('Valor fuera de rango o precisión inválida.');return {observed_at:d.toISOString(),soil_moisture_vwc_pct:moisture.value===''?null:Number(moisture.value),soil_temperature_c:temp.value===''?null:Number(temp.value),soil_ph_calibrated:ph.value===''?null:Number(ph.value)};};
  button('Consultar últimas 100 mediciones',load);
  button('Cargar medición seleccionada',async()=>{const o=observations.selectedOptions[0];if(!o)throw new Error('Consulte y seleccione una medición.');const r=JSON.parse(o.dataset.row),d=new Date(r.observed_at.replace(' ','T'));time.value=localTime(d);moisture.value=r.soil_moisture_vwc_pct??'';temp.value=r.soil_temperature_c??'';ph.value=r.soil_ph_calibrated??'';});
  button('Crear medición',async()=>{await post(path()+'/observations',payload());await refresh();});
  button('Corregir medición',async()=>{if(!observations.value)throw new Error('Seleccione una medición.');await patch(path()+'/observations/'+observations.value,payload());await refresh();});
  button('Eliminar medición',async()=>{if(!observations.value)throw new Error('Seleccione una medición.');if(!confirm('¿Eliminar definitivamente esta medición?'))return;await del(path()+'/observations/'+observations.value);await refresh();});
}
root.AgroIoT={mount};
})(globalThis);
