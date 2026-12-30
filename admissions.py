"""Parse explicit admission facts, not numbers near programme codes.
Each observation belongs to one code, campaign, form and optionally profile/base.
No OCR, no imputation. Different values with identical scope are withheld.
"""
from __future__ import annotations
import io
import re
from collections import defaultdict
from urllib.parse import urlsplit
from bs4 import BeautifulSoup
from bs4.element import Tag

CODE = re.compile(r'(?<![\d.])\d{2}\.(?:01|02|03|05)\.\d{2}(?![\d.])')
FIELDS = ('budgetSeats','paidSeats','tuitionPerYear','minScoreBudget','minScorePaid','minGpaBudget','minGpaPaid')
HEAD = ['h1','h2','h3','h4','h5','h6']
SEAT = re.compile(r'план\w* (?:бюджетного )?(?:набора|приема)|контрольн\w* цифр\w* (?:набора|приема)|количеств\w* мест (?:для |на |по условиям )?прием|прием\w* на (?:обучение|первый курс)')
FEE = re.compile(r'стоимост|размер плат[ыа]')
SCORE = re.compile(r'проходн\w* (?:сумм\w* )?балл|балл последнего зачисленного')
BAD_SEAT = re.compile(r'вакант|численност[ьи] (?:обуч|студен)|результат\w* приема|перевод\w* (?:обуч|из)|ваканси|зачислено')
BAD_SCORE = re.compile(r'минимальн\w* (?:количеств\w* )?балл\w* (?:вступит|по (?:предмет|кажд)|по егэ)|успешн\w* прохожд|порог допуска|средн\w* (?:сумм\w* )?балл (?:егэ|по вступительн)')
FUND_B = re.compile(r'(?<!вне)\bбюджет|контрольн\w* цифр|\bкцп\b')
FUND_P = re.compile(r'(?<![а-я])платн|договорн|по договорам|контракт|внебюдж|коммерч')
FORM = re.compile(r'\b(очно[- ]заочн(?:ая|ое|ой|ую)|заочн(?:ая|ое|ой|ую)|очн(?:ая|ое|ой|ую))\b')
YR = re.compile(r'(?<!\d)(20[0-9]{2})(?:\s*[/–—-]\s*(20[0-9]{2}|\d{2})(?!\d))?(?!\d)')
DANGEROUS_CONTEXT = re.compile(r'\b(?:квота для|в пределах (?:особой|целевой|отдельной) квоты|иностранных граждан|второе высшее|ускорен\w* обучен|со второго курса|со 2 курса)')
def norm(s):
    return ' '.join(str(s or '').replace('\u00ad','').replace('\u200b','').replace('ё','е').replace('Ё','Е').casefold().split())
def text(tag):return ' '.join(tag.stripped_strings) if tag else ''
def compact(s):return ' '.join((s or '').split())
def one_year(s):
    years=set()
    for m in YR.finditer(s or ''):
        a=int(m[1]);b=m[2];years.add(a)
        if b and (int(b) not in ((a+1)%100,a+1) or ('/' not in m[0] and not re.search(r'учебн|уч\.\s*г',norm(s)))):
            years.add(int(b))
    return next(iter(years)) if len(years)==1 else None
def year_from(*scopes):
    # A nearer explicit but ambiguous year must not fall through to a broader heading.
    return next((one_year(s) for s in scopes if YR.search(s or '')),None)
def form_name(s):
    s=norm(s).replace('–','-').replace('—','-')
    xs=set(FORM.findall(s))
    if len(xs)!=1:return ''
    v=xs.pop();base='Очно-заочная' if v.startswith('очно') and 'заоч' in v else ('Заочная' if v.startswith('заоч') else 'Очная')
    if 'дот' in s or 'дистанцион' in s:base+=' с ДОТ'
    return base
