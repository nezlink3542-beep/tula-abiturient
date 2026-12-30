"""Обновление каталога: python scraper.py --year 2026. См. инструкцию и data/README.md."""
from __future__ import annotations
import argparse, concurrent.futures, hashlib, json, os, re, shutil, ssl, time
from collections import defaultdict, deque, Counter
from datetime import date, datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit, urljoin, urldefrag
from urllib.robotparser import RobotFileParser
import httpx
from bs4 import BeautifulSoup
from admissions import (CODE,FIELDS,SEAT,FEE,SCORE,norm,text,observation,form_name,parse_grid,parse_pdf,
                        generic_html,tulsu_card,fa_stats,fa_programme_tables,college_admission,mosina_card,one_year,amount)
from fix_data import subjects_for
BASE_DIR=Path(__file__).resolve().parent
DATA_FILE=BASE_DIR/'programs.json'
SOURCES=json.loads((BASE_DIR/'data/institutions.json').read_text('utf8'))
PATHS=('abitur/','priem/','sveden/education/','sveden/paid_edu/','sveden/vacant/')
AGENT='TulaAdmissionNavigator'
MAX_BYTES=12_000_000
SCORES=re.compile(r'проходн\w* балл|статистик\w* прием|приказ\w* о зачислен')
DISC=re.compile(r'абитуриент|поступающ|приемн\w* комисс|план (?:набора|приема)|контрольн\w* цифр|количеств\w* мест|стоимост\w* обучен|платн\w* образовательн\w* услуг|проходн\w* балл|статистик\w* прием|приказ\w* о зачислен|нормативн\w* документ')
class Skip(Exception):pass
def key(url):return hashlib.sha256(url.encode('utf8')).hexdigest()
def verified_url(src,url):
    try:
        u=urlsplit(url);host=(u.hostname or '').encode('idna').decode().lower().removeprefix('www.')
        return u.scheme in ('https','http') and not (u.username or u.password or u.port) and host in src['hosts'] and u.path.startswith(src.get('pathPrefix','/'))
    except (UnicodeError,ValueError):return False
def write_json(path,obj):
    tmp=path.with_name(path.name+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+'\n','utf8')
    tmp.replace(path)
