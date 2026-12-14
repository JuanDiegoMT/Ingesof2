/* Presentation only: keep a single DOM, API client, session and data state. */
(function () {
  'use strict';
  const media = window.matchMedia('(max-width: 850px), (max-width: 1000px) and (pointer: coarse)');
  function mount() {
    const header = document.querySelector('.topbar');
    const right = header.querySelector('.header-right');
    const session = document.getElementById('session-label');
    const farm = header.querySelector('select[aria-label="Finca activa"]');
    const theme = document.getElementById('agro-theme-toggle');
    const desktopBrand = document.querySelector('.sidebar > .brand');
    const brand = document.createElement('button');
    brand.type = 'button'; brand.className = 'mobile-brand';
    brand.setAttribute('aria-label', 'Agrodecide: cambiar navegación');
    brand.innerHTML = '<img src="assets/panda-logo.png" alt=""><span>Agrodecide</span>';
    brand.addEventListener('click', () => desktopBrand.click());
    header.prepend(brand);
    const slot = document.createElement('div'); slot.className = 'mobile-farm-slot'; header.append(slot);
    function render() {
      document.documentElement.dataset.agroLayout = media.matches ? 'mobile' : 'desktop';
      if (media.matches) {
        if (farm && farm.parentElement !== slot) slot.append(farm);
        if (theme && theme.parentElement !== right) right.insertBefore(theme, document.getElementById('account-button'));
      } else {
        if (farm && farm.parentElement !== right) right.insertBefore(farm, session);
        if (theme && theme.parentElement !== document.body) document.body.append(theme);
      }
    }
    function syncCompact() { brand.setAttribute('aria-expanded', String(document.documentElement.dataset.agroCompact !== 'true')); }
    new MutationObserver(syncCompact).observe(document.documentElement, { attributes: true, attributeFilter: ['data-agro-compact'] });
    syncCompact(); render();
    if (media.addEventListener) media.addEventListener('change', render); else media.addListener(render);
    window.addEventListener('hashchange', () => { if (media.matches) window.scrollTo(0, 0); });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mount, { once: true }); else mount();
})();