def amount(s,field):
    s=norm(s)
    if field=='tuitionPerYear':
        s=re.sub(r'\s*(?:₽|руб\.?|рублей|рубля|рубль)(?:\s*(?:/|в|за|на)\s*(?:учебный\s+)?год)?\s*$','',s)
        s=re.sub(r'\s*(?:[,.]00)$','',s)
    if re.fullmatch(r'\d{1,3}(?: \d{3})+',s):s=s.replace(' ','')
    if not re.fullmatch(r'\d+(?:[.,]\d{1,3})?',s):return None
    v=float(s.replace(',','.'))
    if 'Gpa' in field:return v if 2<=v<=5 else None
    if not v.is_integer():return None
    v=int(v)
    if 'Score' in field:return v if 1<=v<=410 else None
    return v if 0<=v<=(10_000_000 if field=='tuitionPerYear' else 100_000) else None
def html_grid(table):
    rows=[];carry={}
    for tr in table.find_all('tr'):
        if tr.find_parent('table') is not table:continue
        tags=tr.find_all(['th','td'],recursive=False)
        if not tags:continue
        cells={i:v for i,(left,v) in carry.items()}
        nxt={i:(left-1,v) for i,(left,v) in carry.items() if left>1}
        i=0
        for tag in tags:
            while i in cells:i+=1
            try:cspan=max(1,min(40,int(tag.get('colspan',1))));rspan=max(1,min(200,int(tag.get('rowspan',1))))
            except (ValueError,TypeError):return []
            v=compact(text(tag))
            for k in range(i,i+cspan):
                cells[k]=v
                if rspan>1:nxt[k]=(rspan-1,v)
            i+=cspan
        carry=nxt
        rows.append([cells.get(j,'') for j in range(max(cells)+1)])
    return rows
def headers_for(rows,first):
    # Only structural header rows directly above this data; never absorb a later year or data row.
    head=rows[:first][-12:];n=len(rows[first])
    hs=['' for _ in range(n)]
    for row in head:
        if len(row)!=n or len(set(row))<=1 or any(CODE.search(x) for x in row):continue
        if sum(bool(re.fullmatch(r'\d+(?:[,.]\d+)?',x)) and not re.fullmatch(r'20\d{2}',x) for x in row)>1:continue
        for j,x in enumerate(row):
            if x and norm(x) not in norm(hs[j]):hs[j]=compact(hs[j]+' '+x)
    return hs
def column(hs,pat):return next((i for i,h in enumerate(hs) if re.search(pat,norm(h))),None)
def at(row,i):return row[i] if i is not None and i<len(row) else ''
def check_title(s):
    return 3<len(s)<=230 and bool(re.search(r'[А-Яа-яЁё]{3}',s)) and not re.match(r'(?i)код|наименование|очная|заочная|высшее образование|среднее профессиональное образование',s)
def headings_before(table):
    # Only the nearest heading per hierarchy level; never borrow a previous sibling section's caption.
    result=[];level=7
    for h in table.find_all_previous(HEAD):
        rank=int(h.name[1])
        if rank<level:
            result.append(text(h));level=rank
            if rank==1:break
    return result
def observation(code,field,value,year,form,url,label,profile='',base='',page=None):
    return dict(code=code,field=field,value=value,year=year,form=form,profile=compact(profile),base=compact(base),
                url=url,label=compact(label)[:260],**({'page':page} if page else {}))
