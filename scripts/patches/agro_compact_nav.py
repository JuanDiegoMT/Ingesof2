from pathlib import Path
from datetime import datetime
import re, shutil, sys

CSS = '''/* Compact navigation; expanded mode retains existing CSS. */
.sidebar > .brand[role="button"] { cursor:pointer; }
.sidebar > .brand:focus-visible { outline:2px solid #8ed6a3; outline-offset:3px; }
html[data-agro-compact="true"] .sidebar nav a[data-page] { font-size:0 !important; gap:0 !important; justify-content:center !important; align-items:center !important; padding:8px !important; min-width:0 !important; }
html[data-agro-compact="true"] .sidebar nav a[data-page] > span { font-size:22px !important; line-height:1.2 !important; margin:0 !important; width:auto !important; }
@media(min-width:851px){
 html[data-agro-compact="true"] body { grid-template-columns:76px minmax(0,1fr) !important; }
 html[data-agro-compact="true"] .sidebar { width:76px !important; min-width:76px !important; max-width:76px !important; padding:12px 8px !important; box-sizing:border-box; overflow-x:hidden; }
 html[data-agro-compact="true"] .sidebar > .brand { justify-content:center; margin-inline:0 !important; }
 html[data-agro-compact="true"] .sidebar > .brand .agro-brand-name,
 html[data-agro-compact="true"] .sidebar > .eyebrow,
 html[data-agro-compact="true"] .sidebar-bottom .mini-plant,
 html[data-agro-compact="true"] .sidebar-bottom > p { display:none !important; }
 html[data-agro-compact="true"] .sidebar-bottom .quiet { font-size:10px !important; white-space:normal; padding:4px !important; }
 html[data-agro-compact="true"] .workspace { min-width:0 !important; width:auto !important; }
 html[data-agro-compact="true"][data-agro-fixed-sidebar="true"] .workspace { margin-left:76px !important; }
 html[data-agro-compact="true"][data-agro-fixed-sidebar="true"] body { padding-left:0 !important; }
}
@media(max-width:850px){
 html[data-agro-compact="true"] .sidebar nav a[data-page] { min-height:38px !important; padding:5px 0 !important; }
 html[data-agro-compact="true"] .sidebar nav { margin-top:5px !important; }
}
'''
JS = '''(function(){
'use strict';
function mount(){
 const sidebar=document.querySelector('.sidebar'), brand=sidebar?.querySelector('.brand'), nav=sidebar?.querySelector('nav');
 if(!brand || !nav || brand.dataset.compactBound)return;
 brand.dataset.compactBound='true';
 nav.id=nav.id||'agro-main-navigation';
 brand.setAttribute('role','button');brand.setAttribute('aria-controls',nav.id);brand.tabIndex=0;
 const root=document.documentElement, key='agrodecide.compactNavigation';
 let compact=false;try{compact=sessionStorage.getItem(key)==='true';}catch(_){}
 nav.querySelectorAll('a[data-page]').forEach(a=>{const label=a.textContent.trim().replace(/^[^\\p{L}]+/u,'');a.setAttribute('aria-label',label);a.title=label;});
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
'''
def main():
 root=Path(sys.argv[1] if len(sys.argv)>1 else '.').resolve(); front=root/'frontend'; html=front/'index.html'
 if not html.is_file(): raise SystemExit('Project frontend/index.html not found.')
 s=html.read_text(encoding='utf-8-sig')
 if not all(x in s for x in ['class="sidebar"','agro-panda-logo','</head>']+[f'data-page="{p}"' for p in ['inicio','fincas','sensores','mercado','asistente']]):raise SystemExit('Expected panda branding/navigation not found. No changes made.')
 for tag,attr,name in [('link','href','compact-nav.css'),('script','src','compact-nav.js')]:
  s=re.sub(r'<'+tag+r'\b[^>]*'+attr+r'=["\'][^"\']*'+re.escape(name)+r'(?:\?[^"\']*)?["\'][^>]*>'+ (r'\s*</script>' if tag=='script' else ''),'',s,flags=re.I)
 s=s.replace('</head>','<link rel="stylesheet" href="css/compact-nav.css?v=1"><script defer src="js/compact-nav.js?v=1"></script></head>',1)
 files={html:s,front/'css/compact-nav.css':CSS,front/'js/compact-nav.js':JS}
 backup=root/('compact_nav_backup_'+datetime.now().strftime('%Y%m%d_%H%M%S_%f')); existing={p for p in files if p.exists()}
 for p in existing:
  dest=backup/p.relative_to(root);dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(p,dest)
 try:
  for p,c in files.items():p.parent.mkdir(parents=True,exist_ok=True);p.write_text(c,encoding='utf-8')
 except Exception:
  for p in files:
   if p in existing:shutil.copy2(backup/p.relative_to(root),p)
   elif p.exists():p.unlink()
  raise
 print('Compact panda navigation installed locally. Backup:',backup)
if __name__=='__main__':main()