/* Native snap navigation. Reuses the existing views, forms and session events. */
(function () {
  'use strict';
  const order = ['inicio','fincas','sensores','mercado','asistente','cuenta'];
  const media = matchMedia('(max-width:850px), (max-width:1000px) and (pointer:coarse)');
  function mountSlides() {
    const main=document.getElementById('contenido'), dialog=document.getElementById('login-dialog');
    const login=document.getElementById('vista-login'), accountButton=document.getElementById('account-button');
    const account=document.createElement('section');account.id='cuenta';account.className='page mobile-account';
    account.innerHTML='<h1>Mi cuenta</h1><p class="mobile-session-summary" role="status"></p><div class="mobile-login-slot"></div><button type="button" class="mobile-logout">Cerrar sesión</button>';
    main.append(account);
    const showPassword=document.createElement('button');showPassword.type='button';showPassword.className='mobile-show-password';showPassword.textContent='Mostrar contraseña';showPassword.setAttribute('aria-pressed','false');document.getElementById('contrasena').after(showPassword);showPassword.addEventListener('click',()=>{const input=document.getElementById('contrasena');const show=input.type==='password';input.type=show?'text':'password';showPassword.textContent=show?'Ocultar contraseña':'Mostrar contraseña';showPassword.setAttribute('aria-pressed',String(show));});
    const pages=order.map(id=>document.getElementById(id));
    const anchors=pages.map(page=>{const anchor=document.createComment('mobile position');page.before(anchor);return anchor;});
    const track=document.createElement('div');track.className='mobile-slides';track.setAttribute('aria-label','Secciones de Agrodecide');
    const pager=document.createElement('div');pager.className='mobile-pager';
    pager.innerHTML='<button type="button" aria-label="Página anterior">← Anterior</button><span role="status" aria-live="polite"></span><button type="button" aria-label="Página siguiente">Siguiente →</button>';
    document.querySelector('.topbar').append(pager);
    const previous=pager.firstElementChild,next=pager.lastElementChild;
    let enabled=false,index=0,timer,editing=false;
    const selected=()=>Math.max(0,order.indexOf(location.hash.slice(1)));
    function session(){const active=!document.getElementById('vista-app').hidden;account.querySelector('.mobile-session-summary').textContent=active?(document.getElementById('correo').value||'Sesión autenticada'):'Inicia sesión para consultar tu información.';account.querySelector('.mobile-logout').hidden=!active;}
    function activate(i,updateHash=false){index=Math.max(0,Math.min(5,i));document.getElementById('page-label').textContent=['Inicio','Mis fincas','Sensores','Mercado','Asistente','Mi cuenta'][index];pages.forEach((page,n)=>{page.inert=n!==index;page.setAttribute('aria-hidden',String(n!==index));});previous.disabled=index===0;next.disabled=index===5;pager.querySelector('span').textContent=(index+1)+' de 6';session();if(updateHash&&location.hash!=='#'+order[index])location.hash=order[index];}
    function go(i){if(!enabled)return;activate(i,true);track.scrollTo({left:index*track.clientWidth,behavior:'auto'});}
    function route(){if(enabled)go(selected());}
    previous.addEventListener('click',()=>go(index-1));next.addEventListener('click',()=>go(index+1));
    account.querySelector('.mobile-logout').addEventListener('click',()=>document.getElementById('btn-salir').click());
    accountButton.addEventListener('click',event=>{if(enabled){event.preventDefault();event.stopImmediatePropagation();go(5);}},true);
    track.addEventListener('focusin',event=>{editing=event.target.matches('input,textarea,select,[contenteditable]');track.classList.toggle('editing',editing);});
    track.addEventListener('focusout',()=>{editing=false;track.classList.remove('editing');});
    track.addEventListener('scroll',()=>{clearTimeout(timer);timer=setTimeout(()=>{if(!enabled)return;const current=Math.round(track.scrollLeft/track.clientWidth);if(editing&&current!==index){track.scrollLeft=index*track.clientWidth;return;}activate(current,true);},140);},{passive:true});
    addEventListener('hashchange',route);
    addEventListener('agro:session',event=>{if(!enabled)return;session();if(!event.detail.active)go(5);});
    new MutationObserver(()=>{if(enabled&&dialog.open){dialog.close();go(5);}}).observe(dialog,{attributes:true,attributeFilter:['open']});
    function render(){if(media.matches===enabled)return;clearTimeout(timer);enabled=media.matches;
      if(enabled){main.prepend(track);pages.forEach(page=>track.append(page));account.querySelector('.mobile-login-slot').append(login);pager.hidden=false;go(selected());}
      else {pages.forEach((page,i)=>{anchors[i].after(page);page.inert=false;page.removeAttribute('aria-hidden');page.hidden=page.id!==(location.hash.slice(1)||'inicio');});dialog.append(login);document.getElementById('contrasena').type='password';track.remove();pager.hidden=true;}
    }
    const header=document.querySelector('.topbar');new ResizeObserver(()=>document.documentElement.style.setProperty('--mobile-header-height',header.getBoundingClientRect().height+'px')).observe(header);
    if(media.addEventListener)media.addEventListener('change',render);else media.addListener(render);
    addEventListener('resize',()=>{if(enabled)track.scrollLeft=index*track.clientWidth;});
    render();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mountSlides,{once:true});else mountSlides();
})();

