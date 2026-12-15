(function(){
  'use strict';
  const $=id=>document.getElementById(id), {Agricola,number,stats}=AgroAgricola;
  let generation=0, farms=[], farmId=null, data=null, market=null, active=false;
  const http=new HttpClient(AgroConfig.BACKEND_URL,{onNoAutenticado:()=>{if(active) logout();}});
  const auth=new AuthService(http), service=new Agricola(http);
  const esc=v=>String(v??'—').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt=v=>number(v)===null?'—':new Intl.NumberFormat('es-CO',{maximumFractionDigits:2}).format(Number(v));
  const money=(v,c='COP')=>number(v)===null?'—':new Intl.NumberFormat('es-CO',{style:'currency',currency:c,maximumFractionDigits:2}).format(Number(v));
  const table=(heads,rows)=>rows.length?'<div class="table-wrap" style="overflow-x:auto"><table><thead><tr>'+heads.map(x=>'<th scope="col">'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(r=>'<tr>'+r.map((x,i)=>'<td data-label="'+esc(heads[i])+'">'+esc(x)+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>':'<p class="muted">No hay registros.</p>';
  const panel=(title,body)=>'<article class="panel"><h2>'+esc(title)+'</h2>'+body+'</article>';
  const metric=(label,value,note)=>'<article><p>'+esc(label)+'</p><strong>'+esc(value)+'</strong><span class="metric-foot">'+esc(note)+'</span></article>';
  function chart(rows,key,label,unit,dateKey){
    const pts=rows.map(r=>({x:Date.parse(String(r[dateKey]).replace(' ','T')),v:number(r[key]),date:r[dateKey]})).filter(p=>Number.isFinite(p.x)&&p.v!==null).sort((a,b)=>a.x-b.x);
    if(!pts.length)return '<p class="muted">No hay mediciones para graficar.</p>';
    const w=680,h=220,left=74,right=20,top=20,bottom=40;
    const min=Math.min(...pts.map(p=>p.v)),max=Math.max(...pts.map(p=>p.v)),lo=min===max?min-1:min,hi=min===max?max+1:max;
    const start=pts[0].x,end=pts[pts.length-1].x;
    const x=p=>start===end?(left+w-right)/2:left+(p.x-start)/(end-start)*(w-left-right);
    const y=v=>top+(hi-v)/(hi-lo)*(h-top-bottom);
    const grid=[lo,(lo+hi)/2,hi].map(v=>`<line x1="${left}" x2="${w-right}" y1="${y(v)}" y2="${y(v)}" stroke="#dbe5d7"/><text x="${left-8}" y="${y(v)+4}" text-anchor="end" font-size="12" fill="currentColor">${esc(fmt(v))}</text>`).join('');
    const points=pts.map(p=>`${x(p)},${y(p.v)}`).join(' ');
    return `<div style="overflow-x:auto"><svg viewBox="0 0 ${w} ${h}" style="width:100%;min-width:300px" role="img" aria-label="${esc(label+' '+unit)}">${grid}<polyline points="${points}" fill="none" stroke="#57845b" stroke-width="3"/>${pts.map(p=>`<circle cx="${x(p)}" cy="${y(p.v)}" r="4" fill="#57845b"><title>${esc(p.date)}: ${esc(fmt(p.v))} ${esc(unit)}</title></circle>`).join('')}<text x="${left}" y="${h-12}" font-size="12" fill="currentColor">${esc(String(pts[0].date).slice(0,10))}</text><text x="${w-right}" y="${h-12}" text-anchor="end" font-size="12" fill="currentColor">${esc(String(pts.at(-1).date).slice(0,10))}</text></svg></div><p class="muted small">${esc(label)} (${esc(unit)}) · ${pts.length} registros · mínimo ${esc(fmt(min))} · máximo ${esc(fmt(max))}</p>`;
  }
  // Retain the original hero, sidebar, navigation and chat; replace only placeholder data blocks.
  const home=$('inicio'), homeMetrics=home.querySelector('.metrics'), homeHeading=homeMetrics.previousElementSibling, homeChart=home.querySelector('.lower-grid .panel');
  const farmSection=$('fincas'), marketSection=$('mercado');
  farmSection.querySelector('.empty').remove(); marketSection.querySelector('.empty').remove();
  const farmContent=document.createElement('div'), marketContent=document.createElement('div');farmSection.append(farmContent);marketSection.append(marketContent);
  const selector=document.createElement('select');selector.setAttribute('aria-label','Finca activa');selector.style.maxWidth='260px';selector.hidden=true; $('session-label').before(selector);
  const history=document.createElement('div');$('lista-sensores').after(history);
  const crud=document.createElement('div');history.after(crud);
  // API v2 exposes sensor reads only. Do not route write actions into API v1.
  $('form-crear').closest('article').hidden=true; $('btn-registrar').hidden=true;
  function clear(){homeHeading.innerHTML='<h2>Una mirada a tu cultivo</h2><span class="example">Datos de PostgreSQL</span>';homeMetrics.innerHTML=metric('Humedad','—','Sin lectura')+metric('Temperatura','—','Sin lectura')+metric('Fincas','—','Inicia sesión');homeChart.innerHTML='<h2>Histórico de humedad</h2><p class="muted">Inicia sesión para consultar tus mediciones.</p>';farmContent.innerHTML=panel('Mis fincas','<p>Inicia sesión para consultar tus fincas.</p>');marketContent.innerHTML=panel('Mercado','<p>Inicia sesión para consultar precios históricos.</p>');$('lista-sensores').textContent='';history.textContent='';crud.replaceChildren();$('aviso-permiso').textContent='';selector.hidden=true;selector.replaceChildren();}
  clear();
  const sessionKey='agrodecide.v2.tab.token';
  function storedToken(){try{return sessionStorage.getItem(sessionKey);}catch{return null;}}
  function storeToken(token){try{if(token)sessionStorage.setItem(sessionKey,token);else sessionStorage.removeItem(sessionKey);}catch{}}
  function logout(){storeToken(null);generation++;active=false;farms=[];farmId=null;data=null;market=null;auth.cerrarSesion();$('vista-app').hidden=true;$('vista-login').hidden=false;$('contrasena').value='';clear();window.dispatchEvent(new CustomEvent('agro:session',{detail:{active:false}}));}
  function showMarket(r){const s=stats(r.items);marketContent.innerHTML=panel(r.product_name+' · '+r.market_name, '<p class="muted">'+esc(r.source)+' · Histórico, no cotización actual</p>'+(s?'<div class="metrics">'+metric('Último precio',money(s.latest),'COP/kg')+metric('Mínimo',money(s.min),'COP/kg')+metric('Máximo',money(s.max),'COP/kg')+'</div><p>Promedio: '+esc(money(s.mean))+' COP/kg</p>':'')+chart(r.items,'average_price_cop_kg','Precio semanal','COP/kg','start_date')+table(['Inicio','Fin','COP/kg','Página PDF'],r.items.map(x=>[x.start_date,x.end_date,fmt(x.average_price_cop_kg),x.source_pdf_page])));}
  function showFarm(){const f=farms.find(x=>String(x.farm_id)===String(farmId)); if(!f){farmContent.innerHTML=panel('Mis fincas','<p>No hay fincas asociadas.</p>');return;}
    farmContent.innerHTML=panel(f.farm_name,'<p>'+esc(f.description)+'</p>'+table(['Parcela','Área (ha)'],data.plots.map(p=>[p.plot_name||p.plot_code,p.area_hectares])))+panel('Ciclos de cultivo',table(['Cultivo','Variedad','Siembra','Estado'],data.cycles.map(c=>[c.crop_name,c.variety_name,c.planting_date,c.status])))+panel('Resumen financiero',table(['Moneda','Ingresos','Gastos','Utilidad'],(data.finance.totals_by_currency||[]).map(r=>[r.currency_code,money(r.income,r.currency_code),money(r.expenses,r.currency_code),money(r.profit,r.currency_code)])));
    const ss=data.sensors.slice().sort((a,b)=>String(b.last_observed_at||'').localeCompare(String(a.last_observed_at||''))), latest=ss.find(s=>s.last_observed_at);
    homeMetrics.innerHTML=metric('Humedad',latest&&number(latest.soil_moisture_vwc_pct)!==null?fmt(latest.soil_moisture_vwc_pct)+' %':'—',latest?'Última observación disponible':'Sin lectura')+metric('Temperatura',latest&&number(latest.soil_temperature_c)!==null?fmt(latest.soil_temperature_c)+' °C':'—',latest?'Última observación disponible':'Sin lectura')+metric('Fincas',farms.length,'Fincas asociadas');
    $('lista-sensores').innerHTML=table(['Dispositivo','Sensor','Parcela','Prof. cm','Humedad %','Temperatura °C','pH','Última lectura'],ss.map(s=>[s.device_name||s.device_code,s.sensor_type,s.plot_code,fmt(s.depth_cm),fmt(s.soil_moisture_vwc_pct),fmt(s.soil_temperature_c),fmt(s.soil_ph_calibrated),s.last_observed_at]));
    const crudGeneration=generation; AgroIoT.mount({host:crud,http,farm:farmId,plots:data.plots,sensors:ss,refresh:loadFarm,current:()=>active&&generation===crudGeneration});
    history.replaceChildren();homeChart.innerHTML='<h2>Histórico de humedad</h2><p class="muted">'+(ss.length?'Selecciona un sensor.':'No hay sensores desplegados en esta finca.')+'</p>';
    if(!ss.length)return;
    const select=document.createElement('select');select.setAttribute('aria-label','Sensor para histórico');for(const s of ss){const o=document.createElement('option');o.value=s.sensor_id;o.textContent=(s.device_name||s.device_code)+' · '+s.sensor_type;select.append(o);}const output=document.createElement('div');history.append(select,output);
    let request=0; const load=async()=>{const gen=generation,seq=++request,id=farmId;output.textContent='Cargando mediciones…';try{const rows=await service.observations(id,select.value);if(gen!==generation||seq!==request)return;const humidity=chart(rows,'soil_moisture_vwc_pct','Humedad','%','observed_at');output.innerHTML=panel('Humedad',humidity)+panel('Temperatura',chart(rows,'soil_temperature_c','Temperatura','°C','observed_at'))+panel('pH',chart(rows,'soil_ph_calibrated','pH','pH','observed_at'));homeChart.innerHTML='<h2>Histórico de humedad</h2>'+humidity;}catch(e){if(gen===generation&&seq===request)output.textContent=e.message;}};select.addEventListener('change',load);load();
  }
  async function loadFarm(){const gen=++generation;data=null;farmContent.textContent='Cargando finca…';$('lista-sensores').textContent='Cargando sensores…';history.replaceChildren();crud.replaceChildren();homeMetrics.innerHTML=metric('Humedad','—','Cargando')+metric('Temperatura','—','Cargando')+metric('Fincas',farms.length,'Fincas asociadas');homeChart.textContent='Cargando histórico…';if(farmId===null){farmContent.textContent='No hay fincas asociadas.';$('lista-sensores').textContent='No hay fincas asociadas.';homeChart.textContent='Sin mediciones.';return;}try{const r=await service.farm(farmId);if(gen!==generation)return;data=r;showFarm();}catch(e){if(gen!==generation)return;farmContent.textContent=e.message;$('lista-sensores').textContent=e.message;homeChart.textContent=e.message;}}
  selector.addEventListener('change',()=>{farmId=selector.value;loadFarm();});
  async function openWorkspace(restored=false){
    const profile=await http.get('/api/v2/auth/me');
    active=true;$('contrasena').value='';$('vista-login').hidden=true;$('vista-app').hidden=false;
    window.dispatchEvent(new CustomEvent('agro:session',{detail:{active:true,restored,roles:profile.roles||[]}}));
    const gen=++generation;const [f,m]=await Promise.allSettled([service.farms(),service.market()]);if(gen!==generation)return;if(m.status==='fulfilled'){market=m.value;showMarket(market);}else marketContent.textContent=m.reason.message;if(f.status==='fulfilled'){farms=f.value;selector.replaceChildren();for(const farm of farms){const o=document.createElement('option');o.value=farm.farm_id;o.textContent=farm.farm_name;selector.append(o);}selector.hidden=!farms.length;farmId=farms[0]?.farm_id??null;await loadFarm();}else{farmContent.textContent=f.reason.message;$('lista-sensores').textContent=f.reason.message;}
  }
  $('form-login').addEventListener('submit',async e=>{
    e.preventDefault();const button=e.target.querySelector('[type="submit"]');button.disabled=true;$('login-msg').textContent='';
    try{await auth.iniciarSesion($('correo').value.trim(),$('contrasena').value);storeToken(http.getToken());await openWorkspace();}
    catch(err){const message=auth.mensaje||err.message;storeToken(null);auth.cerrarSesion();$('login-msg').textContent=message;}
    finally{button.disabled=false;}
  });
  async function restoreSession(){
    const token=storedToken();if(!token)return;
    const button=$('form-login').querySelector('[type="submit"]');button.disabled=true;
    http.setToken(token);
    try{await openWorkspace(true);}
    catch(err){storeToken(null);http.setToken(null);$('login-msg').textContent='No se pudo restaurar la sesión. Inicia sesión nuevamente.';}
    finally{button.disabled=false;}
  }
  // Run after dashboard.js has registered its session event listener.
  window.addEventListener('DOMContentLoaded',restoreSession,{once:true});
  $('btn-salir').addEventListener('click',logout);
  $('form-crear').addEventListener('submit',e=>e.preventDefault());
})();