def metric(h,context,code,raw):
    h=norm(h);ctx=norm(context);spo=code.split('.')[1] in ('01','02')
    if not h or re.search(r'квот|целев|особ[а-я]+ прав|отдельн[а-я]+ конкурс|из (?:них|числа)|иностран|инвалид|ускоренн|семестр',h):return None
    if 'вакант' in h or BAD_SEAT.search(h):return None
    b,p=bool(FUND_B.search(h)),bool(FUND_P.search(h))
    if b and p:return None
    if FEE.search(h) or (FEE.search(ctx) and ('полный срок' in h or re.search(r'руб|₽|1[- ]?й курс|первый курс',h))):
        if re.search(r'весь (?:срок|период)|полного курса|семестр|в месяц',h+' '+norm(raw)):return None
        if not re.search(r'(?:/|\bв |\bза |\bна )\s*(?:учебный )?год\b|годов\w* стоимост|1[- ]?й курс|первый курс',norm(raw)+' '+h+' '+ctx):return None
        if not re.search(r'руб|₽',norm(raw)+' '+h+' '+ctx):return None
        return 'tuitionPerYear'
    if SCORE.search(h) or (SCORE.search(ctx) and (b or p)):
        if re.search(r'средн.*(?:зачисленн|поступивш)',h) and not SCORE.search(h):return None
        if BAD_SCORE.search(h+' '+ctx) or ('средн' in h and not ('аттестат' in h and SCORE.search(h+' '+ctx))):return None
        if not (b or p):b,p=bool(FUND_B.search(ctx)),bool(FUND_P.search(ctx))
        if b==p:return None
        if spo and ('аттестат' not in h+' '+ctx):return None
        return ('minGpa' if spo else 'minScore')+('Budget' if b else 'Paid')
    if (b ^ p) and SEAT.search(ctx+' '+h) and not BAD_SEAT.search(ctx+' '+h):return 'budgetSeats' if b else 'paidSeats'
    return None
def parse_grid(rows,context,url,year,*,fixed_code='',titles=None,page=None,split_contexts=None,known_inst='',section_year=None):
    """Rows already rectangular (merged cells expanded); strict row × column scope."""
    names={};obs=[];rows=[[compact(c) for c in row] for row in rows if row]
    if not rows:return names,obs
    valid=lambda row:any(CODE.search(s) for s in row) if not fixed_code else bool(form_name(at(row,0)) and not re.search(r'форм[ауы]',norm(at(row,0))))
    first=next((i for i,r in enumerate(rows) if valid(r)),None)
    if first is None:return names,obs
    hs=headers_for(rows,first);ctx=norm(context)
    ni=column(hs,r'наименование (?:образовательной программы|профес|специал|направл|программ)|название (?:профес|специ|направл|программ)|^направление подготовки$|^специальность(?:/профессия)?$')
    fi=column(hs,r'^форм[ауы] (?:обучения|получения)|^форма$')
    pi=column(hs,r'профил|направленность|конкурсная группа');ci=column(hs,r'место осуществления|площадка|^корпус$');bi=column(hs,r'\bбаз[аеы]\b|уровень (?:исходного|предшествующего) образования|^уровень образования$')
    yi=column(hs,r'^год(?: приема| кампании| набора)?$')
    ii=column(hs,r'организац|учреждени|филиал')
    # An organization table must identify the institution for each row. Unknown or blank = skip.
    for row in rows[first:]:
        if len(row)!=len(hs):continue
        if ii is not None and (not known_inst or norm(known_inst)!=norm(at(row,ii))):continue
        if not valid(row):continue
        codes={c for x in row for c in CODE.findall(x)}
        if fixed_code:
            if codes and codes!={fixed_code}:continue
            code=fixed_code
        else:
            if len(codes)!=1:continue
            code=codes.pop()
        name=at(row,ni)
        if check_title(name):names.setdefault(code,name)
        for j,raw in enumerate(row):
            head=hs[j];cx=(split_contexts or {}).get(j,context)
            f=metric(head,cx,code,raw)
            if not f and norm(head)=='количество мест' and re.search(r'прием на (?:заоч|очн).*отделен|план приема',norm(cx)) and not BAD_SEAT.search(norm(cx)):
                explicit=norm(at(row,fi));b,p=bool(FUND_B.search(explicit)),bool(FUND_P.search(explicit))
                if b!=p:f='budgetSeats' if b else 'paidSeats'
            if not f:continue
            eff=year_from(at(row,yi),head,*(cx.split(' | ')),str(section_year or ''))
            if eff!=(year-1 if 'Score' in f or 'Gpa' in f else year):continue
            f1=form_name(at(row,fi));f2=form_name(head);form=f1 or f2 or form_name(cx)
            if not form or (f1 and f2 and f1!=f2):continue
            v=amount(raw,f)
            if v is not None:
                rb=at(row,bi);bn=norm(rb)
                base='После 9 класса' if 'основное общее' in bn else 'После 11 класса' if 'среднее общее' in bn else rb if 'баз' in norm(at(hs,bi)) else ''
                profile=' · '.join(x for x in (at(row,ci),at(row,pi)) if x)
                obs.append(observation(code,f,v,eff,form,url,head or context,profile,base,page))
    return names,obs