/* Shared presentation controls, using the existing loaded presentation entry. */
(function () {
 'use strict';
 function mountLandscape() {
  const workspace=document.querySelector('.workspace'),header=document.querySelector('.topbar');
  if(!workspace||!header||document.getElementById('landscape-controls'))return;
  const panel=document.createElement('details');panel.id='landscape-controls';panel.className='landscape-controls';
  panel.innerHTML='<summary>Mover paisaje</summary><div class="landscape-tools"><label>Encuadre<select aria-label="Encuadre del paisaje"><option value="finca">Finca y casa</option><option value="cultivos">Cultivos y suelo</option><option value="montanas">Montañas</option></select></label><div class="landscape-drag" tabindex="0" role="group" aria-label="Mover paisaje: arrastra o usa las flechas del teclado">Arrastra aquí para mover el fondo</div><div class="landscape-arrows"><button type="button" data-pan="left" aria-label="Mover paisaje a la izquierda">←</button><button type="button" data-pan="up" aria-label="Mover paisaje hacia arriba">↑</button><button type="button" data-pan="down" aria-label="Mover paisaje hacia abajo">↓</button><button type="button" data-pan="right" aria-label="Mover paisaje a la derecha">→</button></div><label>Acercamiento<input aria-label="Acercamiento del paisaje" type="range" min="110" max="170" value="115" step="5"></label><button type="button" class="landscape-reset">Restablecer vista</button><p role="status" class="landscape-status">Paisaje ilustrativo. No es un mapa de tu finca.</p></div>';
  header.append(panel);
  let x=0,y=0,zoom=115,drag=null;
  const presets={finca:[0,0,115],cultivos:[-4,-7,145],montanas:[3,8,145]};
  const routePresets={inicio:'finca',fincas:'cultivos',sensores:'cultivos',mercado:'finca',asistente:'montanas',cuenta:'montanas'};
  const select=panel.querySelector('select'),range=panel.querySelector('input'),surface=panel.querySelector('.landscape-drag');
  function apply(){x=Math.max(-12,Math.min(12,x));y=Math.max(-12,Math.min(12,y));workspace.style.setProperty('--landscape-x',x+'%');workspace.style.setProperty('--landscape-y',y+'%');workspace.style.setProperty('--landscape-zoom',zoom/100);range.value=zoom;panel.querySelector('.landscape-status').textContent='Paisaje ilustrativo · acercamiento '+zoom+' %. No es un mapa de tu finca.';}
  function preset(name){[x,y,zoom]=presets[name]||presets.finca;select.value=name;apply();}
  function route(){preset(routePresets[location.hash.slice(1)]||'finca');}
  function pan(direction){if(direction==='left')x-=2;if(direction==='right')x+=2;if(direction==='up')y-=2;if(direction==='down')y+=2;apply();}
  panel.querySelectorAll('[data-pan]').forEach(button=>button.addEventListener('click',()=>pan(button.dataset.pan)));
  select.addEventListener('change',()=>preset(select.value));range.addEventListener('input',()=>{zoom=Number(range.value);apply();});
  panel.querySelector('.landscape-reset').addEventListener('click',route);
  surface.addEventListener('pointerdown',event=>{if(event.button!==0)return;drag={id:event.pointerId,x:event.clientX,y:event.clientY,startX:x,startY:y};surface.setPointerCapture(event.pointerId);surface.classList.add('dragging');});
  surface.addEventListener('pointermove',event=>{if(!drag||drag.id!==event.pointerId)return;x=drag.startX+(event.clientX-drag.x)/15;y=drag.startY+(event.clientY-drag.y)/15;apply();});
  function release(){drag=null;surface.classList.remove('dragging');}
  surface.addEventListener('pointerup',release);surface.addEventListener('pointercancel',release);surface.addEventListener('lostpointercapture',release);
  surface.addEventListener('keydown',event=>{const direction={ArrowLeft:'left',ArrowRight:'right',ArrowUp:'up',ArrowDown:'down'}[event.key];if(direction){event.preventDefault();pan(direction);}});
  addEventListener('hashchange',route);route();
 }
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mountLandscape,{once:true});else mountLandscape();
})();

// Load the local 3D engine once; keep the existing static scene on failure.
import('./desktop/professional-environments.js').catch(error=>{console.warn('El entorno ilustrado no está disponible; se conserva la navegación y los datos.',error.message);});