class Reader:
    """Follow only allowlisted official redirects. Cache is optional, private, and explicit."""
    def __init__(self,src,cache=None,offline=False,timeout=7):
        self.src,self.cache,self.offline=src,cache,offline;self.robots={};self.robot_reasons={};self.retrieved={};self.last=0
        self.http=httpx.Client(timeout=timeout,follow_redirects=False,headers={'User-Agent':AGENT+'/3 (public educational admissions directory; no authentication)'})
    def fetch(self,url,robot=False):
        if self.cache:
            meta=self.cache/(key(url)+'.json');bodyfile=self.cache/(key(url)+'.body')
        if self.cache and meta.is_file():
            m=json.loads(meta.read_text('utf8'));body=bodyfile.read_bytes() if bodyfile.exists() else b''
            if not robot and not verified_url(self.src,m['url']):raise Skip('redirect-outside-registry')
            self.retrieved[m['url']]=(m.get('retrievedAt') or datetime.fromtimestamp(meta.stat().st_mtime,timezone.utc).isoformat())[:10]
            return m['url'],m['status'],m['type'],body
        if self.offline:raise Skip('not-in-local-cache')
        final=url
        for _ in range(4):
            if not robot and not verified_url(self.src,final):raise Skip('redirect-outside-registry')
            if not robot and not self.permitted(final):raise Skip(self.robot_reason(final))
            time.sleep(max(0,0.15-(time.monotonic()-self.last))); self.last=time.monotonic()
            with self.http.stream('GET',final) as resp:
                if resp.status_code in (301,302,303,307,308) and resp.headers.get('location'):
                    candidate=urljoin(final,resp.headers['location'])
                    if robot:
                        a,b=urlsplit(final),urlsplit(candidate)
                        if (a.hostname or '').removeprefix('www.')!=(b.hostname or '').removeprefix('www.'):raise Skip('robots-redirect')
                    elif not verified_url(self.src,candidate):raise Skip('redirect-outside-registry')
                    final=candidate;continue
                buf=bytearray()
                if resp.status_code==200:
                    for chunk in resp.iter_bytes():
                        if len(buf)+len(chunk)>MAX_BYTES:raise Skip('file-too-large')
                        buf.extend(chunk)
                content=bytes(buf);status=resp.status_code;typ=resp.headers.get('content-type','');stamp=datetime.now(timezone.utc).isoformat(timespec='seconds');self.retrieved[final]=stamp[:10]
                if self.cache:
                    self.cache.mkdir(parents=True,exist_ok=True);bodyfile.write_bytes(content)
                    write_json(meta,dict(requested=url,url=final,status=status,type=typ,retrievedAt=stamp))
                return final,status,typ,content
        raise Skip('redirect-limit')
    def permitted(self,url):
        u=urlsplit(url);origin=f'{u.scheme}://{u.netloc}'
        if origin not in self.robots:
            try:
                _,status,_,b=self.fetch(origin+'/robots.txt',True)
                if status==200:
                    parser=RobotFileParser();parser.parse(b.decode('utf8','replace').splitlines());rule=parser
                elif status in (404,410):rule=True
                else:rule=False;self.robot_reasons[origin]='robots-unavailable: HTTP '+str(status)
            except (Skip,httpx.HTTPError) as e:
                rule=False;self.robot_reasons[origin]='robots-unavailable: '+(str(e) if isinstance(e,Skip) else type(e).__name__)
            self.robots[origin]=rule
        rule=self.robots[origin];return rule if isinstance(rule,bool) else rule.can_fetch(AGENT,url)
    def robot_reason(self,url):
        u=urlsplit(url);return self.robot_reasons.get(f'{u.scheme}://{u.netloc}','robots-disallowed')
    def read(self,url):
        if not verified_url(self.src,url):raise Skip('outside-registry')
        if not self.permitted(url):raise Skip(self.robot_reason(url))
        final,status,typ,b=self.fetch(url)
        if status!=200:raise Skip('HTTP '+str(status))
        if not b:raise Skip('empty')
        if not b.startswith(b'%PDF') and 'html' not in typ.lower() and b'<' not in b[:100]:raise Skip('unsupported-content')
        head=b[:5000].lower()
        if any(x in head for x in [b'checking your browser',b'just a moment...',b'verify you are human',b'<title>captcha',b'<title>access denied']):raise Skip('access-restricted')
        return final,typ,b
def html(body):
    # Prefer explicit encoding; do not let mojibake downrank a Cyrillic page.
    try:return BeautifulSoup(body.decode('utf-8-sig'),'html.parser')
    except UnicodeDecodeError:return BeautifulSoup(body,'html.parser',from_encoding='windows-1251')
def relevant(s,c):return bool(CODE.fullmatch(c)) and (s['type']!='spo' or c.split('.')[1] in ('01','02'))
def make_card(s,c,name):
    vuz=c.split('.')[1] in ('03','05')
    p={k:s.get(k,'') for k in ['shortInst','institution','city','address','contacts','dormitory']}
    p.update(code=c,title=name,modes=['11_vuz'] if vuz else ['9_spo','11_spo'],form='Уточняется',duration='Уточняется',docs=[])
    if vuz:p['requiredSubjects']=subjects_for(c)
    return p
def seed_urls(s,year):
    urls=[u.format(year=year) for u in s['seeds']]
    if s['shortInst']=='ТК им. С. И. Мосина (ТулГУ)':return urls
    return list(dict.fromkeys(urls+[urljoin(s['officialSite'],p) for p in PATHS]+[s['officialSite']]))
REGIONAL=json.loads((BASE_DIR/'data/regional-order-2026.json').read_text('utf8'))