FA_TITLES={'экономика':('38.03.01','Экономика'),'менеджмент':('38.03.02','Менеджмент'),'государственное и муниципальное управление':('38.03.04','Государственное и муниципальное управление'),'бизнес-информатика':('38.03.05','Бизнес-информатика'),'информационные системы и технологии':('09.03.02','Информационные системы и технологии')}
def fa_stats(soup,url,year):
    names={};out=[]
    for tabs in soup.select('.js-tabs'):
        labels={str(b.get('data-index')):text(b) for b in tabs.select('button[data-index]') if 'статистик' in norm(text(b))}
        container=tabs.select_one('.js-tabs-content')
        if not container:continue
        for i,panel in enumerate(container.find_all(recursive=False)):
            if one_year(labels.get(str(i),''))!=year-1:continue
            for table in panel.find_all('table'):
                section=table.find_parent(class_='js-accordion')
                heading=norm(text(section.find(['h3','h4','h5']))) if section else ''
                if 'бакалавриат' not in heading:continue
                rows=html_grid(table)
                if not rows:continue
                hs=rows[0];ni=column(hs,r'направление|конкурсная группа');fi=column(hs,r'форм')
                for row in rows[1:]:
                    code_title=FA_TITLES.get(norm(at(row,ni)))
                    if not code_title:continue
                    code,title=code_title;names[code]=title;form=form_name(at(row,fi))
                    for j,h in enumerate(hs):
                        field=metric(h,heading,code,at(row,j))
                        if not field or not form:continue
                        v=amount(at(row,j),field)
                        if v is not None:out.append(observation(code,field,v,year-1,form,url,h))
    return names,out

def tulsu_card(soup,url,year):
    code=urlsplit(url).path.rstrip('/').rsplit('/',1)[-1]
    title=next((text(h) for h in soup.find_all(['h1','h2']) if re.match(re.escape(code)+r'(?:\s|$)',text(h))),None)
    if not CODE.fullmatch(code) or not title:return {},[]
    obs=[];doc=norm(text(soup));name=compact(title[len(code):]).strip(' :—–-')
    foot={}
    for kind,pat in [('план',r'план набора указан[^.]{0,35}(20\d{2})'),('стоимость',r'стоимость обучения указан[^.]{0,35}(20\d{2})')]:
        yrs=set(re.findall(pat,doc));foot[kind]=next(iter(yrs)) if len(yrs)==1 else ''
    for h in soup.find_all(['h3','h4']):
        label=text(h);ctx=norm(label);kind='план' if 'план набора' in ctx else ('стоимость' if 'стоимость обуч' in ctx else ('балл' if SCORE.search(ctx) else ''))
        if not kind:continue
        table=next((x for x in h.next_elements if isinstance(x,Tag) and x.name in ['table','h2','h3','h4']),None)
        ctx=label+' | '+foot.get(kind,'')
        if table and table.name=='table':
            grid=html_grid(table)
            # A TU card may have several unlabelled rows for the same form (different profiles).
            # Never equate, add or copy them to all profiles, even if the numbers happen to match.
            duplicate_forms={form_name(r[0]) for r in grid[1:] if sum(form_name(q[0])==form_name(r[0]) for q in grid[1:])>1}
            for ri,row in enumerate(grid[1:],1):
                _,found=parse_grid([grid[0],row],ctx,url,year,fixed_code=code)
                for fact in found:
                    if fact['form'] in duplicate_forms:
                        fact['profile']='Строка '+str(ri)+' таблицы «'+('План набора' if kind=='план' else 'Стоимость' if kind=='стоимость' else 'Проходные баллы')+'»: профиль не назван'
                obs+=found
        # Some cards put the result inline, others leave this heading EMPTY. Never read the next heading.
        if kind=='балл' and one_year(label)==year-1:
            for funding,fname in [('бюджет','minScoreBudget'),('платн','minScorePaid')]:
                for m in re.finditer(r'((?:очно[- ]заочная|заочная|очная))\s*[,;:( –-]*\s*('+funding+r'\w*)\s*[:–-]?\s*(\d{2,3})\b',norm(label)):
                    v=amount(m[3],fname)
                    if v is not None:obs.append(observation(code,fname,v,year-1,form_name(m[1]),url,label))
    return {code:name},obs

