"""Step 1. Repair the unmodified, unpacked Tula admissions project in place."""
from pathlib import Path
import sys, shutil, json, re, zipfile
HERE=Path(__file__).resolve().parent
def need(s,old,new,n=1):
    if s.count(old)!=n: raise ValueError(f'Unexpected version: {old[:80]} ({s.count(old)} != {n})')
    return s.replace(old,new)
def put(p,s): p.write_text(s,encoding='utf-8',newline='\n')
def repair(target):
    root=Path(target).resolve(); ix=root/'index.html'; t=ix.read_text('utf-8-sig')
    raw=json.loads((root/'programs.json').read_text('utf-8-sig'))
    assets=root/'assets'; assets.mkdir(exist_ok=True)
    css=re.search(r'<style>(.*?)</style>',t,re.S).group(1)
    js=re.search(r'<script>(.*?)</script>',t,re.S).group(1)
    t=re.sub(r'<link rel="preconnect"[^>]+>\s*|<link href="https://fonts.googleapis.com/[^>]+>\s*','',t)
    t=re.sub(r'<style>.*?</style>','<link rel="stylesheet" href="assets/site.css">',t,flags=re.S)
    t=re.sub(r'<script>.*?</script>','<script src="assets/programs.snapshot.js"></script>\n<script src="assets/site.js"></script>',t,flags=re.S)
    t=t.replace('<main>','<main id="main-content">').replace('<nav id="topnav"', '<a class="skip-link" href="#main-content">К основному содержанию</a>\n<nav id="topnav"')
    t=t.replace('<button id="burger" aria-label="Меню">','<button type="button" id="burger" aria-label="Меню" aria-controls="mmenu" aria-expanded="false">')
    t=t.replace('<footer>','<footer>\n<div class="wrap guide-link"><a href="инструкция.html">Инструкция по запуску и использованию</a></div>')
    t=t.replace('<option value="all">Все города области</option>', '<option value="all">Все города области</option>')
    for k,n in [('city','Город'),('dorm','Общежитие'),('level','Уровень'),('sort','Сортировка')]:
        old=f'<label>{n}</label><select data-bind="{k}"'+(' id="citySel"' if k=='city' else '')+'>'
        t=need(t,old,f'<label for="wizard-{k}">{n}</label><select data-bind="{k}" id="wizard-{k}">')
    t=t.replace('<svg class="ic"', '<svg aria-hidden="true" class="ic"')
    t=t.replace('#citySel','#wizard-city')
    t=t.replace('<h3>Ничего не нашлось</h3>','<h3>Ничего не найдено</h3>')
    t=t.replace('<body>','<body>\n<noscript>Для подбора и просмотра каталога включите JavaScript в браузере.</noscript>',1)
    # Parse the supplied snapshot once; the data never leaves the device.
    js=need(js,"const tries=[];\n  if(location.protocol.startsWith('http'))tries.push('');\n  tries.push('http://127.0.0.1:8000');","const tries=upd.capable&&['http:','https:'].includes(location.protocol)?['']:[];")
    a=js.index('async function loadData()');b=js.index('(async function init()',a)
    js=js[:a]+"""async function loadData(){
  if (location.protocol === 'http:' || location.protocol === 'https:') {
    const ctrl = new AbortController(), timer = setTimeout(() => ctrl.abort(), 6000);
    try {
      const res = await fetch('programs.json', {signal:ctrl.signal, cache:'no-store'});
      if (!res.ok) throw new Error('catalog');
      const json = await res.json();
      if (!Array.isArray(json.programs) || !json.programs.length) throw new Error('data');
      upd.capable = res.headers.get('X-Tula-Catalog-Updater') === '1';
      return {json, demo:false};
    } catch (_) { /* A saved snapshot is also usable without a live server. */ }
    finally {clearTimeout(timer)}
  }
  const json=window.TulaAdmissionsSnapshot;
  return Array.isArray(json?.programs)&&json.programs.length ? {json, demo:false} : {json:buildSeed(),demo:true};
}
"""+js[b:]
    js=need(js,"const paidPass=pAv&&sum>=p.thrPaid;","const paidPass=pAv&&!missing.length&&sum>=p.thrPaid;")
    js=need(js,"state.favs=(store.get('pt_favs_v1',[])||[]).filter(k=>state.byKey.has(k));","const favs=store.get('pt_favs_v1',[]);state.favs=Array.isArray(favs)?[...new Set(favs.filter(k=>state.byKey.has(k)))]:[];")
    js=need(js,"if(saved){\n    state.traj=saved.traj||null;state.ege=saved.ege||{};state.gpa=clamp(+saved.gpa||4.2,3,5);\n    state.filters={...state.filters,...(saved.filters||{})};","""if(saved && typeof saved==='object' && !Array.isArray(saved)){
    state.traj=['9_spo','11_spo','11_vuz'].includes(saved.traj)?saved.traj:null;
    state.ege=Object.fromEntries(Object.entries(saved.ege&&typeof saved.ege==='object'?saved.ege:{}).filter(([k,v])=>SUBJECTS.includes(k)&&Number.isInteger(v)&&v>=0&&v<=100));
    state.gpa=Number.isFinite(saved.gpa)?clamp(saved.gpa,3,5):4.2;
    if(saved.filters && typeof saved.filters==='object'){
      const previous=saved.filters;
      Object.keys(state.filters).forEach(k=>{
        if(k==='q'){if(typeof previous.q==='string')state.filters.q=previous.q;return}
        if(k==='fund'){if(['all','budget','paid'].includes(previous.fund))state.filters.fund=previous.fund;return}
        const sel=document.querySelector('select[data-bind="'+k+'"]');
        if(sel && [...sel.options].some(o=>o.value===previous[k]))state.filters[k]=previous[k];
      });
    }""")
    js=need(js,"$('#resetAll').addEventListener('click',()=>{","$('#resetAll').addEventListener('click',()=>{\n    store.set('pt_saved_v1',null);")
    js=need(js,"state.filters.q=g.dataset.branch;refresh();toast('Показаны программы с отделением в г. '+g.dataset.branch,'info')","state.filters.city='all';state.filters.q=g.dataset.inst;refresh();toast('Программы организации: '+g.dataset.inst+'. Место обучения уточняйте у комиссии.','info')")
    js=need(js,"const cmd='python serve.py';","const cmd='python serve.py';")
    js=js.replace("$('#updStatus').textContent='нет сервера';","$('#updStatus').textContent='локальный каталог';",1)
    js=need(js,"$('#updCopy').hidden=false;$('#updOpen').hidden=false;$('#updRetry').hidden=false;","$('#updCopy').hidden=false;$('#updOpen').hidden=false;$('#updRetry').hidden=true;")
    js=need(js,"setReloadLabel('Перечитать programs.json');\n}", "setReloadLabel('Перечитать каталог');\n}")
    js=need(js,"$('#updCancel').addEventListener('click',()=>{","$('#updCancel').addEventListener('click',()=>{\n    if(!upd.running||!upd.server)return;")
    js=need(js,"if(!$('#cmpModal').classList.contains('open'))", "if(!$('#cmpModal').classList.contains('open'))",js.count("if(!$('#cmpModal').classList.contains('open'))"))
    js=js.replace('#citySel','#wizard-city')
    js=need(js,"$$('#egeGrid .subj').forEach(paintSubj);updateSum();\n  $('#aboutUpdated')","""$('#egeGrid').addEventListener('change',e=>{const i=e.target.closest('[data-subj-input]');if(i)i.value=state.ege[i.dataset.subjInput]||'';});
  $$('#egeGrid .subj').forEach(paintSubj);updateSum();
  $('#aboutUpdated')""")
    refresh="""window.TulaAdmissionsSnapshot="""+json.dumps(raw,ensure_ascii=False,separators=(',',':')).replace('\u2028','\\u2028').replace('\u2029','\\u2029')+';\n'
    put(assets/'programs.snapshot.js',refresh);put(assets/'site.js',js)
    shutil.copytree(HERE/'fonts',assets/'fonts',dirs_exist_ok=True)
    font="""@font-face{font-family:Manrope;src:url('fonts/Manrope_400Regular.ttf') format('truetype');font-weight:400 500;font-style:normal;font-display:swap}
@font-face{font-family:Manrope;src:url('fonts/Manrope_700Bold.ttf') format('truetype');font-weight:600 900;font-style:normal;font-display:swap}
"""
    css=css.replace("var(--font-d)","var(--font-d)").replace("'Unbounded',system-ui", "'Unbounded','Manrope',system-ui")
    put(assets/'site.css',font+css+ (HERE/'stage1.css').read_text())
    put(ix,t)
    old=[p for p in root.glob('*.html') if p!=ix]
    if len(old)!=1:raise ValueError('Expected one original instruction page')
    guide=root/'инструкция.html'
    if old[0]!=guide:old[0].rename(guide)
    g=guide.read_text('utf-8-sig')
    g=re.sub(r'^<html[^>]*>','<!doctype html>\n<html lang="ru">',g,count=1)
    g=re.sub(r'<!--\[if gte mso 9\]>.*?<!\[endif\]-->\s*','',g,flags=re.S)
    g=g.replace('<meta charset="utf-8">','<meta charset="utf-8">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n<meta name="description" content="Как открыть каталог вузов и колледжей Тульской области без сервера и как обновить локальную базу.">\n<link rel="icon" href="'+re.search(r'<link rel="icon" href="([^"]+)',t).group(1)+'">')
    g=g.replace('389 программ',str(len(raw['programs']))+' программы').replace('на встроенных демо-данных','с полным сохранённым каталогом')
    g=g.replace('python -m http.server 8000','python -m http.server 8000 --bind 127.0.0.1')
    g=g.replace('python server.py','python serve.py')
    g=g.replace('Все 5 файлов должны лежать в одной папке.', 'Сохрани исходную структуру папок архива. Для обновления используется serve.py, а для просмотра Python не нужен.')
    g=g.replace('</head>','<style>body{margin:0 auto;max-width:64rem;padding:clamp(10px,3vw,34px);box-sizing:border-box;overflow-wrap:anywhere}*,*:before,*:after{box-sizing:border-box}.guide-nav{margin:0 0 1rem}.guide-nav a{color:#2456a2;font-weight:bold}table{max-width:100%}@media(max-width:590px){body{font-size:11pt}h1{font-size:22pt}td,th{padding:5px!important;min-width:0}table{table-layout:fixed}img,svg{max-width:100%}}</style>\n</head>')
    g=g.replace('<body>','<body>\n<nav class="guide-nav" aria-label="Навигация"><a href="index.html#catalog">← В каталог программ</a></nav>\n<main>')
    g=g.replace('</body>','</main>\n</body>')
    put(guide,g)
    py=root/'serve.py';ss=py.read_text();ss=need(ss,'if p in ("/programs.json", "/", "/index.html"):', 'if p == "/programs.json":\n            self.send_header("X-Tula-Catalog-Updater", "1")\n        if p in ("/programs.json", "/", "/index.html"):');put(py,ss)
    print('Stage 1: original data preserved;',len(raw['programs']),'offline records; repaired both pages and local assets.')
if __name__=='__main__':repair(sys.argv[1])