def reviewed_tsp(s,year):
    if not s['shortInst'].startswith('ТГПУ') or year!=2026:return {},[]
    data=json.loads((BASE_DIR/'data/tsput-2026-reviewed.json').read_text('utf8'))
    names={};obs=[]
    for r in data['rows']:
        c=r['code'];names[c]=r['title']
        for f in ('budgetSeats','paidSeats'):
            if r[f] is None:continue
            ob=observation(c,f,r[f],data['year'],r['form'],data['source'],'КЦП: общий план Б / К по форме, без добавления квот',r['profile'])
            ob.update(checkedOn=data['checkedOn'],method='reviewed-official-pdf');obs.append(ob)
    return names,obs
def reviewed(s,year,regional_ok=True):
    names,obs=reviewed_tsp(s,year)
    if regional_ok and year==REGIONAL['year']:
        for r in REGIONAL['institutions'].get(s['shortInst'],[]):
            c=r['code'];names[c]=r['title']
            z=observation(c,'budgetSeats',r['budgetSeats'],year,r['form'],REGIONAL['url'],
                'Приказ № 54, приложение 2: КЦП, '+r['form']+'; без разбивки по базе 9/11 классов',page=r['page'])
            z.update(checkedOn=REGIONAL['checkedOn'],method='reviewed-regional-order');obs.append(z)
    return names,obs
def valid_fact_url(src,o):
    return verified_url(src,o['url']) or (o.get('method')=='reviewed-regional-order' and
        o['url']==REGIONAL['url'] and src['shortInst'] in REGIONAL['institutions'])
def finalize(p,obs,src,source_url,score_url,status,year,checked,observed=False):
    # A card is a code, not a weighted average of incompatible profiles or forms.
    # Use the full-time form when present; scalar fields describe ONE unambiguous variant.
    for f in FIELDS:p[f]=None
    groups=defaultdict(lambda:defaultdict(list));conflicts=[]
    allowed=lambda o:o.get('year')==(year-1 if ('Score' in o['field'] or 'Gpa' in o['field']) else year)
    for o in obs:
        if not allowed(o) or o.get('value') is None or not valid_fact_url(src,o):continue
        o=dict(o);o.setdefault('checkedOn',date.today().isoformat());o.setdefault('method','automatic')
        groups[(o['form'],o['profile'],o['base'])][o['field']].append(o)
    variants=[]
    for (form,profile,base),by_field in sorted(groups.items()):
        v={'form':form,'profile':profile,'base':base,'facts':{}}
        for f,ls in by_field.items():
            vals={e['value'] for e in ls}
            if len(vals)!=1:
                conflicts.append(dict(field=f,form=form,profile=profile,base=base,urls=sorted({z['url'] for z in ls})));continue
            e=next((x for x in ls if x.get('method')=='automatic'),ls[0])
            v['facts'][f]={k:e[k] for k in ('value','year','url','label','checkedOn','method','page') if k in e}
        if v['facts']:variants.append(v)
    choices=[v for v in variants if v['form']=='Очная'] or variants
    main=next((v for v in choices if not v['profile'] and not v['base']),None)
    if main is None and len(choices)==1:main=choices[0]
    facts=main['facts'] if main else {}
    for f,e in facts.items():p[f]=e['value']
    p['variants']=variants;p['facts']=facts;p['conflicts']=conflicts
    p['displayScope']=' · '.join(x for x in (main['form'],main['profile'],main['base']) if x) if main else None
    if variants:p['form']=' / '.join(dict.fromkeys(v['form'] for v in variants))
    elif p.get('form') in ('Очная / Заочная',None):p['form']='Уточняется'
    factual=next((e['url'] for v in variants for e in v['facts'].values()),None)
    if src['shortInst']=='ТФ Финуниверситета' and (score_url and any('Score' in k for v in variants for k in v['facts'])):
        p['sourceUrl']=score_url
    elif src['shortInst']=='ТулГУ' and '/programs/' in (source_url or ''):p['sourceUrl']=source_url
    elif src['shortInst'].startswith('ТК им.') and '/college-programmes/' in (source_url or ''):p['sourceUrl']=source_url
    else:p['sourceUrl']=factual or source_url or src['officialSite']
    p['scoresUrl']=next((e['url'] for v in variants for f,e in v['facts'].items() if 'Score' in f or 'Gpa' in f),score_url)
    p['officialSite']=src['officialSite'];p['campaignYear']=year;p['isEstimated']=False
    p['dataStatus']='verified-fields' if variants else ('limited' if status=='limited' else 'no-confirmed-figures')
    yrs=sorted({e['year'] for v in variants for e in v['facts'].values()})
    p['sourceLabel']=('Официальные данные · '+', '.join(map(str,yrs))) if variants else ('Уточняется в приёмной комиссии · доступ к источнику ограничен' if status=='limited' else 'Уточняется в приёмной комиссии · подтверждённых цифр нет')
    if conflicts:p['sourceLabel']+=' · есть расхождения'
    if src.get('archiveLocation'):p['sourceLabel']='Из исходного справочника · набор по этой площадке не подтверждён'
    p['catalogueStatus']='published' if observed or variants else 'legacy-listing'
    p['checkedAt']=checked
    return p
