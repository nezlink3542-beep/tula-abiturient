"""Functional and static checks. No calls to institution sites; all browser traffic stays local.

Usage: python tools/check_site.py [PROJECT_DIR] [--browser /path/to/chromium]
Prerequisites for QA only: Node, a Chromium browser, and Python packages
playwright, html5lib, tinycss2, lxml. The site itself needs none of them.
"""
from pathlib import Path
from collections import Counter
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse,unquote,urljoin
from contextlib import contextmanager
import argparse, csv, json, re, subprocess, threading, shutil, io, os, time
from lxml import html
import html5lib,tinycss2
from playwright.sync_api import sync_playwright, expect
def chk(cond,msg):
    if not cond:raise AssertionError(msg)
def static(root):
    ids={};resources=0; fragments=[];node=shutil.which('node')
    chk(node,'Node is required for JS validation')
    py_files=list(root.rglob('*.py'));js_files=list(root.rglob('*.js'))
    for p in py_files:compile(p.read_bytes(),str(p),'exec')
    for p in sorted(js_files):subprocess.run([node,'--check',str(p)],check=True)
    files=list(root.glob('*.html'))
    css_refs=[]
    def css_errors(seq):
        for o in seq:
            chk(o.type!='error',f'CSS line {o.source_line}: {getattr(o,"message","parse error")}')
            if o.type=='at-rule' and o.content is not None and o.lower_at_keyword in {'media','supports','keyframes','layer','container','document'}:
                css_errors(tinycss2.parse_rule_list(o.content,skip_comments=True,skip_whitespace=True))
            elif o.type in ('qualified-rule','at-rule') and o.content is not None:
                for d in tinycss2.parse_declaration_list(o.content,skip_comments=True,skip_whitespace=True):
                    chk(d.type!='error',f'CSS declaration at line {d.source_line}: {getattr(d,"message","")}'); css_tokens(getattr(d,'value',[]))
    def css_tokens(tokens):
        for token in tokens:
            if token.type=='url':css_refs.append(token.value)
            if token.type=='function' and token.lower_name=='url':
                val=next((t.value for t in token.arguments if t.type in ('string','url')),None)
                if val is not None:css_refs.append(val)
            chk(token.type!='error',f'CSS token at line {token.source_line}');css_tokens(getattr(token,'content',[]));css_tokens(getattr(token,'arguments',[]))
    for p in files:
        s=p.read_text();pr=html5lib.HTMLParser();pr.parse(s);chk(not pr.errors,f'HTML5 {p.name}: {pr.errors[:4]}')
        doc=html.fromstring(s);raw_ids=doc.xpath('//@id');chk(len(raw_ids)==len(set(raw_ids)),f'Duplicate IDs in {p.name}')
        ids[p.resolve()]=set(raw_ids)
        chk(doc.get('lang')=='ru' and doc.xpath('//title/text()') and doc.xpath('//meta[@name="description"]/@content') and doc.xpath('//meta[@name="viewport"]'),f'SEO {p}')
        chk(all(x.get('alt') is not None for x in doc.xpath('//img')),f'Image without alt in {p}')
        for n in doc.xpath('//*[@style]'):
            for d in tinycss2.parse_declaration_list(n.get('style'),skip_comments=True,skip_whitespace=True):chk(d.type!='error',f'Inline CSS {p}')
        for c in doc.xpath('//style/text()'):css_errors(tinycss2.parse_stylesheet(c,skip_comments=True,skip_whitespace=True))
        for attr in ('href','src'):
            for ref in doc.xpath(f'//@{attr}'):
                if not ref:continue
                u=urlparse(ref)
                if u.scheme or u.netloc: continue
                path=(p.parent/unquote(u.path)).resolve() if u.path else p.resolve()
                chk(path.is_file() and (path==root or root in path.parents),'Broken local path '+ref);resources+=1
                if u.fragment:fragments.append((p.name,path,u.fragment))
        if p.name=='index.html':
            chk(not doc.xpath('//script[not(@src)]|//link[contains(@href,"googleapis")]'),'Unexpected inline or remote app code')
    for p,path,f in fragments:chk(f in ids.get(path,set()),'Broken anchor '+p+'#'+f)
    css=(root/'assets/site.css').read_text();css_errors(tinycss2.parse_stylesheet(css,skip_whitespace=True,skip_comments=True))
    for ref in css_refs:
        if ref.startswith(('data:','#')):continue
        chk(not urlparse(ref).scheme and (root/'assets'/unquote(ref)).is_file(),'Broken CSS resource '+ref);resources+=1
    data=json.loads((root/'programs.json').read_text());raw=data['programs']
    snap=(root/'assets/programs.snapshot.js').read_text();s=json.loads(snap.removeprefix('window.TulaAdmissionsSnapshot=').strip().removesuffix(';'))
    chk(s==data,'Snapshot differs from programs.json')
    keys=[p['shortInst']+'|'+p['code'] for p in raw];chk(len(keys)==len(set(keys)),'Duplicate catalogue keys')
    for p in raw:
        chk(all(k in p for k in ['sourceUrl','scoresUrl','officialSite','variants','dataStatus']),'Missing source metadata')
        chk(isinstance(p['officialSite'],str) and urlparse(p['officialSite']).scheme in ('https','http'),'Invalid source URL')
        chk(p['sourceUrl'] is None or (isinstance(p['sourceUrl'],str) and urlparse(p['sourceUrl']).scheme in ('https','http')),'Invalid source URL')
        chk(p['scoresUrl'] is None or urlparse(p['scoresUrl']).scheme in ('https','http'),'Invalid scores URL')
        for f in ('budgetSeats','paidSeats','tuitionPerYear','minScoreBudget','minScorePaid','minGpaBudget','minGpaPaid'):
            if p.get(f) is None:continue
            e=p['facts'].get(f);chk(e and p[f]==e['value'] and e['url'] and e['year']==data['campaignYear']-int('Score' in f or 'Gpa' in f),'Unverified scalar: '+p['code']+f)
    chk(all(p.get('catalogueStatus')=='legacy-listing' for p in raw if 'РАНХиГС' in p['shortInst']),'Withdrawn HE programmes must stay archival')
    return data,{'html5_pages':len(files),'js_files':len(js_files),'python_files':len(py_files),'css_valid':True,'local_paths_and_anchors':resources,'unique_programmes':len(keys),'institutions':len({p['institution']for p in raw})}
