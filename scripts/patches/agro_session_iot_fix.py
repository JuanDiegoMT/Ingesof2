from pathlib import Path
from datetime import datetime
import sys, shutil
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
app=root/'frontend/js/app.js'; iot=root/'frontend/js/iot_ui.js'; dash=root/'frontend/js/dashboard.js'
files={p:p.read_text(encoding='utf-8-sig') for p in (app,iot,dash)}
def change(p,old,new):
    if files[p].count(old)!=1: raise SystemExit(f'Unexpected version of {p.name}; no files changed. Anchor: {old[:70]}')
    files[p]=files[p].replace(old,new,1)
change(app,"  function logout(){generation++;", "  const sessionKey='agrodecide.v2.tab.token';\n  function storedToken(){try{return sessionStorage.getItem(sessionKey);}catch{return null;}}\n  function storeToken(token){try{if(token)sessionStorage.setItem(sessionKey,token);else sessionStorage.removeItem(sessionKey);}catch{}}\n  function logout(){storeToken(null);generation++;")
# Move the exact existing workspace loading logic into a reusable function.
s=files[app]; start=s.index("  $('form-login').addEventListener('submit',async e=>"); end=s.index("\n  $('btn-salir')",start); old=s[start:end]
marker="const gen=++generation;const [f,m]="; a=old.index(marker); b=old.index("}catch(err)",a); workspace=old[a:b]
new="""  async function openWorkspace(restored=false){
    active=true;$('contrasena').value='';$('vista-login').hidden=true;$('vista-app').hidden=false;
    window.dispatchEvent(new CustomEvent('agro:session',{detail:{active:true,restored}}));
    """+workspace+"""
  }
  $('form-login').addEventListener('submit',async e=>{
    e.preventDefault();const button=e.target.querySelector('[type="submit"]');button.disabled=true;$('login-msg').textContent='';
    try{await auth.iniciarSesion($('correo').value.trim(),$('contrasena').value);storeToken(http.getToken());await openWorkspace();}
    catch(err){$('login-msg').textContent=auth.mensaje||err.message;}
    finally{button.disabled=false;}
  });
  async function restoreSession(){
    const token=storedToken();if(!token)return;
    const button=$('form-login').querySelector('[type="submit"]');button.disabled=true;
    http.setToken(token);
    try{await http.get('/api/v2/auth/me');await openWorkspace(true);}
    catch(err){storeToken(null);http.setToken(null);$('login-msg').textContent='No se pudo restaurar la sesión. Inicia sesión nuevamente.';}
    finally{button.disabled=false;}
  }
  // Run after dashboard.js has registered its session event listener.
  window.addEventListener('DOMContentLoaded',restoreSession,{once:true});"""
change(app,old,new)
change(dash,"if(active){dialog.close();location.hash='sensores';}else login();", "if(active){dialog.close();if(!e.detail.restored)location.hash='sensores';}else login();")
change(iot,"  const status=el('p');status.setAttribute('role','status');panel.append(status);", "  const status=el('p');status.setAttribute('role','status');status.dataset.iotStatus='true';panel.append(status);\n  panel.addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.tagName==='INPUT'){e.preventDefault();}});")
change(iot,"observations.replaceChildren();});", "observations.replaceChildren();configureTime();});")
change(iot,"  for(const n of [moisture,temp,ph,newDepth,depth])n.step='0.01';", """  for(const n of [moisture,temp,ph,newDepth,depth])n.step='0.01';
  time.step='1';moisture.min='0';moisture.max='100';temp.min='-100';temp.max='100';ph.min='0';ph.max='14';
  const localTime=d=>new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,19);
  const deploymentStart=()=>Date.parse(String(deployments.find(s=>String(s.deployment_id)===dep.value)?.deployed_at??'').replace(' ','T'));
  function configureTime(){const start=deploymentStart();time.min=Number.isFinite(start)?localTime(new Date(Math.ceil(start/1000)*1000)):'';time.value=localTime(new Date(Math.max(Math.floor(Date.now()/1000)*1000,Number.isFinite(start)?Math.ceil(start/1000)*1000:0)));}
  configureTime();""")
change(iot,"if(!time.value)throw new Error('Ingrese fecha y hora.');return {observed_at:new Date(time.value).toISOString()", "if(!time.value)throw new Error('Ingrese fecha y hora.');const d=new Date(time.value),start=deploymentStart();if(!Number.isFinite(d.getTime())|| (Number.isFinite(start)&&d.getTime()<start))throw new Error('La fecha debe ser igual o posterior al despliegue.');if([moisture,temp,ph].every(n=>n.value===''))throw new Error('Ingrese al menos una medición.');for(const n of [moisture,temp,ph])if(!n.checkValidity())throw new Error('Valor fuera de rango o precisión inválida.');return {observed_at:d.toISOString()")
change(iot,"time.value=new Date(d.getTime()-d.getTimezoneOffset()*60000).toISOString().slice(0,16);", "time.value=localTime(d);")
backup=root/('dashboard_fix_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
for p in files:
    dest=backup/p.relative_to(root);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
try:
    for p,s in files.items(): p.write_text(s,encoding='utf-8')
except Exception:
    for p in files: shutil.copy2(backup/p.relative_to(root),p)
    raise
print('Installed locally. Backup:',backup)