LINK_TIMEOUT=4.0
LINK_UA=AGENT+'/3 (public educational admissions directory; link check)'
LINK_FIELDS=('sourceUrl','scoresUrl')
def link_host(name):
    try:return (name or '').strip().rstrip('.').encode('idna').decode().lower().removeprefix('www.')
    except (UnicodeError,ValueError):return ''
def url_host(url):
    try:
        u=urlsplit(url)
        if u.scheme not in ('http','https') or u.username or u.password or u.port:return ''
        return link_host(u.hostname)
    except (UnicodeError,ValueError):return ''
def allowed_link_hosts(src):
    hosts={link_host(h) for h in (src.get('hosts') or [])}
    for k in ('officialSite','knownScoresUrl','directoryUrl'):hosts.add(url_host(src.get(k) or ''))
    # The regional order is a reviewed aggregator only for the institutions it lists.
    if src.get('shortInst') in REGIONAL.get('institutions',{}):hosts.add(url_host(REGIONAL.get('url','')))
    hosts.discard('');return hosts
def link_problem(url,src=None,allowed=None,client=None):
    """Return (ok, reason, status, finalUrl). Without client only the domain is checked."""
    if not isinstance(url,str) or not url:return False,'empty',None,url
    host=url_host(url);allowed=allowed_link_hosts(src) if allowed is None else allowed
    if not host:return False,'malformed-url',None,url
    if host not in allowed:return False,'domain-not-allowed:'+host,None,url
    if client is None:return True,'domain-only',None,url
    current=url;seen=set()
    for _ in range(6):
        if current in seen:return False,'redirect-loop',None,current
        seen.add(current);h=url_host(current)
        if not h:return False,'malformed-redirect',None,current
        if h not in allowed:return False,'redirect-outside-registry:'+h,None,current
        try:
            with client.stream('GET',current) as r:
                code=r.status_code
                if code in (301,302,303,307,308):
                    loc=r.headers.get('location')
                    if not loc:return False,'redirect-without-location',code,current
                    nxt=urljoin(current,loc);nh=url_host(nxt)
                    if not nh:return False,'malformed-redirect',code,nxt
                    if nh not in allowed:return False,'redirect-outside-registry:'+nh,code,nxt
                    current=nxt;continue
                if code in (404,410):return False,'http-'+str(code),code,current
                if 200<=code<400:return True,'ok',code,current
                return True,'unverified-http-'+str(code),code,current
        except (httpx.HTTPError,OSError,ValueError) as e:return False,'connection-error:'+type(e).__name__,None,current
    return False,'redirect-limit',None,current
