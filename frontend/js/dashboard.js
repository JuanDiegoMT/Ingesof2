(() => {
  const $ = id => document.getElementById(id);
  const names = {inicio:'Inicio',fincas:'Mis fincas',sensores:'Sensores',mercado:'Mercado',asistente:'Asistente'};
  function route(){const page=location.hash.slice(1);const id=names[page]?page:'inicio';document.querySelectorAll('.page').forEach(el=>el.hidden=el.id!==id);document.querySelectorAll('[data-page]').forEach(a=>{a.classList.toggle('active',a.dataset.page===id);if(a.dataset.page===id)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current');});$('page-label').textContent=names[id];}
  window.addEventListener('hashchange',route);route();
  $('today').textContent=new Intl.DateTimeFormat('es-CO',{day:'numeric',month:'long',year:'numeric'}).format(new Date());
  const dialog=$('login-dialog');function login(){if(!$('vista-app').hidden){location.hash='sensores';return;}dialog.showModal();$('correo').focus();}
  ['open-login','account-button','sensor-login','sensor-signin'].forEach(id=>$(id).addEventListener('click',login));$('close-login').addEventListener('click',()=>dialog.close());
  window.addEventListener('agro:session',e=>{const active=e.detail.active;$('sensor-welcome').hidden=active;$('sensor-login').hidden=active;$('session-label').textContent=active?('Sesión iniciada · '+(e.detail.roles||[]).map(r=>r.charAt(0).toUpperCase()+r.slice(1)).join(', ')):'Vista de ejemplo';if(active){dialog.close();if(!e.detail.restored)location.hash='sensores';}else login();});
  $('motion-toggle').addEventListener('click',e=>{const paused=document.body.classList.toggle('pause-motion');e.currentTarget.textContent=paused?'Activar movimiento':'Pausar movimiento';e.currentTarget.setAttribute('aria-pressed',String(paused));});
  document.querySelectorAll('[data-question]').forEach(b=>b.addEventListener('click',()=>{$('chat-input').value=b.dataset.question;$('chat-input').focus();}));
  $('chat-form').addEventListener('submit',e=>{e.preventDefault();const text=$('chat-input').value.trim();if(!text)return;const question=document.createElement('p');question.className='question';question.textContent=text;const reply=document.createElement('p');reply.textContent='Consulta preparada. El servicio LLM aún no está conectado; no se ha enviado tu pregunta ni generado una respuesta. Puedes copiarla para usarla cuando el servicio esté disponible.';$('chat-log').append(question,reply);$('chat-input').value='';reply.scrollIntoView({block:'nearest'});});
})();