class QuietHandler(SimpleHTTPRequestHandler):
 def log_message(self,*a):pass
@contextmanager
def server(root):
    srv=ThreadingHTTPServer(('127.0.0.1',0),partial(QuietHandler,directory=str(root)))
    thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
    try:yield 'http://127.0.0.1:'+str(srv.server_port)+'/'
    finally:srv.shutdown();srv.server_close();thread.join()
def browse(root,binary,data,base):
    raw=data['programs'];n=len(raw);errs=[];badreq=[];tests=[];requests=set();layouts=[]
    def done(name):
        tests.append(name);print(' OK',name,flush=True)
    def load(pg,url):
        pg.goto(url,wait_until='load');pg.wait_for_function('typeof state==="object"&&state.filtered.length>=0&&document.querySelector("#meta b")!==null')
        pg.evaluate('document.fonts.ready');chk(pg.locator('#meta b').inner_text().replace('\u00a0','')==str(n),'Initial count')
    def setup(pg):
        pg.set_default_timeout(4400)
        pg.on('pageerror',lambda e:errs.append(str(e)))
        pg.on('console',lambda m:errs.append(m.text) if m.type=='error' else None)
        pg.on('requestfailed',lambda r:badreq.append((r.url,r.failure)))
        pg.on('response',lambda r:badreq.append((r.url,r.status))if r.status>=400 else None)
        pg.on('request',lambda r:requests.add(r.url))
    def row_count(pg,num):expect(pg.locator('#meta b')).to_have_text(str(num))
    def clear(pg):
        pg.locator('#resetAll').click();row_count(pg,n)
    def in_bounds(pg,where,w):
        m=pg.evaluate("""() => ({view:innerWidth, doc:document.documentElement.scrollWidth, body:document.body.scrollWidth,
            out:[...document.querySelectorAll('.toolbar,.grid,.map-card,.chart,.step,.favitem,.fav-actions,.sec-head,.dr-foot,.contact-tools,.nav-inner,.brand,.btn,.seg,.city-panel,.f-grid,.fact,.fav-ctl')].filter(e=>!e.closest('[inert],.cmp-scroll') && e.getClientRects().length && getComputedStyle(e).visibility!=='hidden' && (e.getBoundingClientRect().right>innerWidth+1||e.getBoundingClientRect().left < -1)).map(e=>e.id||e.className).slice(0,8)})""")
        chk(m['view']==w and m['doc']<=w+1 and m['body']<=w+1 and not m['out'],f'Layout {where} / {w}: {m}')
    with sync_playwright() as pw:
        opts={'args':['--no-sandbox','--disable-dev-shm-usage','--disable-gpu']}
        if binary:opts['executable_path']=str(binary)
        br=pw.chromium.launch(**opts);version=br.version
        permitted_link={'url':None}
        context=br.new_context(viewport={'width':1280,'height':850},reduced_motion='reduce',permissions=['clipboard-read','clipboard-write'])
        def guard(route):
            u=urlparse(route.request.url)
            if u.scheme in {'file','data','blob','about'} or (u.scheme in {'http','https'} and u.hostname=='127.0.0.1' and u.port==urlparse(base).port):route.continue_()
            elif permitted_link['url'] and route.request.url.split('#')[0]==permitted_link['url'].split('#')[0]:
                route.fulfill(status=200,content_type='text/html',body='<title>Official link navigation QA</title>')
            else:badreq.append(('external',route.request.url));route.abort()
        context.route('**/*',guard)
        pg=context.new_page();setup(pg)
        for url in [(root/'index.html').as_uri(),urljoin(base,'index.html')]:
            load(pg,url);chk(pg.locator('#grid .card').count()==min(n,24),'Page size')
            chk(pg.evaluate('state.programs.length')==n,'Program list truncated')
            chk(pg.evaluate('new Set(state.programs.map(p=>p.institution)).size')==len({p['institution'] for p in raw}),'Institutions truncated')
            filters=pg.locator('#catalog-subject option').all_text_contents()
            real=sorted({str(s) for p in raw if '11_vuz' in p.get('modes',[]) for g in p.get('requiredSubjects',[]) for s in g})
            chk(set(filters[1:])==set(real),'Subject list not from source')
            pg.locator('#search').fill('несуществующийфакультет000777');row_count(pg,0);expect(pg.locator('#empty')).to_be_visible();expect(pg.locator('#empty h3')).to_have_text('Ничего не найдено')
            pg.locator('#emptyReset').click();row_count(pg,n);expect(pg.locator('#search')).to_have_value('')
            pg.locator('#moreBtn').click();chk(pg.locator('#grid .card').count()==min(48,n),'Load more')
            pg.locator('#grid .fav').first.click();expect(pg.locator('#favCount')).to_have_text('1')
            pg.reload();expect(pg.locator('#grid .fav').first).to_have_attribute('aria-pressed','true')
            pg.locator('#favList [data-act="fav-del"]').click();pg.reload();expect(pg.locator('#favCount')).to_have_text('0')
            help_link=pg.locator('.navlinks a[href="#about"]');help_link.click();expect(pg.locator('#about h2')).to_have_text('О сайте и источниках данных')
            chk('Госуслуг' in pg.locator('#about').inner_text(),'Missing access explanation')
            pg.locator('#search').fill('Лечебное дело ТулГУ');expect(pg.locator('#grid .card')).to_have_count(1)
            pg.locator('#grid .more-link').click();links=pg.locator('#drawerBody .source-actions a')
            chk(links.count()>=2,'Missing official source actions')
            destinations=links.evaluate_all("as=>as.map(a=>[a.href,a.target,a.rel])")
            chk(any('tulsu.ru/programs/31.05.01' in x[0] for x in destinations),'Missing direct programme link')
            chk(all(t=='_blank' and set(rel.split())=={'noopener','noreferrer'} for u,t,rel in destinations),'Unsafe external source link')
            permitted_link['url']=links.first.get_attribute('href')
            with context.expect_page() as pop:links.first.click()
            child=pop.value;child.wait_for_load_state('domcontentloaded')
            chk(child.url==permitted_link['url'] and child.evaluate("window.opener===null"),'New tab opened incorrect destination')
            child.close();permitted_link['url']=None
            pg.locator('#drawerBody .source-details summary').click()
            chk('245' in pg.locator('#drawerBody .evidence-row').first.inner_text() and '2026' in pg.locator('#drawerBody .source-details').inner_text(),'Missing tuition/year')
            pg.keyboard.press('Escape');clear(pg)
            done(('file://' if url.startswith('file:') else 'HTTP')+': полный каталог, поиск без результата, пагинация и избранное после двух перезагрузок')
        university={p['institution'] for p in raw if '11_vuz' in p.get('modes',[])}
        for val in ['vuz','college']:
            pg.locator('#catalog-inst').select_option(val);expected=sum((p['institution'] in university)==(val=='vuz') for p in raw);row_count(pg,expected)
        pg.locator('#catalog-inst').select_option('vuz')
        subject='Информатика'
        pg.locator('#catalog-subject').select_option(subject)
        expected=[p for p in raw if '11_vuz' in p.get('modes',[]) and any(subject in g for g in p.get('requiredSubjects',[]))]
        row_count(pg,len(expected));pg.locator('#search').fill('ТулГУ 09.03'); exp=[p for p in expected if p['shortInst']=='ТулГУ' and '09.03' in p['code']]
        row_count(pg,len(exp));expect(pg.locator('#chips [data-clear]')).to_have_count(3)
        pg.locator('#chips [data-clear="q"]').click();row_count(pg,len(expected));clear(pg)
        unknown=next(p for p in raw if not p.get('variants'))
        pg.evaluate("key=>openDrawer(key)",unknown['shortInst']+'|'+unknown['code'])
        dtext=pg.locator('#drawerBody').inner_text();chk('уточняется на сайте ПК' in dtext and not any(w in dtext for w in ['undefined','NaN','null','0 · нет','только бюджет']),'Unknown presented as a number/funding')
        expect(pg.locator('#drawer .source-actions a')).not_to_have_count(0);pg.keyboard.press('Escape')
        for sort,field in [('costAsc','tuitionPerYear'),('costDesc','tuitionPerYear'),('thrAsc','thrRatio'),('thrDesc','thrRatio')]:
            pg.locator('#wizard-sort').select_option(sort)
            values=pg.evaluate("field=>state.filtered.map(x=>x.p[field])",field)
            defined=[v for v in values if v is not None]
            chk(values==sorted(defined,reverse=sort.endswith('Desc'))+[None]*(len(values)-len(defined)), 'Missing or misplaced values in '+sort)
        clear(pg)
        for fund,f in [('budget','budgetSeats'),('paid','paidSeats')]:
            pg.locator('[data-fund="'+fund+'"]').click()
            row_count(pg,sum(any(v.get('facts',{}).get(f,{}).get('value',0)>0 for v in p.get('variants',[])) for p in raw))
        clear(pg)
        # Exercise the user's score inputs without inventing percentages from missing thresholds.
        pg.locator('#traj [data-traj="11_vuz"]').click()
        for inp in pg.locator('#egeGrid input').all():inp.fill('80');inp.press('Tab')
        nulls=pg.evaluate("()=>state.filtered.filter(x=>x.p.thrBudget==null&&x.p.thrPaid==null).map(x=>x.ch?.rank)")
        chk(bool(nulls) and all(v is None for v in nulls),'Invented chance without an official score')
        clear(pg)
        done('Справка, прямые ссылки и новая вкладка без opener; неизвестные значения, четыре сортировки, фильтры мест и расчёт без вымышленных шансов')
        # Separate admission level from institution: a university may also teach СПО.
        pg.locator('#catalog-inst').select_option('vuz');pg.locator('[data-bind="level"]').select_option('spo')
        row_count(pg,sum(p['institution'] in university and '11_vuz' not in p.get('modes',[]) for p in raw));clear(pg)
        done('Тип учреждения, предмет ЕГЭ, несколько слов, совместные фильтры, метки и СПО при вузе')
        pg.locator('#catalog-inst').select_option('college');pg.locator('#saveBtn').click();pg.reload()
        expect(pg.locator('#catalog-inst')).to_have_value('college');clear(pg);pg.reload();row_count(pg,n)
        pg.locator('#traj [data-traj="11_vuz"]').click();expect(pg.locator('#egePanel')).to_be_visible()
        eg=pg.locator('#egeGrid input').first;eg.fill('123');eg.press('Tab');expect(eg).to_have_value('100')
        pg.locator('#egeReset').click();clear(pg)
        pg.locator('#traj [data-traj="9_spo"]').click();expect(pg.locator('#gpaPanel')).to_be_visible();clear(pg)
        done('Сохранение/сброс подбора, пределы ЕГЭ и переключение на аттестат')
        # Test every record through actual details rendering, using all original addresses and contact values.
        # Validate the source block for every card offscreen, then exercise a real drawer
        # for each institution. This avoids 471 layout/focus cycles in a single JS task.
        checked=pg.evaluate("""() => {const tmp=document.createElement('div');for(const p of state.programs){tmp.innerHTML=sourcesHTML(p);const links=[...tmp.querySelectorAll('.source-actions a')];if(links.length<1||links.some(a=>!a.href||a.target!=='_blank'||!a.relList.contains('noopener')))throw Error('Bad source '+p.key)}return state.programs.length}""")
        chk(checked==n,'Not every source block rendered')
        representatives=pg.evaluate("()=>[...new Map(state.programs.map(p=>[p.shortInst,p.key])).values()]")
        for key in representatives:
            pg.evaluate("""k=>{const p=state.byKey.get(k);openDrawer(k);if(document.querySelector('#drawerTitle').textContent!==p.title)throw Error('Wrong title');for(const field of ['address','contacts'])if(hasContactText(p[field])&&!document.querySelector('#drawerBody').textContent.includes(p[field]))throw Error('Missing '+field);closeDrawer()}""",key)
        more=pg.locator('#grid .more-link').first;more.click();dr=pg.locator('#drawer');expect(dr).to_have_class(re.compile('open'))
        pg.keyboard.press('Shift+Tab');expect(pg.locator('#drFoot button').last).to_be_focused()
        pg.keyboard.press('Tab');expect(pg.locator('#drawerClose')).to_be_focused()
        for k,w in [('address','Адрес'),('contacts','Контакты')]:
            txt=pg.evaluate('(k)=>state.byKey.get(drawerKey)[k]',k);pg.locator(f'[data-copy-kind="{k}"]').click()
            expect(pg.locator('#toasts')).to_contain_text(w+' скопирован')
            chk(pg.evaluate('navigator.clipboard.readText()')==txt,'System clipboard differs: '+k)
        pg.keyboard.press('Escape');expect(more).to_be_focused()
        done(f'Проверены источники для {n} карточек и реальные окна всех {len(representatives)} организаций/площадок; буфер обмена и клавиатура')
        for i in range(3):pg.locator('#grid .fav').nth(i).click()
        favs=pg.locator('#favList .favitem');ids=[f.get_attribute('data-key') for f in favs.all()];expect(favs).to_have_count(3)
        pg.locator('#favList [data-act="fav-up"]').nth(2).click();ordered=[f.get_attribute('data-key') for f in favs.all()];chk(ordered==[ids[0],ids[2],ids[1]],'Reorder')
        for i in range(3):pg.locator('#favList [data-act="fav-cmp"]').nth(i).click()
        pg.locator('#grid .cmp').nth(3).click();expect(pg.locator('#trayChips .tchip')).to_have_count(3)
        pg.reload();expect(pg.locator('#trayChips .tchip')).to_have_count(3);expect(favs).to_have_count(3)
        chk([f.get_attribute('data-key')for f in favs.all()]==ordered,'Favorite order not saved')
        pg.locator('#trayGo').click();expect(pg.locator('#cmpModal')).to_have_class(re.compile('open'));expect(pg.locator('#cmpBody table')).to_be_visible()
        pg.keyboard.press('Escape');expect(pg.locator('#trayGo')).to_be_focused()
        with pg.expect_download() as d:pg.locator('#favExport').click()
        with open(d.value.path(),encoding='utf-8-sig',newline='') as f:r=list(csv.reader(f,delimiter=';'))
        chk(len(r)==4 and len(set(map(len,r)))==1,'Invalid favorite CSV')
        pg.locator('#trayClear').click();pg.locator('#favClear').click();pg.reload();expect(pg.locator('#favCount')).to_have_text('0');expect(pg.locator('#tray')).not_to_be_visible()
        done('Избранное: порядок и CSV; сравнение 2–3 вариантов, лимит, сохранение и очистка')
        pg.locator('g[data-branch="Суворов"]').click();pg.wait_for_function('state.filters.q.length>0&&state.filtered.length>0');chk(pg.evaluate('state.filtered.every(x=>x.p.shortInst.includes("Рогова"))'),'Wrong branch');clear(pg)
        pg.locator('#updBtn').click();expect(pg.locator('#updPanel')).to_have_class(re.compile('open'));expect(pg.locator('#updRetry')).not_to_be_visible();pg.locator('#updClose').click()
        with pg.expect_download() as d:pg.locator('#csvBtn').click()
        with open(d.value.path(),encoding='utf-8-sig',newline='') as f:r=list(csv.reader(f,delimiter=';'))
        chk(len(r)==n+1 and len(set(map(len,r)))==1,'Incomplete catalogue CSV')
        inst_id=r[0].index('Заведение');code_id=r[0].index('Код');source_id=r[0].index('Источник')
        line=next(x for x in r[1:] if x[inst_id]==unknown['institution'] and x[code_id]==unknown['code'])
        chk(all(line[r[0].index(k)]=='' for k in ('Бюджетных мест','Платных мест','Стоимость ₽/год','Проходной бюджет','Проходной платно')) and bool(line[source_id]),'CSV coerced null or removed source')
        done('Карта отделений, экспорт всех строк CSV, информационная панель без обращения к API')
        for w in [320,360,390,520,768,860,900,1024,1280,1440]:
            pg.set_viewport_size({'width':w,'height':780});pg.evaluate('window.scrollTo(0,0)');pg.wait_for_timeout(50)
            in_bounds(pg,'catalogue',w)
            if w<1024:
                btn=pg.locator('#burger');expect(btn).to_be_visible();btn.click();expect(btn).to_have_attribute('aria-expanded','true')
                pg.locator('#mmenu a[href="#catalog"]').click();expect(btn).to_have_attribute('aria-expanded','false')
                pg.wait_for_function('scrollY>800');expect(pg.locator('#backtop')).to_be_visible()
                pg.locator('#backtop').click();pg.wait_for_function('scrollY<2')
                btn.click();pg.keyboard.press('Escape');expect(btn).to_have_attribute('aria-expanded','false')
            else:expect(pg.locator('#burger')).not_to_be_visible()
            pg.locator('#grid .more-link').first.click();pg.wait_for_function("Math.abs(document.getElementById('drawer').getBoundingClientRect().right-innerWidth)<1");in_bounds(pg,'drawer',w);pg.keyboard.press('Escape')
            pg.goto(urljoin(base,'инструкция.html'));in_bounds(pg,'guide',w)
            expect(pg.get_by_role('link',name='← В каталог программ')).to_be_visible();pg.get_by_role('link',name='← В каталог программ').click();row_count(pg,n)
            layouts.append(w)
        done('Адаптивность, меню, якоря, «Наверх», карточка и инструкция: '+', '.join(map(str,layouts))+' px')
        # Independently test damaged browser storage and the no-clipboard/manual-copy message.
        pg.evaluate("""() => {localStorage.setItem('pt_favs_v1','{}');localStorage.setItem('pt_compare_v1','["нет","нет"]');localStorage.setItem('pt_saved_v1','{"filters":{"q":[],"subject":"missing"},"ege":{"Русский язык":999}}')}""");pg.reload();row_count(pg,n);expect(pg.locator('#favCount')).to_have_text('0')
        pg.locator('#grid .more-link').first.click()
        pg.evaluate("""() => {Object.defineProperty(navigator,'clipboard',{value:{writeText:()=>Promise.reject(Error('denied'))}, configurable:true});document.execCommand=()=>false}""")
        pg.locator('[data-copy-kind="address"]').click();expect(pg.locator('#toasts')).to_contain_text('Не удалось скопировать автоматически');pg.keyboard.press('Escape')
        done('Повреждённое localStorage и понятный отказ при запрещённом буфере обмена')
        touch=br.new_context(viewport={'width':320,'height':700},device_scale_factor=2,is_mobile=True,has_touch=True,reduced_motion='no-preference')
        touch.route('**/*',guard);mobile=touch.new_page();setup(mobile);load(mobile,urljoin(base,'index.html'))
        mobile.locator('#burger').tap();expect(mobile.locator('#burger')).to_have_attribute('aria-expanded','true')
        mobile.locator('#mmenu a[href="#catalog"]').tap();expect(mobile.locator('#mmenu')).not_to_be_visible()
        mobile.locator('#grid .fav').first.tap();mobile.reload();expect(mobile.locator('#favCount')).to_have_text('1')
        mobile.locator('#grid .more-link').first.tap();mobile.wait_for_function("Math.abs(document.getElementById('drawer').getBoundingClientRect().right-innerWidth)<1")
        in_bounds(mobile,'touch mobile',320);expect(mobile.locator('#drawerBody .source-actions a').first).to_be_visible();mobile.locator('#drawerClose').tap()
        load(mobile,(root/'index.html').as_uri());mobile.locator('#burger').tap();mobile.locator('#mmenu a[href="#about"]').tap()
        expect(mobile.locator('#about h2')).to_be_in_viewport();mobile.locator('#grid .more-link').first.tap()
        mobile.wait_for_function("Math.abs(document.getElementById('drawer').getBoundingClientRect().right-innerWidth)<1");in_bounds(mobile,'touch file mobile',320);expect(mobile.locator('#drawerBody .source-actions a').first).to_be_visible();mobile.locator('#drawerClose').tap();touch.close()
        done('Сенсорный режим Chromium, 320 px / DPR 2: тап, меню, избранное и анимированная карточка')
        chk(not errs,'Console/page errors: '+str(errs[:5]));chk(not badreq,'Failed or nonlocal requests: '+str(badreq[:6]))
        chk(not any('/api/' in s for s in requests),'Static page probed an API endpoint')
        context.close();br.close()
    return {'engine':'Chromium '+version,'viewports_px':layouts,'console_errors':len(errs),'http_or_resource_failures':len(badreq),'scenarios':tests}