def check_program_links(programs,sources,timeout=LINK_TIMEOUT,workers=8,online=True,on_result=None):
    """Check sourceUrl/scoresUrl in parallel; null only dead/foreign/unsafe links, keep the program."""
    registry={s['shortInst']:s for s in sources};jobs=[];unique={}
    for idx,p in enumerate(programs):
        src=registry.get(p.get('shortInst'))
        if not src:continue
        allowed=frozenset(allowed_link_hosts(src))
        for f in LINK_FIELDS:
            u=p.get(f)
            if not isinstance(u,str) or not u:continue
            k=(u,allowed);jobs.append((idx,f,u,k));unique.setdefault(k,None)
    results={}
    if online and unique:
        # Use the OS trust store (Windows/macOS/Linux) instead of certifi: some official
        # Russian college sites omit intermediate certificates that certifi rejects.
        verify=ssl.create_default_context()
        with httpx.Client(timeout=timeout,follow_redirects=False,headers={'User-Agent':LINK_UA},verify=verify,
                          limits=httpx.Limits(max_connections=max(1,workers),max_keepalive_connections=max(1,workers))) as client:
            def work(k):
                for attempt in range(2):
                    try:res=link_problem(k[0],allowed=set(k[1]),client=client)
                    except Exception as e:res=(False,'check-error:'+type(e).__name__,None,k[0])
                    # One retry for transient timeouts under parallel load; hard errors are final.
                    if attempt==0 and res[1] in ('connection-error:ReadTimeout','connection-error:ConnectTimeout','connection-error:PoolTimeout'):continue
                    break
                return k,res
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(max(1,workers),len(unique))) as ex:
                for k,res in ex.map(work,list(unique)):results[k]=res
    report=[]
    for idx,f,u,k in jobs:
        ok,reason,status,final=results.get(k) or link_problem(u,allowed=set(k[1]))
        p=programs[idx]
        if not ok:p[f]=None
        entry={'shortInst':p.get('shortInst'),'code':p.get('code'),'title':p.get('title'),'field':f,'url':u,
               'action':'keep' if ok else 'null','reason':reason,'status':status,'finalUrl':final if final!=u else None}
        report.append(entry)
        if on_result:on_result(entry)
    return programs,report
def print_link_report(report):
    for e in report:
        st='' if e['status'] is None else ' HTTP '+str(e['status'])
        to=(' -> '+e['finalUrl']) if e.get('finalUrl') else ''
        print(f"[{e['action'].upper():4}] {e['shortInst']} · {e['code']} · {e['field']}: {e['reason']}{st}{to}\n       {e['url']}",flush=True)
    nulled=sum(1 for e in report if e['action']=='null');kept=len(report)-nulled
    reasons=Counter(e['reason'] for e in report if e['action']=='null')
    print(f"[LINKS] проверено ссылок: {len(report)}; оставлено: {kept}; заменено на null: {nulled}"+
          (f" ({', '.join(f'{k}: {v}' for k,v in sorted(reasons.items()))})" if reasons else ''),flush=True)
