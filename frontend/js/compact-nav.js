(function(){
'use strict';
function mount(){
 const sidebar=document.querySelector('.sidebar'), brand=sidebar?.querySelector('.brand'), nav=sidebar?.querySelector('nav');
 if(!brand || !nav || brand.dataset.compactBound)return;
 brand.dataset.compactBound='true';
 nav.id=nav.id||'agro-main-navigation';
 brand.setAttribute('role','button');brand.setAttribute('aria-controls',nav.id);brand.tabIndex=0;
 const root=document.documentElement, key='agrodecide.compactNavigation';
 let compact=false;try{compact=sessionStorage.getItem(key)==='true';}catch(_){}
 nav.querySelectorAll('a[data-page]').forEach(a=>{const label=a.textContent.trim().replace(/^[^\p{L}]+/u,'');a.setAttribute('aria-label',label);a.title=label;});
 function render(){
  root.dataset.agroFixedSidebar=String(getComputedStyle(sidebar).position==='fixed');
  root.dataset.agroCompact=String(compact);
  brand.setAttribute('aria-expanded',String(!compact));
  brand.setAttribute('aria-label',compact?'Agrodecide: ampliar navegación':'Agrodecide: compactar navegación');
  brand.title=compact?'Ampliar navegación':'Compactar navegación';
  try{sessionStorage.setItem(key,String(compact));}catch(_){}
 }
 function toggle(e){e.preventDefault();
  if(window.matchMedia('(max-width:850px)').matches && sidebar.dataset.mobileCollapsed==='true'){
   document.getElementById('agro-mobile-menu-toggle')?.click();compact=false;
  }else compact=!compact;
  render();
 }
 brand.addEventListener('click',toggle);
 brand.addEventListener('keydown',e=>{if(e.key===' '||e.key==='Enter'){if(!e.repeat)toggle(e);else e.preventDefault();}});
 window.addEventListener('resize',render);render();
}
if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