def actual_server(root,binary,data):
    """Exercise the serving entrypoint, not only an emulated static HTTP handler."""
    import socket,sys
    from urllib.request import urlopen
    with socket.socket() as sk:
        sk.bind(('127.0.0.1',0));port=sk.getsockname()[1]
    base=f'http://127.0.0.1:{port}/'
    proc=subprocess.Popen([sys.executable,str(root/'serve.py'),str(port)],cwd=root,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for pos in range(60):
            try:
                with urlopen(base+'api/state',timeout=.8) as r:state=json.load(r)
                break
            except OSError:
                if proc.poll() is not None:raise RuntimeError('serve.py did not start')
                time.sleep(.1)
        else:raise RuntimeError('serve.py startup timeout')
        chk(state['count']==data['count'] and state['token'] and state['running'] is False,'Unexpected API status')
        with urlopen(base+'programs.json',timeout=4) as r:
            chk(r.headers.get('X-Tula-Catalog-Updater')=='1' and json.load(r)==data,'Serve catalogue not equal to snapshot')
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            opts={'args':['--no-sandbox','--disable-dev-shm-usage']}
            if binary:opts['executable_path']=str(binary)
            br=pw.chromium.launch(**opts);pg=br.new_page(viewport={'width':1200,'height':800},reduced_motion='reduce')
            errs=[];pg.on('pageerror',lambda e:errs.append(str(e)));pg.on('console',lambda m:errs.append(m.text) if m.type=='error' else None)
            pg.goto(base);pg.wait_for_function("document.querySelector('#updBtn').classList.contains('on')")
            pg.locator('#updBtn').click();expect(pg.locator('#updPanel')).to_have_class(re.compile('open'))
            pg.locator('#updClose').click();pg.locator('#grid .more-link').first.click()
            expect(pg.locator('#drawer .source-actions a').first).to_be_visible()
            chk(not errs,'serve.py browser errors: '+str(errs));br.close()
        return {'endpoint':'serve.py + /api/state + /programs.json','catalogue_count':data['count'],'browser_update_panel':True}
    finally:
        proc.terminate()
        try:proc.wait(timeout=4)
        except subprocess.TimeoutExpired:proc.kill();proc.wait()
def verify(root,binary=None):
    root=Path(root).resolve();data,res=static(root)
    with server(root) as base:res.update(browse(root,binary,data,base))
    res['local_update_server']=actual_server(root,binary,data)
    return res
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('root',nargs='?',default=str(Path(__file__).resolve().parents[1]));a.add_argument('--browser',default=os.getenv('CHROMIUM_EXECUTABLE') or shutil.which('chromium') or shutil.which('google-chrome'));args=a.parse_args()
    print(json.dumps(verify(args.root,args.browser),ensure_ascii=False,indent=2))