def generic_html(soup,url,year,inst=''):
    names={};obs=[];vacant='vacant' in urlsplit(url).path or 'вакант' in norm(text(soup.title))
    for t in soup.find_all('table',limit=100):
        if t.find('table'):continue # layout table, not a data table
        cap=text(t.caption);h=headings_before(t)
        ctx=' | '.join(x for x in [cap,*h,text(soup.title)] if x)
        n,o=parse_grid(html_grid(t),ctx,url,year,known_inst=inst);names.update(n)
        if not vacant:obs+=o
    # Mandatory disclosure microdata identifies programmes, not admissions quotas.
    for rec in soup.select('[itemprop="eduOp"], [itemprop="eduAccred"], tr'):
        c=rec.select_one('[itemprop~="eduCode"]');n=rec.select_one('[itemprop~="eduName"]')
        if c and n and CODE.fullmatch(text(c)) and check_title(text(n)):names.setdefault(text(c),text(n))
    return names,obs

def parse_pdf(body,url,year,inst='',ref=''):
    """Bounded, text-only fallback. No guessing positional numbers in damaged/scanned PDFs."""
    if not body.startswith(b'%PDF') or len(body)>12_000_000:return {},[],'invalid-pdf'
    try:
        from pypdf import PdfReader
        reader=PdfReader(io.BytesIO(body),strict=False)
        if reader.is_encrypted:return {},[],'encrypted'
        if len(reader.pages)>100:return {},[],'too-many-pages'
        texts=[p.extract_text(extraction_mode='layout') or '' for p in reader.pages[:35]]
    except Exception:return {},[],'unreadable-pdf'
    if not any(len(s.strip())>20 for s in texts):return {},[],'scan-or-no-text'
    names={};obs=[]
    # A regional order contains several institutions and vertically merged rows; never attach
    # its figures to the institution on whose server a copy happens to be hosted.
    first=norm(texts[0][:5000]);regional='министерств' in first and ('организациях, находящихся' in first or 'организациях, реализующих' in first)
    if regional:return {},[],'multi-institution-document'
    try:
        import pdfplumber
        pdf=pdfplumber.open(io.BytesIO(body))
    except Exception:pdf=None
    try:
        for ix,txt in enumerate(texts):
            if not txt:continue
            # Headers and purpose must be explicit IN the document (not guessed from its URL).
            lead=txt[:650] if not CODE.search(txt) else txt[:CODE.search(txt).start()]
            firstlead=texts[0][:800].split('\n\n\n\n')[0].strip() or texts[0][:660]
            context=' | '.join([compact(lead)[:760],compact(firstlead)[:760],compact(ref)])
            tables=pdf.pages[ix].extract_tables() if pdf else []
            if not tables: # pypdf layout: only column-aligned text, not arbitrary near-code numbers.
                tables=[[[compact(x) for x in re.split(r'\s{2,}|\s*\|\s*',l.strip())] for l in txt.splitlines() if l.strip()]]
            for grid in tables:
                if not grid:continue
                n,o=parse_grid(grid,context,url,year,page=ix+1,known_inst=inst)
                if (urlsplit(url).hostname or '').removeprefix('www.')=='tsput.ru':
                    nx,ox=tsput_pdf_grid(grid,context,url,year,ix+1);n.update(nx);o.extend(ox)
                names.update(n);obs.extend(o)
    except Exception:return {},[],'ambiguous-pdf-layout'
    finally:
        if pdf:pdf.close()
    return names,obs,'parsed-pdf' if obs else 'no-scoped-facts'