def update_source(s,previous,year,cache,offline,timeout,max_pages,regional_ok=True):
    short=s['shortInst'];cards={p['code']:dict(p) for p in previous};names,obs=reviewed(s,year,regional_ok)
    from_url={o['code']:o['url'] for o in obs if o['method']=='reviewed-official-pdf'};score_url=s.get('knownScoresUrl');pc_url=None
    seen=set();fetched=set();errors=Counter();audit=[];today=date.today().isoformat();sources_ok=set()
    basic=seed_urls(s,year);root=s['officialSite'];read=Reader(s,cache,offline,timeout)
    # Retain exact previously sourced facts only when the original source cannot be checked.
    # A successful read that removes a value invalidates that previous value.
    def record(c,n,url):
        if relevant(s,c) and n:
            names[c]=n
            if not re.search(r'vacant|vacanc|paid_edu|paid.services',url,re.I):from_url.setdefault(c,url)
    if not s.get('archiveLocation'):
        todo=deque((u,'',0) for u in basic);special_tu=short=='ТулГУ';is_fa=short=='ТФ Финуниверситета'
        tu_start=set(cards) if special_tu else set()
        generic_count=0
        while todo or tu_start:
            if not todo:
                todo.extend(('https://tulsu.ru/programs/'+c,'карточка ТулГУ',0) for c in sorted(tu_start) if c.split('.')[1] in ('03','05'));tu_start.clear()
                if not todo:break
            u,cue,depth=todo.popleft();u=urldefrag(u)[0]
            is_card=special_tu and '/programs/' in urlsplit(u).path
            if u in seen or (not is_card and generic_count>=max_pages):continue
            seen.add(u)
            if not is_card:generic_count+=1
            try:
                final,typ,body=read.read(u);fetched.update((u,final));summary={'url':final}
                if body.startswith(b'%PDF'):
                    n,o,reason=parse_pdf(body,final,year,s['institution'],cue);summary['result']=reason
                    if final.rstrip('/').endswith('/kol_vo_m_kvota_bak.pdf') and short.startswith('ТГПУ'):
                        # A fresh successful fetch supersedes the dated manual version. Blank/changed
                        # layouts are not permission to keep attributing last revision's seats to it.
                        obs[:]=[x for x in obs if not (x.get('method')=='reviewed-official-pdf' and urlsplit(x['url']).path==urlsplit(final).path)]
                    if not n and not o:errors[reason]+=1
                else:
                    soup=html(body);title=text(soup.title);heading=' '.join(text(x) for x in soup.find_all(['h1','h2'],limit=4))
                    if (not soup.body or len(text(soup.body))<75 or re.search(r'(страница не найдена|доступ ограничен|проверка браузера|captcha|домен продается|срок регистрации домена истек|access denied|not found|attention required)',norm(title))):
                        raise Skip('no-public-page')
                    if is_card:
                        n,o=tulsu_card(soup,final,year)
                        if n:
                            for c in n:from_url[c]=final
                    elif short.startswith('ТК им.') and '/college-programmes/' in urlsplit(final).path:
                        n,o=mosina_card(soup,final,year)
                        for c in n:from_url[c]=final
                    elif is_fa and '/statistika-priema' in final:n,o=fa_stats(soup,final,year);score_url=final
                    elif is_fa and any(k in final for k in ('/bachelor/control','/bachelor/price')):n,o=fa_programme_tables(soup,final,year)
                    elif short=='ТКПТС' and final.rstrip('/').endswith('/reception.html'):n,o=college_admission(soup,final,year)
                    else:n,o=generic_html(soup,final,year,s['institution'])
                    if special_tu and not is_card:tu_start.update(n)
                    summary['result']='html'
                    if SCORES.search(norm(cue+' '+title+' '+heading)) and (not is_card):score_url=score_url or final
                    if not is_card and re.search(r'abitur|priem|priyem|entrant|for-applicants|reception|postupa',urlsplit(final).path,re.I) and not re.search(r'vacant|vacanc|paid_edu',final,re.I) and pc_url is None:pc_url=final
                    if depth<2 and not is_card and 'vacant' not in urlsplit(final).path:
                        extra=[]
                        for a in soup.select('a[href]'):
                            caption=text(a);v=urldefrag(urljoin(final,a['href']))[0]
                            if not verified_url(s,v) or v in seen or re.search(r'/spiski/|listabit|list_students|\.sig(?:$|\?)',v,re.I):continue
                            # Do not traverse applicant/staff personal records or ranking lists.
                            if re.search(r'поименный|рейтинг\w* спис|спис\w* (?:поступающ|подавш|зачислен)',norm(caption)):continue
                            if short.startswith('ТК им.') and '/college-programmes/' in urlsplit(v).path:
                                extra.append((v,caption,depth+1));continue
                            if SCORES.search(norm(caption)):score_url=score_url or v
                            if DISC.search(norm(caption)) and not re.search(r'дошкольн|стипенди|общежити|перевод|магистратур|аспирантур',norm(caption)):
                                extra.append((v,caption,depth+1))
                        todo.extend(extra[:18])
                for c,title in n.items():record(c,title,final)
                for z in o:z.setdefault('checkedOn',read.retrieved.get(final,today))
                obs.extend(z for z in o if relevant(s,z['code']));summary['facts']=len(o);audit.append(summary);sources_ok.add(final)
            except (Skip,httpx.HTTPError,ValueError,OSError) as e:
                reason=str(e) if isinstance(e,Skip) else type(e).__name__;errors[reason]+=1;audit.append({'url':u,'result':reason})
    read.http.close()
    is_tg=short.startswith('ТГПУ')
    if is_tg:
        pc_url=pc_url or 'https://tsput.ru/abitur/pk-'+str(year)+'.php'
    if short=='ТФ Финуниверситета':pc_url=pc_url or 'https://www.fa.ru/tula/for-applicants/'
    if short=='ТулГУ':pc_url=pc_url or 'https://tulsu.ru/sveden/education/vpo'
    if s.get('archiveLocation'):pc_url=root
    # Official fallback is the registry homepage, never an invented working /abitur/ URL.
    fallback=pc_url or next((u for u in basic if u in sources_ok and not re.search(r'vacant|vacanc|paid_edu',u)),root)
    bycode=defaultdict(list)
    for z in obs:bycode[z['code']].append(z)
    for c,prev in cards.items():
        if prev.get('campaignYear')!=year:continue
        for v in prev.get('variants',[]):
            for f,e in v.get('facts',{}).items():
                if f not in FIELDS or e['url'] in fetched or e.get('method') in ('reviewed-official-pdf','reviewed-regional-order'):continue
                if any(x['field']==f and x['form']==v['form'] and x['profile']==v['profile'] and x['base']==v['base'] for x in bycode[c]):continue
                bycode[c].append(dict(e,field=f,code=c,form=v['form'],profile=v['profile'],base=v['base'],method='previous-check'))
        if c not in from_url and prev.get('sourceUrl') and bycode[c]:from_url[c]=prev['sourceUrl']
    for c,n in names.items():
        if relevant(s,c):
            if c not in cards:cards[c]=make_card(s,c,n)
            elif n and n!=cards[c]['title'] and (short=='ТулГУ' and '/programs/' in (from_url.get(c) or '') or is_tg and bycode[c]):
                cards[c].setdefault('originalTitle',cards[c]['title']);cards[c]['title']=n
    result=[finalize(p,bycode[c],s,from_url.get(c) or fallback,score_url,'ok' if sources_ok else 'limited',year,today,c in names) for c,p in cards.items()]
    print(f"[OK] {short}: {len(result)} карточек; {len(obs)} подтверждений, {len(sources_ok)} открытых источников",flush=True)
    return result,{'shortInst':short,'opened':len(sources_ok),'attempts':audit,'issues':dict(errors)}
