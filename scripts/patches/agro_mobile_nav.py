from pathlib import Path
from datetime import datetime
import sys, shutil, re

CSS = '''/* Mobile navigation only: desktop sidebar remains unchanged. */
#agro-mobile-menu-toggle { display: none; }
@media (max-width: 850px) {
  body { display:block !important; padding-left:0 !important; }
  .sidebar { position:relative !important; inset:auto !important; width:100% !important; max-width:none !important; min-width:0 !important; height:auto !important; min-height:0 !important; display:block !important; padding:10px 12px !important; box-sizing:border-box; overflow:visible !important; }
  .sidebar > .brand { display:inline-flex !important; align-items:center; max-width:calc(100% - 125px); font-size:1.1rem !important; }
  .sidebar > .eyebrow, .sidebar-bottom { display:none !important; }
  #agro-mobile-menu-toggle { display:inline-flex !important; align-items:center; justify-content:center; float:right; min-height:36px; padding:5px 9px; font-size:12px; border-radius:8px; cursor:pointer; }
  .sidebar nav { clear:both; display:grid !important; grid-template-columns:repeat(5,minmax(0,1fr)); gap:3px !important; width:100% !important; margin:10px 0 0 !important; padding:0 !important; overflow:visible !important; }
  .sidebar nav a[data-page] { display:flex !important; flex-direction:column; align-items:center; justify-content:center; text-align:center; gap:4px !important; padding:7px 0 !important; margin:0 !important; min-width:0; min-height:52px; font-size:clamp(9px,2.7vw,13px) !important; white-space:nowrap !important; line-height:1.25 !important; border-radius:8px; box-sizing:border-box; }
  .sidebar nav a[data-page] span { display:block !important; font-size:18px !important; margin:0 !important; width:auto !important; }
  .sidebar[data-mobile-collapsed="true"] nav { display:none !important; }
  .workspace { width:100% !important; min-width:0 !important; margin-left:0 !important; padding-left:0 !important; }
  .topbar { flex-wrap:wrap; min-width:0; }
  .header-right { flex-wrap:wrap; min-width:0; }
  #agro-theme-toggle { bottom:calc(12px + env(safe-area-inset-bottom, 0px)) !important; right:12px !important; }
  html[data-agro-theme="dark"] .sidebar nav a.active { background:#244a37 !important; color:#fff !important; }
}
'''
JS = '''(function(){
  'use strict';
  function mount(){
    const sidebar=document.querySelector('.sidebar');
    const nav=sidebar && sidebar.querySelector('nav');
    if(!nav || document.getElementById('agro-mobile-menu-toggle'))return;
    nav.id=nav.id || 'agro-main-navigation';
    const button=document.createElement('button');
    button.type='button';button.id='agro-mobile-menu-toggle';button.className='quiet';
    button.setAttribute('aria-controls',nav.id);
    const mobile=window.matchMedia('(max-width: 850px)');
    let collapsed=false;
    try{collapsed=sessionStorage.getItem('agrodecide.mobileMenu')==='hidden';}catch(_){}
    function render(){
      sidebar.dataset.mobileCollapsed=String(mobile.matches && collapsed);
      button.setAttribute('aria-expanded',String(!mobile.matches || !collapsed));
      button.textContent=collapsed?'☰ Mostrar menú':'⌃ Ocultar menú';
    }
    button.addEventListener('click',()=>{collapsed=!collapsed;try{sessionStorage.setItem('agrodecide.mobileMenu',collapsed?'hidden':'visible');}catch(_){}render();});
    sidebar.insertBefore(button,nav);
    if(mobile.addEventListener)mobile.addEventListener('change',render);else mobile.addListener(render);
    render();
  }
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
'''
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
front=root/'frontend'; html=front/'index.html'
if not html.is_file() or not (front/'css/styles.css').is_file():raise SystemExit('Run from the AgroDecide project root.')
s=html.read_text(encoding='utf-8-sig')
if not re.search(r'class=[\"\']sidebar[\"\']',s) or not all('data-page="'+p+'"' in s for p in ('inicio','fincas','sensores','mercado','asistente')) or '</head>' not in s:raise SystemExit('Unexpected navigation structure. No changes made.')
s=re.sub(r'<link\b[^>]*href=[\"\'][^\"\']*mobile-nav\.css(?:\?[^\"\']*)?[\"\'][^>]*>', '', s, flags=re.I)
s=re.sub(r'<script\b[^>]*src=[\"\'][^\"\']*mobile-nav\.js(?:\?[^\"\']*)?[\"\'][^>]*>\s*</script>', '', s, flags=re.I)
s=s.replace('</head>','<link rel="stylesheet" href="css/mobile-nav.css?v=1"><script defer src="js/mobile-nav.js?v=1"></script></head>',1)
files={html:s,front/'css/mobile-nav.css':CSS,front/'js/mobile-nav.js':JS}
backup=root/('mobile_nav_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
existing={p for p in files if p.exists()}
for p in existing:
    dest=backup/p.relative_to(root);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
try:
    for p,content in files.items():p.write_text(content,encoding='utf-8')
except Exception:
    for p in files:
        if p in existing:shutil.copy2(backup/p.relative_to(root),p)
        elif p.exists():p.unlink()
    raise
print('Mobile navigation installed locally. Backup:',backup)
print('No backend, database, authentication or GitHub changes.')