def fa_programme_tables(soup,url,year):
    """Tula branch only. Prices are annual, quotas are already inside 'всего мест'."""
    names={};out=[]
    for table in soup.select('.text-content table'):
        region=table.find_parent(class_='text-content')
        near=table.find_previous('p')
        local_form=form_name(text(near))
        if not local_form or 'бакалавр' not in norm(text(soup)).replace('\u200b',''):continue
        titles=[text(h) for h in soup.find_all(HEAD) if ('стоимость обучения на' in norm(text(h)) or 'количество мест для приема' in norm(text(h)))]
        titles += [text(x) for x in region.find_all('p') if 'количество мест для приема' in norm(text(x))]
        if one_year(' '.join(titles))!=year:continue
        rows=html_grid(table)
        first=next((i for i,r in enumerate(rows) if CODE.search(at(r,0))),None)
        if first is None:continue
        hs=headers_for(rows,first)
        for r in rows[first:]:
            if len(r)!=len(hs):continue
            code=CODE.search(r[0])
            if not code:continue
            c=code[0];n=compact(r[0].replace(c,'').replace('\u200b',''))
            if check_title(n):names[c]=n
            for i,h in enumerate(hs):
                field=metric(h,'План приема '+str(year),c,r[i])
                if not field or field not in ('tuitionPerYear','budgetSeats','paidSeats'):continue
                if field.endswith('Seats') and 'всего мест' not in norm(h):continue
                value=amount(r[i].replace('\u200b',''),field)
                if value is not None:out.append(observation(c,field,value,year,local_form,url,h,profile=r[1]))
    return names,out

def college_admission(soup,url,year):
    """Admission tables with explicit section rows for campus, 9/11 classes and funding."""
    names={};out=[]
    title=[text(x) for x in soup.select('.zag_center,h1,h2,h3,caption') if re.search(r'приемн\w* кампани|план приема',norm(text(x))) and YR.search(text(x))]
    if one_year(' '.join(title))!=year:return names,out
    for table in soup.find_all('table'):
        rows=html_grid(table)
        if len(rows)<3 or 'план приема' not in norm(' '.join(rows[0])):continue
        hs=[' '.join([a,b]) for a,b in zip(rows[0],rows[1])]
        campus=base=field=''
        for r in rows[2:]:
            if len(r)!=len(hs):continue
            if len(set(r))==1:
                val=r[0];nv=norm(val)
                if 'на базе' in nv:
                    base='После 9 класса' if re.search('основного общего|9 клас',nv) else ('После 11 класса' if re.search('среднего общего|11 клас',nv) else '')
                    b,p=bool(FUND_B.search(nv)),bool(FUND_P.search(nv))
                    field=('budgetSeats' if b else 'paidSeats') if b!=p else ''
                else:campus=val;base=field=''
                continue
            if not base or not field or not campus:continue
            found=CODE.findall(r[1])
            if len(found)!=1:continue
            c=found[0]
            title,_,profile=r[1].replace(c,'').strip().partition('Профиль:')
            if check_title(title):names[c]=title
            for i,h in enumerate(hs):
                form=form_name(h)
                if not form:continue
                v=amount(r[i],field)
                if v is not None:out.append(observation(c,field,v,year,form,url,h,profile=compact(' · '.join(x for x in (campus,profile) if x)),base=base))
    return names,out