def archived_programs(short):
    """Исторические карточки из programs.backup.json для восстановления выпавшей организации."""
    backup=BASE_DIR/'programs.backup.json'
    if not backup.is_file():return []
    try:data=json.loads(backup.read_text('utf-8-sig'))
    except (OSError,ValueError):return []
    return [dict(p) for p in data.get('programs',[]) if p.get('shortInst')==short]
def sample_programs(rows,n):
    """Evenly spread N records across the catalogue for a quick link check."""
    if n>=len(rows):return list(rows)
    return [rows[int(i*len(rows)/n)] for i in range(n)]
def build_database(*,year=None,cache=None,offline=False,timeout=7,workers=6,max_pages=18,link_timeout=LINK_TIMEOUT):
    year=year or date.today().year
    if not DATA_FILE.is_file():raise RuntimeError('Нужен исходный programs.json из комплекта.')
    old=json.loads(DATA_FILE.read_text('utf-8-sig'));prev=defaultdict(list)
    for p in old['programs']:prev[p['shortInst']].append(p)
    for s in SOURCES:
        if not prev[s['shortInst']]:
            archived=archived_programs(s['shortInst'])
            if archived:prev[s['shortInst']]=archived
    if cache:cache=Path(cache)
    regional_ok=False
    regional_status='other-campaign'
    if year==REGIONAL['year']:
        institution=next(s for s in SOURCES if s['shortInst']=='ТКПТС')
        checker=Reader(institution,cache,offline,timeout)
        try:
            _,_,pdf=checker.read(REGIONAL['url'])
            regional_ok=hashlib.sha256(pdf).hexdigest()==REGIONAL['sha256']
            regional_status='same-official-document' if regional_ok else 'changed-document-requires-review'
        except (Skip,httpx.HTTPError,OSError):
            regional_ok=True;regional_status='dated-review-only'
        finally:checker.http.close()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        chunks=list(ex.map(lambda s:update_source(s,prev[s['shortInst']],year,cache,offline,timeout,max_pages,regional_ok),SOURCES))
    rows=[p for chunk,_ in chunks for p in chunk]
    if not rows:raise RuntimeError('Пустая выгрузка не опубликована.')
    rows,link_report=check_program_links(rows,SOURCES,timeout=link_timeout,workers=workers,online=not offline)
    link_nulls=sum(1 for e in link_report if e['action']=='null')
    for i,p in enumerate(rows,1):p['id']=i
    now=datetime.now().astimezone();payload=dict(old,programs=rows,count=len(rows),institutions_count=len({p['shortInst'] for p in rows}),
                         schemaVersion=3,campaignYear=year,updated_at=now.strftime('%d.%m.%Y %H:%M'),generatedAt=now.isoformat(timespec='seconds'))
    # Never replace the supplied provenance backup with an already-migrated catalogue.
    if old.get('schemaVersion')!=3 and not (BASE_DIR/'data/catalogue-before-migration.json').exists():
        shutil.copy2(DATA_FILE,BASE_DIR/'data/catalogue-before-migration.json')
    write_json(BASE_DIR/'data/link-audit.json',{'checkedAt':now.isoformat(timespec='seconds'),'timeout':link_timeout,
                                                 'checked':len(link_report),'nulled':link_nulls,'results':link_report})
    write_json(BASE_DIR/'data/source-audit.json',{'campaignYear':year,'checkedAt':now.isoformat(timespec='seconds'),'regionalOrder':regional_status,
                                                  'sources':[a for _,a in chunks],
                                                  'linkCheck':{'checked':len(link_report),'nulled':link_nulls,'audit':'data/link-audit.json'}})
    write_json(DATA_FILE,payload)
    from tools.sync_snapshot import run
    run(BASE_DIR)
    return payload
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--year',type=int,default=date.today().year);parser.add_argument('--cache',type=Path,help='Отдельный каталог HTTP-ответов для повторяемого прогона; для свежего обхода не указывайте.')
    parser.add_argument('--offline',action='store_true',help='Читать только явно переданный кэш.')
    parser.add_argument('--timeout',type=float,default=7);parser.add_argument('--workers',type=int,default=6);parser.add_argument('--max-pages',type=int,default=18)
    parser.add_argument('--link-timeout',type=float,default=LINK_TIMEOUT,help='Таймаут проверки sourceUrl/scoresUrl в секундах (по умолчанию 4).')
    parser.add_argument('--check-links',type=int,metavar='N',help='Быстро проверить sourceUrl/scoresUrl у N записей текущей базы без полного скрапинга и вывести отчёт.')
    parser.add_argument('--apply-links',action='store_true',help='С --check-links сохранить исправленные ссылки в programs.json и снимок.')
    a=parser.parse_args()
    if not 2000<=a.year<=2100 or not 1<=a.workers<=12 or not 1<=a.max_pages<=100 or not 1<=a.timeout<=60 or not 1<=a.link_timeout<=15 or (a.offline and not a.cache and a.check_links is None):parser.error('Проверьте --year/--timeout/--link-timeout/--workers/--max-pages и --cache для --offline')
    if a.apply_links and a.check_links is None:parser.error('--apply-links используется только вместе с --check-links N')
    if a.check_links is not None:
        if not 1<=a.check_links<=50:parser.error('--check-links: укажите N от 1 до 50')
        raw=json.loads(DATA_FILE.read_text('utf-8-sig'));rows=raw.get('programs') or []
        targets=sample_programs(rows,a.check_links)
        if not a.apply_links:targets=[dict(p) for p in targets]
        targets,report=check_program_links(targets,SOURCES,timeout=a.link_timeout,workers=a.workers,online=not a.offline)
        print_link_report(report)
        if a.apply_links:
            write_json(DATA_FILE,raw)
            from tools.sync_snapshot import run
            run(BASE_DIR)
    else:
        build_database(year=a.year,cache=a.cache,offline=a.offline,timeout=a.timeout,workers=a.workers,max_pages=a.max_pages,link_timeout=a.link_timeout)
