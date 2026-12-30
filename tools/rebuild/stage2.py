"""Step 2. Extend the original catalogue UI and its existing data model."""
from pathlib import Path
import sys,re
from stage1 import need,put,HERE
def extend(target):
    root=Path(target);assets=root/'assets';ix=root/'index.html';file=assets/'site.js'
    t=ix.read_text();js=file.read_text()
    t=need(t,'<select data-bind="city" aria-label="Город">','''<label class="catalog-control" for="catalog-inst"><span>Учреждение</span><select id="catalog-inst" data-bind="institutionType"><option value="all">Все учреждения</option><option value="vuz">Вуз</option><option value="college">Колледж / техникум</option></select></label>
      <label class="catalog-control" for="catalog-subject"><span>Предмет ЕГЭ</span><select id="catalog-subject" data-bind="subject"><option value="all">Любой предмет</option></select></label>
      <select data-bind="city" aria-label="Город">''')
    t=need(t,'<h2>⭐ Избранное (<span id="favCount">0</span>)</h2>','<h2>Мои выбранные варианты <span class="fav-total">(<span id="favCount">0</span>)</span></h2>')
    t=need(t,'Перетаскивайте карточки, чтобы расставить приоритеты. Список хранится в вашем браузере.','Нажмите ☆ на карточке, чтобы добавить программу сюда. Отметьте ⇄ у двух или трёх вариантов, чтобы сравнить их. Избранное и сравнение сохраняются в этом браузере.')
    t=need(t,'<div id="mmenu">','<nav id="mmenu" aria-label="Мобильная навигация">')
    pos=t.index('<nav id="mmenu"');i=t.index('</div>',pos);t=t[:i]+'</nav>'+t[i+len('</div>'):]
    t=t.replace('id="drawer" role="dialog"', 'id="drawer" inert role="dialog"').replace('id="cmpModal" role="dialog"','id="cmpModal" inert role="dialog"')
    t=need(t,'<button id="backtop" aria-label','<button id="backtop" tabindex="-1" aria-label')
    t=need(t,'<div class="toolbar rv">','<div class="toolbar rv" role="search" aria-label="Подбор программ">')
    t=t.replace('placeholder="Программа, вуз, код…"','placeholder="Направление, учреждение, код…"')
    t=t.replace('<div class="chips" id="chips"></div>', '<div class="chips" id="chips" aria-label="Активные фильтры"></div>')
    js=need(js,"level:'all',sort:'rec'","level:'all',sort:'rec',institutionType:'all',subject:'all'",2)
    js=need(js,'state.programs=json.programs.map(normalize);','''state.programs=json.programs.map(normalize);
  // Identify the institution, not merely this programme's level: a university may offer СПО.
  const universities=new Set(state.programs.filter(p=>p.modes.includes('11_vuz')).map(p=>p.institution));
  state.programs.forEach(p=>{p.institutionType=universities.has(p.institution)?'vuz':'college'});
  const subjectSelect=$('#catalog-subject');
  [...new Set(state.programs.flatMap(p=>p.declaredSubjects))].sort((a,b)=>a.localeCompare(b,'ru')).forEach(s=>subjectSelect.add(new Option(s,s)));''')
    js=need(js,'o.hay=norm(o.title',"""o.declaredSubjects=o.modes.includes('11_vuz')&&Array.isArray(raw.requiredSubjects)?raw.requiredSubjects.flat().map(CLEAN).filter(Boolean):[];
  o.hay=norm(o.title""")
    js=need(js,'const f=state.filters,q=norm(f.q);',"const f=state.filters,terms=norm(f.q).split(/\\s+/u).filter(Boolean);")
    js=need(js,"if(q&&!p.hay.includes(q))return false;","""if(!terms.every(word=>p.hay.includes(word)))return false;
    if(f.institutionType!=='all'&&f.institutionType!==p.institutionType)return false;
    if(f.subject!=='all'&&!p.declaredSubjects.includes(f.subject))return false;""")
    js=need(js,"if(f.fund!=='all')chips.push", """if(f.institutionType!=='all')chips.push(['institutionType',f.institutionType==='vuz'?'Вуз':'Колледж / техникум']);
  if(f.subject!=='all')chips.push(['subject','ЕГЭ: '+f.subject]);
  if(f.fund!=='all')chips.push""")
    js=need(js,"'Убрать фильтр'","'Убрать фильтр'",js.count("'Убрать фильтр'"))
    js=need(js,"String(on));b.classList.remove('pop')","String(on));b.classList.remove('pop')")
    js=js.replace('[data-key="\'+key+\'"]','[data-key="\'+CSS.escape(key)+\'"]')
    js=need(js,'data-act="open" data-key="\'+esc(p.key)+\'" tabindex="0" role="button" aria-label="\'+esc(p.title)+\' — подробнее"', 'data-act="open" data-key="\'+esc(p.key)+\'" aria-label="\'+esc(p.title)+\'"')
    js=need(js,"<span class=\"more-link\">Подробнее<svg class=\"ic\" style=\"width:15px;height:15px\"><use href=\"#i-arrow\"/></svg></span>","<button type=\"button\" class=\"more-link\" data-act=\"open\" data-key=\"'+esc(p.key)+'\" aria-label=\"Подробнее: '+esc(p.title)+'\">Подробнее<svg aria-hidden=\"true\" class=\"ic\" style=\"width:15px;height:15px\"><use href=\"#i-arrow\"/></svg></button>")
    js=need(js,"$('#grid').addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.classList.contains('card'))openDrawer(e.target.dataset.key)});","")
    js=need(js,'''data-key="'+esc(p.key)+'" role="button" tabindex="0"><b>''','''data-key="'+esc(p.key)+'" type="button"><b>''')
    js=need(js,"<div class=\"fav-info\" data-act=\"fav-open\"","<button class=\"fav-info\" data-act=\"fav-open\"")
    js=need(js,"+esc(p.fundName)+'</span></div>'","+esc(p.fundName)+'</span></button>'")
    js=need(js,"$('#favList').addEventListener('keydown',e=>{const o=e.target.closest('[data-act=\"fav-open\"]');if(o&&e.key==='Enter')openDrawer(o.dataset.key)});","")
    js=need(js,'<span class="fav-ctl"><button class="iconbtn" data-act="fav-up"', '''<span class="fav-ctl"><button type="button" class="iconbtn sel-cmp" title="В сравнение" aria-label="В сравнение" data-act="fav-cmp" data-key="'+esc(p.key)+'" aria-pressed="'+state.compare.includes(p.key)+'"><svg aria-hidden="true" class="ic" style="width:16px;height:16px"><use href="#i-cmp"/></svg></button><button class="iconbtn" data-act="fav-up"''')
    js=need(js,"else if(a==='fav-up')moveFav(key,-1);", "else if(a==='fav-cmp')setCmp(key,!state.compare.includes(key));\n    else if(a==='fav-up')moveFav(key,-1);")
    js=need(js,"  renderTray();syncDrawerFoot();","""  store.set('pt_compare_v1',state.compare);
  $$('#favList [data-act="fav-cmp"]').filter(b=>b.dataset.key===key).forEach(b=>b.setAttribute('aria-pressed',String(on)));
  renderTray();syncDrawerFoot();""")
    js=need(js,"const favs=store.get('pt_favs_v1',[]);","""const compared=store.get('pt_compare_v1',[]);
  state.compare=Array.isArray(compared)?[...new Set(compared.filter(k=>state.byKey.has(k)))].slice(0,3):[];
  const favs=store.get('pt_favs_v1',[]);""")
    js=need(js,"  const ix=state.favs.indexOf(key);","  if(!state.byKey.has(key))return;\n  const ix=state.favs.indexOf(key);")
    js=need(js,"  const ix=state.compare.indexOf(key);","  if(!state.byKey.has(key))return;\n  const ix=state.compare.indexOf(key);")
    js=need(js,"function openCompare(){","let compareTrigger=null;\nfunction openCompare(){")
    js=need(js,"  $('#cmpCount').textContent=", """  if(!$('#cmpModal').classList.contains('open'))compareTrigger=document.activeElement;
  $('#cmpModal').inert=false;setModalBackground(true);
  $('#cmpCount').textContent=""")
    js=need(js,"function closeCompare(){$('#cmpModal').classList.remove('open');if(!$('#drawer').classList.contains('open')){$('#scrim').classList.remove('show');document.body.classList.remove('lock')}}","""function closeCompare(){
  $('#cmpModal').classList.remove('open');$('#cmpModal').inert=true;
  if(!$('#drawer').classList.contains('open')){$('#scrim').classList.remove('show');document.body.classList.remove('lock');setModalBackground(false)}
  focusBack(compareTrigger,$('#trayGo').disabled?$('#catalog-inst'):$('#trayGo'));compareTrigger=null;
}""")
    js=need(js,"drawerKey=key;lastFocus=document.activeElement;","drawerKey=key;lastFocus=document.activeElement;\n  $('#drawer').inert=false;setModalBackground(true);")
    js=need(js,"else if(act.dataset.act==='open')openDrawer(key);","""else if(act.dataset.act==='open'){
      const trigger=act.matches('article')?act.querySelector('.more-link'):act;
      trigger.focus({preventScroll:true});openDrawer(key);
    }""")
    js=need(js,"if(lastFocus&&lastFocus.focus)lastFocus.focus();","""$('#drawer').inert=true;if(!$('#cmpModal').classList.contains('open'))setModalBackground(false);
  focusBack(lastFocus,$('#search'));lastFocus=null;""")
    start=js.index("    +'<button class=\"btn btn-ghost btn-sm\" data-dr-copy=")
    stop=js.index('\n',start)
    js=js[:start]+"""    +'<div class="contact-tools">'+[['address','Скопировать адрес'],['contacts','Скопировать контакты']].filter(([k])=>hasContactText(p[k])).map(([k,label])=>'<button type="button" class="btn btn-ghost btn-sm" data-copy-kind="'+k+'"><svg aria-hidden="true" class="ic"><use href="#i-copy"/></svg>'+label+'</button>').join('')+'</div></div>';"""+js[stop:]
    a=js.index("  $('#drawerBody').addEventListener('click',e=>{");b=js.index("  $('#heroVisual').addEventListener",a)
    js=js[:a]+"""  $('#drawerBody').addEventListener('click',async e=>{
    const b=e.target.closest('[data-copy-kind]');if(!b)return;
    const p=state.byKey.get(drawerKey),k=b.dataset.copyKind;
    if(!p||!['address','contacts'].includes(k)||!hasContactText(p[k]))return;
    const ok=await copyContact(p[k],b);
    toast(ok?(k==='address'?'Адрес скопирован':'Контакты скопированы'):'Не удалось скопировать автоматически. Выделите текст в карточке и скопируйте вручную.',ok?'ok':'info');
  });
"""+js[b:]
    js=need(js,"$('#burger').addEventListener('click',()=>$('#mmenu').classList.toggle('open'));","""$('#burger').addEventListener('click',()=>setMenu(!$('#mmenu').classList.contains('open')));
  document.addEventListener('pointerdown',e=>{if(!e.target.closest('#mmenu,#burger'))setMenu(false)});
  matchMedia('(min-width:861px)').addEventListener('change',e=>{if(e.matches)setMenu(false)});""")
    js=js.replace("$('#mmenu').classList.remove('open')","setMenu(false)")
    js=need(js,"else setMenu(false);","else if($('#mmenu').classList.contains('open')){setMenu(false);$('#burger').focus()}")
    js=need(js,"if(e.key==='/'&&!/INPUT|TEXTAREA|SELECT/.test", "if(e.key==='/'&&!document.querySelector('#drawer.open,#cmpModal.open')&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!/INPUT|TEXTAREA|SELECT/.test")
    js=need(js,"    $('#backtop').classList.toggle('show',h.scrollTop>600);","    $('#backtop').classList.toggle('show',h.scrollTop>600);$('#backtop').tabIndex=h.scrollTop>600?0:-1;")
    js=need(js,"  addEventListener('scroll',()=>requestAnimationFrame(onScroll),{passive:true});", "  onScroll();addEventListener('scroll',()=>requestAnimationFrame(onScroll),{passive:true});")
    js=need(js,"  bindEvents();bindUpdater();refresh();initObservers();", "  bindEvents();bindUpdater();installDialogKeys();refresh();initObservers();")
    a=js.index('function bindEvents()')
    js=js[:a]+(HERE/'interactions.js').read_text()+'\n'+js[a:]
    # Match the actual source's abbreviation and don't claim the branch itself offers every programme.
    js=need(js,"'middle','ТТЭК им. Рогова'","'middle','ТТЭК им. А. Г. Рогова'")
    # Keep the original CSV content, quote *every* field (institution names contain quotes and semicolons).
    a=js.index('  const lines=[head.join(');b=js.index('  const blob=',a)
    js=js[:a]+"""  const quote=value=>'"'+String(value??'').replace(/"/g,'""')+'"';
  const lines=[head.map(quote).join(';')];
  rows.forEach(x=>{const p=x.p||x,ch=x.ch!==undefined?x.ch:computeChance(p);
    lines.push([p.code,p.title,p.institution,p.city,p.levelName,p.fundName,p.duration,p.budgetSeats,p.paidSeats,p.tuitionPerYear,p.hasDorm?'Есть':'Нет',
      p.thrBudget!=null?(p.isVuz?p.thrBudget:gpaStr(p.thrBudget)):'',
      p.thrPaid!=null?(p.isVuz?p.thrPaid:gpaStr(p.thrPaid)):'',
      ch?ch.mainPct:''].map(quote).join(';'));});
"""+js[b:]
    # Word-exported guide formerly recommended a different, incompatible service for the update button.
    g=root/'инструкция.html';s=g.read_text()
    s=s.replace('pip install fastapi uvicorn httpx beautifulsoup4','pip install httpx beautifulsoup4').replace('No module named \'fastapi\'', "No module named 'httpx'")
    s=re.sub(r'<p[^>]*>Команду <b>python fix_data.py</b>.*?</p>','',s,flags=re.S)
    s=s.replace('python fix_data.py<br>','').replace('python fix_data.py<br/>','')
    s=s.replace('</main>','''<section id="usage"><h2>5. Как выбрать программу</h2>
<p>Открой <a href="index.html#catalog">каталог</a>. Начни вводить название, код или учебное заведение. Тип учреждения, предмет ЕГЭ, город и параметры в «Подборе» можно сочетать. Предметы показаны по данным программ высшего образования; для СПО в каталоге используется аттестат. Крестик у метки снимает только один фильтр.</p>
<p>Звезда добавляет программу в <a href="index.html#favorites">«Мои выбранные варианты»</a>. Кнопка ⇄ отмечает до трёх программ; для сравнения нужны хотя бы две. Выбор сохраняется только в этом браузере и для этого адреса сайта. Не перемещай папку, если открываешь страницу двойным щелчком. При запрете хранилища браузером выбор действует только в этом сеансе.</p>
<p>Нажми «Подробнее», затем «Скопировать адрес» или «Скопировать контакты». Если браузер не позволит копирование, выдели текст в карточке вручную. Окно закрывается крестиком, щелчком по фону или Escape. На узком экране разделы находятся в меню; стрелка «Наверх» появляется после прокрутки.</p></section>
</main>''')
    put(g,s);put(ix,t);put(file,js);css=assets/'site.css';put(css,css.read_text()+(HERE/'stage2.css').read_text())
    print('Stage 2: institution/EGE filters, cross-word search, persistent comparisons, accessible selections and copy controls.')
if __name__=='__main__': extend(sys.argv[1])
