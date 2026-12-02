from pathlib import Path
from datetime import datetime
import sys, shutil

CSS = r'''/* AgroDecide dark theme: isolated from light mode. */
#agro-theme-toggle { display:inline-flex; align-items:center; gap:.4rem; white-space:nowrap; border:1px solid currentColor; border-radius:999px; padding:.45rem .8rem; font:inherit; cursor:pointer; }
@media(max-width:600px){#agro-theme-toggle{font-size:.75rem;padding:.35rem .55rem}.header-right{flex-wrap:wrap;gap:.4rem}}
html[data-agro-theme="dark"] { color-scheme:dark; background:#080a09; color:#fff; }
html[data-agro-theme="dark"] body { background:#080a09 !important; color:#fff !important; }
html[data-agro-theme="dark"] :is(.workspace,main,.page,.topbar,.sidebar,footer,.sidebar-bottom) { background:#080a09 !important; color:#fff !important; border-color:#29352e !important; }
html[data-agro-theme="dark"] :is(.panel,.metrics article,.empty,.table-wrap,dialog,.chat-panel,.assistant-note,.add-sensor,.card) { background:#121715 !important; color:#fff !important; border-color:#29352e !important; box-shadow:none !important; }
html[data-agro-theme="dark"] :is(.hero,.hero-copy,.hero-art) { background:#11251a !important; color:#fff !important; }
html[data-agro-theme="dark"] :is(h1,h2,h3,h4,h5,h6,p,strong,small,label,span,th,td,li,a,.brand,.brand-dot,.metric-text,.breadcrumb,.date,.muted,.eyebrow,.example,.metric-foot,.art-caption,.chart-times,.chart-labels) { color:#fff !important; }
html[data-agro-theme="dark"] :is(.pill,.avatar,.brand-icon,.metric-icon,.spark) { background:#203a2a !important; color:#fff !important; border-color:#355741 !important; }
html[data-agro-theme="dark"] :is(button,.button) { background:#244a37 !important; color:#fff !important; border-color:#426950 !important; }
html[data-agro-theme="dark"] :is(button.secondary,button.quiet,.close,#agro-theme-toggle) { background:#171e19 !important; color:#fff !important; }
html[data-agro-theme="dark"] :is(button:hover,.button:hover,nav a:hover,nav a.active) { background:#315a40 !important; color:#fff !important; }
html[data-agro-theme="dark"] :is(input,select,textarea,option) { background:#0c100e !important; color:#fff !important; border-color:#3d4d42 !important; }
html[data-agro-theme="dark"] :is(input,textarea)::placeholder {color:#bbc6bd !important;opacity:1;}
html[data-agro-theme="dark"] :is(table,thead,tbody,tr,th,td,hr) { background:transparent !important; border-color:#344239 !important; }
html[data-agro-theme="dark"] :is(.meter,.chart,.chart-wrap,.question,.suggestions button) { background:#17251d !important; border-color:#344239 !important; color:#fff !important; }
html[data-agro-theme="dark"] .meter i {background:#8ed6a3 !important;}
html[data-agro-theme="dark"] svg[role="img"] text {fill:#fff !important;}
html[data-agro-theme="dark"] svg[role="img"] [stroke="#dbe5d7"] {stroke:#344239 !important;}
html[data-agro-theme="dark"] svg[role="img"] [stroke="#57845b"] {stroke:#8ed6a3 !important;}
html[data-agro-theme="dark"] svg[role="img"] [fill="#57845b"] {fill:#8ed6a3 !important;}
html[data-agro-theme="dark"] :is(.error,.error-state,[role="alert"]) {color:#ffaaaa !important;}
html[data-agro-theme="dark"] :focus-visible {outline:2px solid #a1e6b6;outline-offset:3px;}
html[data-agro-theme="dark"] dialog::backdrop {background:rgba(0,0,0,.75);}
'''
JS = r'''/* Theme only; no session, network or database changes. */
(function(){
  'use strict';
  const key='agrodecide.theme';
  let theme='dark';
  try { const saved=localStorage.getItem(key); if(saved==='light'||saved==='dark')theme=saved; } catch(_) {}
  const root=document.documentElement;
  function apply(){root.dataset.agroTheme=theme; const b=document.getElementById('agro-theme-toggle');if(b){b.textContent=theme==='dark'?'☀ Modo claro':'☾ Modo oscuro';b.setAttribute('aria-pressed',String(theme==='dark'));}const meta=document.querySelector('meta[name="theme-color"]');if(meta)meta.content=theme==='dark'?'#080a09':'#244a37';}
  apply();
  function mount(){if(document.getElementById('agro-theme-toggle'))return;const host=document.querySelector('.header-right');if(!host)return;const b=document.createElement('button');b.id='agro-theme-toggle';b.type='button';b.className='quiet';b.setAttribute('aria-label','Modo oscuro');b.addEventListener('click',()=>{theme=theme==='dark'?'light':'dark';try{localStorage.setItem(key,theme);}catch(_){}apply();});host.prepend(b);apply();}
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',mount,{once:true});else mount();
})();
'''
root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve()
html=root/'frontend/index.html'
css=root/'frontend/css/dark-mode.css'
js=root/'frontend/js/theme.js'
if not html.is_file() or not (root/'frontend/css/styles.css').is_file(): raise SystemExit('Run from the AgroDecide project root.')
source=html.read_text(encoding='utf-8-sig')
if 'class="header-right"' not in source or '</head>' not in source: raise SystemExit('Unexpected frontend HTML. No changes made.')
link='<link rel="stylesheet" href="css/dark-mode.css">'
script='<script src="js/theme.js"></script>'
if link not in source: source=source.replace('</head>',link+'</head>',1)
if script not in source: source=source.replace('</head>',script+'</head>',1)
files={html:source,css:CSS,js:JS}
backup=root/('dark_mode_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f'))
existing={p for p in files if p.exists()}
for p in existing:
    dest=backup/p.relative_to(root);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
try:
    for p,content in files.items(): p.write_text(content,encoding='utf-8')
except Exception:
    for p in files:
        if p in existing: shutil.copy2(backup/p.relative_to(root),p)
        elif p.exists(): p.unlink()
    raise
print('Dark mode installed locally. Backup:',backup)
print('No backend, database, authentication or GitHub changes.')