def tsput_pdf_grid(rows,context,url,year,page):
    """ТГПУ: Б/К within separate 'всего / очная / заочная' column pairs.
    The named, dated university table is recognized by its geometry, not just its filename.
    """
    n={};o=[]
    if not rows:return n,o
    clean=lambda x:compact(str(x or '').replace('\n',' '))
    rows=[[clean(c) for c in r] for r in rows]
    if one_year(context)!=year or not (SEAT.search(norm(context)) or 'количество мест для приема' in norm(context)):return n,o
    if not any('код' in norm(at(r,0)) and 'профил' in norm(' '.join(r[:3])) for r in rows[:5]):return n,o
    if not any(norm(at(r,3))=='б' and norm(at(r,4))=='к' and norm(at(r,5))=='б' and norm(at(r,6))=='к' for r in rows[:6]):return n,o
    if not any('всего' in norm(at(r,3)) and form_name(at(r,5))=='Очная' and form_name(at(r,7))=='Заочная' for r in rows[:6]):return n,o
    for r in rows:
        c=at(r,0);name=at(r,1);profile=at(r,2)
        if not CODE.fullmatch(c) or not check_title(name) or not profile:continue
        n[c]=name
        for j,form in [(5,'Очная'),(7,'Заочная')]:
            for off,f in enumerate(('budgetSeats','paidSeats')):
                v=amount(at(r,j+off),f)
                if v is not None:o.append(observation(c,f,v,year,form,url,'План приёма • Б/К по форме',profile,page=page))
    return n,o

def mosina_card(soup,url,year):
    """Колледж Мосина: итог конкурса аттестатов имеет собственную сноску (год+бюджет)."""
    if (urlsplit(url).hostname or '')!='abitur71.tsu.tula.ru' or '/college-programmes/' not in urlsplit(url).path:return {},[]
    heading=next((text(h) for h in soup.select('h2') if CODE.match(text(h))),None)
    if not heading:return {},[]
    c=CODE.match(heading)[0];name=compact(heading[len(c):])
    if c.split('.')[1] not in ('01','02') or not check_title(name):return {},[]
    doc=norm(text(soup));base=''
    # Only introductory labels, not incidental descriptions of school curricula.
    bases=set(re.findall(r'на базе (9|11) класс',doc))
    if len(bases)==1:base='После '+bases.pop()+' класса'
    foot={}
    for k,pattern in [('seat',r'план набора указан[^.]{0,35}(20\d{2})'),('fee',r'стоимость обучения указана[^.]{0,35}(20\d{2})'),('score',r'проходной балл указан[^.]{0,35}(20\d{2})[^.]{0,15}\(бюджетные места\)')]:
        years=set(re.findall(pattern,doc));foot[k]=int(next(iter(years))) if len(years)==1 else None
    obs=[];forms=set()
    for h in soup.find_all(['h4','h5']):
        label=norm(text(h));seat='план набора' in label;fee='стоимость платного обучения' in label
        if not (seat or fee) or foot['seat' if seat else 'fee']!=year:continue
        t=next((x for x in h.next_elements if isinstance(x,Tag) and x.name in ['h2','h3','h4','h5','table']),None)
        if not t or t.name!='table':continue
        _,os=parse_grid(html_grid(t),('План набора ' if seat else 'Стоимость обучения ')+str(year),url,year,fixed_code=c)
        for ob in os:
            forms.add(ob['form']);ob['base']=base;obs.append(ob)
    values={m[1] for m in re.finditer(r'конкурс среднего балла аттестата[^.]{0,130}проходной балл\s*\(бюджетные места\)\s*:\s*([2-5](?:[.,]\d{1,3})?)(?![\d.,])',doc)}
    if len(forms)==1 and len(values)==1 and foot['score']==year-1:
        v=amount(values.pop(),'minGpaBudget')
        if v is not None:obs.append(observation(c,'minGpaBudget',v,year-1,forms.pop(),url,'Проходной балл аттестата · бюджетные места',base=base))
    return {c:name},obs
