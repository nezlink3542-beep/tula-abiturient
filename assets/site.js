
'use strict';
/* ================= УТИЛИТЫ ================= */
const $=s=>document.querySelector(s), $$=s=>Array.from(document.querySelectorAll(s));
const IS_LOCAL=window.location.hostname==='localhost'||window.location.hostname==='127.0.0.1';
const esc=s=>String(s??'').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
const CLEAN=s=>String(s??'').replace(/[\u00AD\u200B-\u200D\uFEFF]/g,'').replace(/\s+/g,' ').trim();
const strictHttpUrl=v=>typeof v==='string'&&(v.startsWith('http://')||v.startsWith('https://'))?v:null;
const norm=s=>CLEAN(s).toLowerCase().replace(/ё/g,'е');
const fmt=n=>Number(n||0).toLocaleString('ru-RU');
const UNKNOWN='уточняется на сайте ПК';
const known=v=>typeof v==='number'&&Number.isFinite(v)&&v>=0;
const num=v=>known(v)?v:null;
const gpaStr=v=>known(v)?String(v).replace('.',','):UNKNOWN;
const stat=(v,unit='')=>known(v)?fmt(v)+unit:UNKNOWN;
const orderNum=(a,b,desc=false)=>a==null?(b==null?0:1):b==null?-1:(desc?b-a:a-b);
const fieldNames={budgetSeats:'Бюджетных мест',paidSeats:'Платных мест',tuitionPerYear:'Стоимость за год',minScoreBudget:'Проходной на бюджет',minScorePaid:'Проходной на платное',minGpaBudget:'Балл аттестата, бюджет',minGpaPaid:'Балл аттестата, платное'};
function officialHref(val){try{if(typeof val!=='string'||!/^https?:\/\//i.test(val))return '';const u=new URL(val);return !u.username&&!u.password&&['http:','https:'].includes(u.protocol)?u.href:''}catch(_){return ''}}
function sourceLink(url,label,cls='source-link'){const safe=officialHref(url);return safe?'<a class="'+cls+'" href="'+esc(safe)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+'</a>':''}
function factText(k,v){return k.includes('Gpa')?gpaStr(v):stat(v,k==='tuitionPerYear'?' ₽':'')}

const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const debounce=(fn,ms)=>{let t;return(...a)=>{clearTimeout(t);t=setTimeout(()=>fn(...a),ms)}};
const plural=(n,f)=>{n=Math.abs(n)%100;const d=n%10;if(n>10&&n<20)return f[2];if(d>1&&d<5)return f[1];if(d===1)return f[0];return f[2]};
const store={get(k,d){try{const v=localStorage.getItem(k);return v?JSON.parse(v):d}catch(e){return d}},set(k,v){try{localStorage.setItem(k,JSON.stringify(v))}catch(e){}}};
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches;

/* ================= СПРАВОЧНИКИ ================= */
const R='Русский язык',M='Математика (проф.)',I='Информатика',F='Физика',H='Химия',B='Биология',O='Обществознание',HI='История',L='Литература',IN='Иностранный язык',G='География';
const SUBJECTS=[R,M,I,F,H,B,O,HI,L,IN,G];
const SHORT={[R]:'Русский',[M]:'Математика',[I]:'Информатика',[F]:'Физика',[H]:'Химия',[B]:'Биология',[O]:'Общество',[HI]:'История',[L]:'Лит-ра',[IN]:'Иностранный',[G]:'География'};
const SUBJ_OVERRIDE={
'37.03.01':[[R],[B],[M,O]],'37.05.01':[[R],[B],[M,H]],'45.03.02':[[R],[IN],[HI,L]],'45.03.01':[[R],[L],[IN,HI]],
'42.03.02':[[R],[L],[O,HI]],'42.03.01':[[R],[O],[HI,L]],'42.03.05':[[R],[O],[HI,L]],'33.05.01':[[R],[H],[B]],
'04.03.01':[[R],[H],[M,F,B]],'04.05.01':[[R],[H],[M,F,B]],'06.03.01':[[R],[B],[H,M,F]],'19.03.01':[[R],[M],[H,B,F,I]],
'54.03.01':[[R],[L],[O,HI]],'07.03.01':[[R],[M],[F,I]],'49.03.01':[[R],[B],[O,M]],'49.03.02':[[R],[B],[O,M]],
'38.03.05':[[R],[M],[I,O,HI]],'05.03.06':[[R],[B],[G,H,M]],'46.03.01':[[R],[HI],[O,L,IN]],'46.03.02':[[R],[HI],[O,IN,L]],
'39.03.01':[[R],[O],[M,HI,I]],'39.03.02':[[R],[O],[HI,M,B]],'39.03.03':[[R],[O],[HI,M,B]],'41.03.04':[[R],[O],[HI,IN]],
'47.03.02':[[R],[O],[HI,L]],'47.03.03':[[R],[O],[HI,L]],'48.03.01':[[R],[O],[HI,L]],
'50.03.01':[[R],[L],[O,HI,IN]],'50.03.04':[[R],[L],[O,HI,IN]],'51.03.02':[[R],[L],[O,HI]],'52.03.01':[[R],[L],[O,HI]],
'52.03.02':[[R],[L],[O,HI]],'52.05.01':[[R],[L],[O,HI]],'53.03.02':[[R],[L],[O,HI]],'21.03.01':[[R],[M],[F,I,H]],
'21.03.02':[[R],[M],[F,I,G]],'22.03.01':[[R],[M],[F,I,H]],'29.03.03':[[R],[M],[F,I,H]],'20.03.01':[[R],[M],[F,I,H,B]],
'35.03.04':[[R],[B],[M,H,G]],'35.03.06':[[R],[M],[F,I,B]],'17.05.01':[[R],[M],[F,I]],'17.05.02':[[R],[M],[F,I]],
'21.05.04':[[R],[M],[F,I]],'24.03.02':[[R],[M],[F,I]],'24.05.01':[[R],[M],[F,I]],'24.05.02':[[R],[M],[F,I]],
'24.05.06':[[R],[M],[F,I]],'27.03.01':[[R],[M],[F,I]],'27.03.02':[[R],[M],[F,I]],'27.03.04':[[R],[M],[F,I]],'27.03.05':[[R],[M],[F,I]]};
function subjectsFor(code){
  if(SUBJ_OVERRIDE[code])return SUBJ_OVERRIDE[code];
  const g=code.slice(0,2),tech=[[R],[M],[F,I]],it=[[R],[M],[I,F]];
  const map={'01':it,'02':it,'08':tech,'09':it,'10':it,'11':tech,'12':tech,'13':tech,'15':tech,'18':[[R],[M],[H,F,I]],'23':tech,
  '31':[[R],[H],[B]],'38':[[R],[M],[O,HI,I]],'40':[[R],[O],[HI,I]],'43':[[R],[O],[HI,M]],'44':[[R],[O],[M,HI,I]]};
  return map[g]||[[R],[M],[O,F,I]];
}
const GROUP_NAMES={'01':'Математика и механика','02':'Компьютерные науки','04':'Химия','05':'Науки о Земле','06':'Биология','07':'Архитектура','08':'Строительство','09':'Информатика и ВТ','10':'Информационная безопасность','11':'Электроника','12':'Приборостроение','13':'Энергетика','15':'Машиностроение','17':'Оружейные системы','18':'Химические технологии','19':'Биотехнологии','20':'Техносферная безопасность','21':'Нефтегаз и геодезия','22':'Материаловедение','23':'Наземный транспорт','24':'Авиация и ракетная техника','27':'Управление в техсистемах','29':'Лёгкая промышленность','31':'Клиническая медицина','33':'Фармация','34':'Сестринское дело','35':'Сельское хозяйство','36':'Ветеринария','37':'Психология','38':'Экономика и управление','39':'Социология и соцработа','40':'Юриспруденция','41':'Политология','42':'СМИ и коммуникации','43':'Сервис и туризм','44':'Образование и педагогика','45':'Языкознание','46':'История и архивы','47':'Философия','48':'Теология','49':'Физкультура','50':'Искусствознание','51':'Культура','52':'Театр','53':'Музыка','54':'Изобразительное искусство'};
const CANON={'38.02.01':1,'38.02.08':1,'09.02.07':1,'09.02.12':1,'54.01.20':1,'08.02.10':1,'13.02.07':1,'23.02.01':1,'23.02.06':1,'27.02.03':1};
const IT_FIX={
'IT Колледж «Академия ТОП»|09.02.11':['Разработка и управление программным обеспечением','Разработка программного обеспечения'],
'IT Колледж «Академия ТОП»|54.01.20':['Графический дизайнер','Компьютерная графика и дизайн'],
'IT Колледж «Академия ТОП»|10.02.05':['Обеспечение информационной безопасности автоматизированных систем','Кибербезопасность'],
'IT Колледж «Академия ТОП»|42.02.01':['Реклама','Цифровой маркетинг, медиа и PR'],
'IT Колледж «Академия ТОП»|09.02.13':['Интеграция решений с применением технологий искусственного интеллекта','Специалист по работе с ИИ'],
'IT Колледж «Академия ТОП»|40.02.04':['Юриспруденция','Цифровая юриспруденция']};
const HUES=['#F6A21E','#2E6BFF','#0FA36B','#7A4FE0','#E5484D','#7BB026','#0FB5CE','#D6409F'];
const TRAJ_LABEL={'9_spo':'После 9 · колледж','11_vuz':'После 11 · вуз','11_spo':'После 11 · колледж'};
const DORM_LABEL={all:'Общежитие: не важно',yes:'С общежитием',no:'Без общежития'};
const LEVEL_LABEL={all:'Все уровни',bak:'Бакалавриат',spec:'Специалитет',spo:'СПО'};

/* ================= СОСТОЯНИЕ ================= */
const state={programs:[],byKey:new Map(),cities:[],cityCounts:{},updated:'—',demo:false,
  traj:null,ege:{},gpa:4.2,
  filters:{q:'',fund:'all',city:'all',dorm:'all',level:'all',sort:'rec',institutionType:'all',subject:'all'},
  visible:24,filtered:[],favs:[],compare:[]};
const PAGE=24;
const keyOf=p=>p.shortInst+'|'+p.code;
const hasEge=()=>SUBJECTS.some(s=>(state.ege[s]||0)>0);
const gpaActive=()=>state.traj==='9_spo'||state.traj==='11_spo';
const scoresActive=()=>hasEge()||gpaActive();
function fundLabel(v){
  if(v==='budget')return scoresActive()?'Бюджет · не ниже прошлого проходного':'Есть бюджетные места';
  if(v==='paid')return scoresActive()?'Платно · не ниже прошлого проходного':'Есть платные места';
  return 'Все варианты';
}

/* ================= НОРМАЛИЗАЦИЯ ================= */
function normalize(raw,i){
  const p={...raw};
  ['institution','shortInst','city','code','title','duration','form','dormitory','address','contacts','sourceLabel'].forEach(k=>{p[k]=CLEAN(p[k])});
  p.sourceUrl=strictHttpUrl(p.sourceUrl);
  p.scoresUrl=strictHttpUrl(p.scoresUrl);
  p.description=CLEAN(p.description).replace(/\.\.(?!\.)/g,'.');
  p.docs=(Array.isArray(p.docs)?p.docs:[]).map(CLEAN);
  p.modes=(Array.isArray(p.modes)&&p.modes.length?p.modes.map(CLEAN):(String(p.code).split('.')[1]==='03'||String(p.code).split('.')[1]==='05'?['11_vuz']:['9_spo','11_spo']));
  p.requiredSubjects=(Array.isArray(p.requiredSubjects)?p.requiredSubjects:subjectsFor(p.code)).map(g=>g.map(CLEAN));
  p.title=p.title.replace(/\s+квалификация$/i,'').trim();
  let profile='';
  const fix=IT_FIX[p.shortInst+'|'+p.code];
  if(fix){p.title=fix[0];profile=fix[1]}
  const lvl=(p.code||'').split('.')[1]||'';
  const level=lvl==='03'?'bak':lvl==='05'?'spec':'spo';
  const o={...p,id:i+1,key:keyOf(p),level,isVuz:level!=='spo',profile,
    levelName:level==='bak'?'Бакалавриат':level==='spec'?'Специалитет':'СПО',
    groupName:GROUP_NAMES[(p.code||'').slice(0,2)]||'Другое',
    budgetSeats:num(p.budgetSeats),paidSeats:num(p.paidSeats),tuitionPerYear:num(p.tuitionPerYear),
    dormitory:p.dormitory||'Нет',hasDorm:String(p.dormitory||'').startsWith('Есть'),
    titleUncertain:!!p.titleUncertain,dupNote:''};
  o.originalFacts={...Object.fromEntries(Object.keys(fieldNames).map(k=>[k,num(p[k])]))};
  o.originalScope=p.displayScope||'';
  applyScope(o,null);
  o.declaredSubjects=o.modes.includes('11_vuz')&&Array.isArray(raw.requiredSubjects)?raw.requiredSubjects.flat().map(CLEAN).filter(Boolean):[];
  o.hay=norm(o.title+' '+o.profile+' '+o.institution+' '+o.shortInst+' '+o.code+' '+o.city+' '+o.groupName);
  return o;
}
function applyScope(p,traj,fund='all'){
  let facts=p.originalFacts,scope=p.originalScope;
  if(traj&&traj.endsWith('_spo')&&Array.isArray(p.variants)&&p.variants.length){
    const cls=traj==='9_spo'?'9':'11';
    const list=p.variants.filter(v=>v.base&&new RegExp('(?:^|[^0-9])'+cls+'(?:[^0-9]|$)').test(v.base));
    const full=list.filter(v=>v.form==='Очная');const selected=full.length?full:list;
    if(selected.length===1){const v=selected[0];facts=Object.fromEntries(Object.entries(v.facts).map(([k,e])=>[k,e.value]));scope=[v.form,v.profile,v.base].filter(Boolean).join(' · ')}
    else {facts={};scope=list.length?'Несколько вариантов: см. источники':'Для выбранной базы цифры не подтверждены'}
  }
  if((fund==='budget'||fund==='paid')&&Array.isArray(p.variants)){
    const field=fund==='budget'?'budgetSeats':'paidSeats';
    const thr=(p.isVuz?'minScore':'minGpa')+(fund==='budget'?'Budget':'Paid');
    let eligible=p.variants.filter(v=>known(v.facts?.[field]?.value)&&v.facts[field].value>0);
    if(traj?.endsWith('_spo')){const n=traj==='9_spo'?'9':'11';eligible=eligible.filter(v=>v.base&&new RegExp('(?:^|[^0-9])'+n+'(?:[^0-9]|$)').test(v.base))}
    const useScores=p.isVuz?hasEge():gpaActive();
    eligible.sort((a,b)=>(useScores?Number(known(b.facts[thr]?.value))-Number(known(a.facts[thr]?.value)):0)
      ||Number(b.form==='Очная')-Number(a.form==='Очная')||Number(!b.profile&&!b.base)-Number(!a.profile&&!a.base));
    if(eligible.length){const v=eligible[0];facts=Object.fromEntries(Object.entries(v.facts).map(([k,e])=>[k,e.value]));scope=[v.form,v.profile,v.base].filter(Boolean).join(' · ')}
  }
  for(const k of Object.keys(fieldNames))p[k]=num(facts[k]);
  p.displayScope=scope;
  p.onlyPaid=p.budgetSeats===0&&p.paidSeats>0;
  p.onlyBudget=p.paidSeats===0&&p.budgetSeats>0;
  p.noSeats=p.budgetSeats===0&&p.paidSeats===0;
  p.thrBudget=p.isVuz?p.minScoreBudget:p.minGpaBudget;
  p.thrPaid=p.isVuz?p.minScorePaid:p.minGpaPaid;
  const thr=p.thrBudget??p.thrPaid;p.thrRatio=thr===null?null:thr/(p.isVuz?300:5);
  p.fundName=p.onlyPaid?'только платно':p.onlyBudget?'только бюджет':p.noSeats?'нет мест по плану':p.budgetSeats>0&&p.paidSeats>0?'бюджет и платно':p.budgetSeats>0?'есть бюджет':p.paidSeats>0?'есть платные места':'финансирование уточняется';
}
function flagDuplicates(){
  const groups={};
  state.programs.forEach(p=>{const k=p.shortInst+'|'+norm(p.title);(groups[k]=groups[k]||[]).push(p)});
  Object.values(groups).forEach(g=>{
    if(new Set(g.map(p=>p.code)).size>1){
      g.forEach(p=>{
        if(!CANON[p.code]){
          p.titleUncertain=true;
          p.dupNote='Название совпадает с другой программой этого заведения (коды: '+g.map(x=>x.code).join(', ')+'). Возможная ошибка источника — уточните точное название в приёмной комиссии.';
        }
      });
    }
  });
}

/* ================= ШАНСЫ ================= */
function computeChance(p){
  if(p.isVuz?!hasEge():!gpaActive())return null;
  let sum=p.isVuz?0:state.gpa;const bd=[],missing=[];
  if(p.isVuz)for(const group of p.requiredSubjects){
    let chosen=null,score=0;
    for(const subject of group){const val=state.ege[subject]||0;if(val>score){chosen=subject;score=val}}
    if(!chosen)missing.push(group[0]);sum+=score;bd.push({group,chosen,score});
  }
  const comparable=(!p.isVuz||bd.length>0)&&missing.length===0;
  const delta=(threshold,seats)=>comparable&&known(threshold)&&seats!==0?Number((sum-threshold).toFixed(2)):null;
  const b=delta(p.thrBudget,p.budgetSeats),q=delta(p.thrPaid,p.paidSeats),d=b??q;
  const label=d===null?(missing.length?'Укажите недостающие предметы':'Нет сопоставимого проходного балла'):
    (b!==null?'Бюджет: ':'Платное: ')+(d===0?'на уровне прошлогоднего балла':(d>0?'выше на ':'ниже на ')+gpaStr(Math.abs(d)));
  return {mode:p.isVuz?'ege':'gpa',sum,bd,missing,deltaB:b,deltaP:q,rank:d===null?null:d/(p.isVuz?300:5),tier:d===null?'miss':d<0?'bad':d>0?'ok':'warn',label,
    passBudget:b!==null&&b>=0,paidPass:q!==null&&q>=0};
}

/* ================= ТОСТЫ ================= */
function toast(msg,type,action){
  const box=$('#toasts'),el=document.createElement('div');
  el.className='toast '+(type||'');
  const icon=type==='ok'?'i-check':type==='bad'?'i-alert':type==='info'?'i-spark':'i-star';
  el.innerHTML='<svg class="ic"><use href="#'+icon+'"/></svg><span>'+esc(msg)+'</span>';
  let done=false;
  const kill=()=>{if(done)return;done=true;el.classList.add('out');setTimeout(()=>el.remove(),300)};
  if(action){const b=document.createElement('button');b.textContent=action.label;b.onclick=()=>{action.fn();kill()};el.appendChild(b)}
  box.appendChild(el);setTimeout(kill,action?6500:4200);
  while(box.children.length>4)box.firstChild.remove();
}

/* ================= ФИЛЬТРАЦИЯ ================= */
function applyFilters(){
  state.programs.forEach(p=>applyScope(p,state.traj,state.filters.fund));
  const f=state.filters,terms=norm(f.q).split(/\s+/u).filter(Boolean);
  let list=state.programs.filter(p=>{
    if(state.traj&&!p.modes.includes(state.traj))return false;
    if(!terms.every(word=>p.hay.includes(word)))return false;
    if(f.institutionType!=='all'&&f.institutionType!==p.institutionType)return false;
    if(f.subject!=='all'&&!p.declaredSubjects.includes(f.subject))return false;
    if(f.city!=='all'&&p.city!==f.city)return false;
    if(f.dorm==='yes'&&!p.hasDorm)return false;
    if(f.dorm==='no'&&p.hasDorm)return false;
    if(f.level!=='all'&&p.level!==f.level)return false;
    if(f.fund==='budget'){if(p.budgetSeats<=0)return false;const ch=computeChance(p);if(ch&&!ch.passBudget)return false}
    if(f.fund==='paid'){if(p.paidSeats<=0)return false;const ch=computeChance(p);if(ch&&!ch.paidPass)return false}
    return true;
  });
  const withCh=list.map(p=>({p,ch:computeChance(p)}));
  const s=f.sort;
  withCh.sort((a,b)=>{
    if(s==='name')return a.p.title.localeCompare(b.p.title,'ru');
    if(s==='thrAsc')return orderNum(a.p.thrRatio,b.p.thrRatio);
    if(s==='thrDesc')return orderNum(a.p.thrRatio,b.p.thrRatio,true);
    if(s==='costAsc')return orderNum(a.p.tuitionPerYear,b.p.tuitionPerYear);
    if(s==='costDesc')return orderNum(a.p.tuitionPerYear,b.p.tuitionPerYear,true);
    const order=orderNum(a.ch?.rank??null,b.ch?.rank??null,true);if(order)return order;
    if((b.p.budgetSeats>0)!==(a.p.budgetSeats>0))return (b.p.budgetSeats>0)-(a.p.budgetSeats>0);
    return orderNum(a.p.thrRatio,b.p.thrRatio);
  });
  state.filtered=withCh;
}

/* ================= КАРТОЧКИ ================= */
function fundBadge(p){
  if(p.onlyPaid)return '<span class="fund-badge fp" title="Для показанного варианта бюджетных мест нет">только платно</span>';
  if(p.onlyBudget)return '<span class="fund-badge fb" title="Для показанного варианта платных мест нет">только бюджет</span>';
  return '';
}
function thrStr(p,v){return known(v)?(p.isVuz?fmt(v)+' балл.':gpaStr(v)):UNKNOWN}
function subjChips(p){
  if(!p.isVuz){
    const t=p.thrBudget!=null?p.thrBudget:p.thrPaid;
    return '<span class="schip gpa">'+(known(t)?'Проходной: '+gpaStr(t):'По аттестату')+(p.onlyPaid?' (платно)':'')+'</span><span class="schip">без ЕГЭ</span>';
  }
  return p.requiredSubjects.map(g=>g.length>1
    ?'<span class="schip alt">'+g.map(s=>esc(SHORT[s]||s)).join(' / ')+'</span>'
    :'<span class="schip">'+esc(SHORT[g[0]]||g[0])+'</span>').join('');
}
function chanceHTML(p,ch){
  if(!ch){
    const pieces=[];
    if(known(p.thrBudget))pieces.push('Бюджет: <b>'+thrStr(p,p.thrBudget)+'</b>');
    if(known(p.thrPaid))pieces.push('Платно: <b>'+thrStr(p,p.thrPaid)+'</b>');
    return '<div class="ch-thr">'+(pieces.length?'Проходной за '+esc((p.campaignYear||0)-1)+': '+pieces.join(' · '):'Проходной балл: '+UNKNOWN)+'</div>';
  }
  const line=(label,d)=>d==null?'':label+': '+(d>0?'+':'')+String(d).replace('.',',');
  return '<div class="chance"><div class="ch-top"><span class="ch-label tier-'+ch.tier+'"><span class="st"></span>'+esc(ch.label)+'</span></div><div class="ch-paid">'+(ch.mode==='ege'?'Введённая сумма: ':'Ваш аттестат: ')+esc(String(ch.sum).replace('.',','))+
    (ch.missing.length?' · не указаны: '+ch.missing.map(x=>esc(SHORT[x]||x)).join(', '):'')+'</div>'+
    (ch.deltaB!=null&&ch.deltaP!=null?'<div class="ch-paid">'+line('Бюджет',ch.deltaB)+' · '+line('Платно',ch.deltaP)+'</div>':'')+'</div>';
}
function sourcesHTML(p){
  const items=[sourceLink(p.sourceUrl,'Страница программы / ПК'),sourceLink(p.scoresUrl,'Проходные баллы и приказы'),sourceLink(p.officialSite,'Сайт учебного заведения')].filter(Boolean);
  const variants=Array.isArray(p.variants)?p.variants:[];
  const datedUrl=e=>e.page&&officialHref(e.url)?officialHref(e.url).split('#')[0]+'#page='+encodeURIComponent(e.page):e.url;
  const evidence=variants.map(v=>'<div class="evidence-row"><b>'+esc([v.form,v.profile,v.base].filter(Boolean).join(' · '))+'</b><ul>'+Object.entries(v.facts||{}).filter(([k,e])=>fieldNames[k]&&e&&known(e.value)).map(([k,e])=>'<li>'+esc(fieldNames[k])+': <strong>'+esc(factText(k,e.value))+'</strong> · '+sourceLink(datedUrl(e),String(e.year)+(e.page?' · стр. '+e.page:''),'evidence-link')+(e.label?' <small>'+esc(e.label)+'</small>':'')+(e.checkedOn?' <small>(проверено '+esc(e.checkedOn)+(e.method==='previous-check'?', сохранённая проверка':'')+')</small>':'')+'</li>').join('')+'</ul></div>').join('');
  return '<section class="dr-sec sources-box"><h4>Официальные источники</h4><p>'+esc(p.sourceLabel||'Цифры уточняются')+'.</p><div class="source-actions">'+items.join('')+'</div>'+
    (p.catalogueStatus==='legacy-listing'?'<p class="evidence-note">Название сохранено из справочника. Набор по этой программе в текущей кампании не подтверждён.</p>':'')+
    (p.conflicts?.length?'<p class="evidence-note">Для части значений официальные публикации расходятся. Спорные цифры не показаны.</p>':'')+
    (evidence?'<details class="source-details"><summary>Цифры по формам и профилям · '+variants.length+'</summary>'+evidence+'</details>':'')+'</section>';
}
function cardHTML(p,ch,i){
  const fav=state.favs.includes(p.key),cmp=state.compare.includes(p.key);
  const cost=stat(p.tuitionPerYear,' ₽');
  return '<article class="card lv-'+p.level+(cmp?' cmp-on':'')+'" style="--d:'+Math.min(i,11)*0.045+'s" data-act="open" data-key="'+esc(p.key)+'" aria-label="'+esc(p.title)+'">'
  +'<div class="c-top"><span class="lvbadge">'+p.levelName+'</span>'+fundBadge(p)+'<span class="codechip">'+esc(p.code)+'</span>'
  +'<span class="c-acts"><button class="cbtn fav" data-act="fav" data-key="'+esc(p.key)+'" aria-pressed="'+fav+'" title="В избранное" aria-label="В избранное"><svg class="ic"><use href="#i-star"/></svg></button>'
  +'<button class="cbtn cmp" data-act="cmp" data-key="'+esc(p.key)+'" aria-pressed="'+cmp+'" title="В сравнение" aria-label="В сравнение"><svg class="ic"><use href="#i-cmp"/></svg></button></span></div>'
  +'<div class="c-inst">'+esc(p.shortInst)+'<span class="pin"><svg class="ic"><use href="#i-pin"/></svg>'+esc(p.city)+'</span></div>'
  +'<h3 class="c-title">'+esc(p.title)+'</h3>'
  +(p.profile?'<div class="c-profile">Профиль: '+esc(p.profile)+'</div>':'')
  +(p.titleUncertain?'<span class="uncertain"><svg class="ic" style="width:12px;height:12px"><use href="#i-alert"/></svg>название уточняется</span>':'')
  +(p.displayScope?'<div class="scope-line">'+esc(p.displayScope)+'</div>':'')
  +'<div class="c-subj">'+subjChips(p)+'</div>'
  +'<div class="c-stats">'
  +'<div class="cstat'+(p.budgetSeats===0?' zero':'')+'"><b>'+stat(p.budgetSeats)+'</b><span>бюджет</span></div>'
  +'<div class="cstat'+(p.paidSeats===0?' zero':'')+'"><b>'+stat(p.paidSeats)+'</b><span>платно</span></div>'
  +'<div class="cstat money"><b>'+cost+'</b><span>в год</span></div></div>'
  +'<div class="c-meta"><span><svg class="ic"><use href="#i-clock"/></svg>'+esc(p.duration)+'</span>'
  +'<span class="'+(p.hasDorm?'yes':'')+'"><svg class="ic"><use href="#i-home"/></svg>'+(p.hasDorm?'общежитие ✓':'без общежития')+'</span></div>'
  +chanceHTML(p,ch)
  +'<div class="c-foot"><button type="button" class="more-link" data-act="open" data-key="'+esc(p.key)+'" aria-label="Подробнее: '+esc(p.title)+'">Подробнее<svg aria-hidden="true" class="ic" style="width:15px;height:15px"><use href="#i-arrow"/></svg></button>'
  +'<span class="src'+(p.dataStatus!=='verified-fields'?' ref':'')+'" title="'+esc(p.sourceLabel)+'"><i></i>'+esc(p.sourceLabel)+'</span></div>'
  +'</article>';
}
function renderCatalog(){
  const grid=$('#grid'),n=state.filtered.length,show=state.filtered.slice(0,state.visible);
  grid.innerHTML=show.map((x,i)=>cardHTML(x.p,x.ch,i)).join('');
  $('#empty').classList.toggle('show',n===0);
  $('#moreBtn').style.display=n>state.visible?'inline-flex':'none';
  $('#meta').innerHTML='Найдено <b>'+fmt(n)+'</b> '+plural(n,['программа','программы','программ'])+(n>state.visible?' · показано '+state.visible:'');
  requestAnimationFrame(()=>requestAnimationFrame(()=>{grid.querySelectorAll('.ch-bar i').forEach(el=>{el.style.width=el.dataset.w+'%'})}));
  renderChips();
}
function renderChips(){
  const f=state.filters,chips=[];
  if(state.traj)chips.push(['traj','Траектория: '+TRAJ_LABEL[state.traj]]);
  if(f.q.trim())chips.push(['q','Поиск: «'+f.q.trim()+'»']);
  if(f.institutionType!=='all')chips.push(['institutionType',f.institutionType==='vuz'?'Вуз':'Колледж / техникум']);
  if(f.subject!=='all')chips.push(['subject','ЕГЭ: '+f.subject]);
  if(f.fund!=='all')chips.push(['fund',fundLabel(f.fund)]);
  if(f.city!=='all')chips.push(['city',f.city]);
  if(f.dorm!=='all')chips.push(['dorm',DORM_LABEL[f.dorm]]);
  if(f.level!=='all')chips.push(['level',LEVEL_LABEL[f.level]]);
  $('#chips').innerHTML=chips.map(c=>'<span class="fchip">'+esc(c[1])+'<button data-clear="'+c[0]+'" aria-label="Убрать фильтр">✕</button></span>').join('');
}
function refresh(){applyFilters();state.visible=PAGE;renderCatalog();syncControls();updateMapActive()}

/* ================= СИНХРОНИЗАЦИЯ ================= */
function syncControls(){
  $$('[data-bind]').forEach(el=>{const k=el.dataset.bind;if(el.value!==state.filters[k])el.value=state.filters[k]});
  const s=$('#search');if(document.activeElement!==s&&s.value!==state.filters.q)s.value=state.filters.q;
  $$('#fundSeg button').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.fund===state.filters.fund)));
  $$('#traj .traj').forEach(b=>{const on=b.dataset.traj===state.traj;b.classList.toggle('active',on);b.setAttribute('aria-pressed',String(on))});
  $('#s2prompt').style.display=state.traj?'none':'block';
  $('#egePanel').hidden=state.traj!=='11_vuz';
  $('#gpaPanel').hidden=!(state.traj==='9_spo'||state.traj==='11_spo');
  renderCityList();
}

/* ================= ЕГЭ / АТТЕСТАТ ================= */
function buildEge(){
  $('#egeGrid').innerHTML=SUBJECTS.map(s=>{
    const id='ege-'+SUBJECTS.indexOf(s);
    return '<div class="subj" data-subj="'+esc(s)+'"><div class="subj-top"><label for="'+id+'">'+esc(s)+'</label><span class="subj-min">из 100</span></div>'
    +'<div class="subj-ctl"><button class="stepbtn" data-step="-5" aria-label="Меньше">−</button>'
    +'<input id="'+id+'" type="number" min="0" max="100" inputmode="numeric" value="0" data-subj-input="'+esc(s)+'">'
    +'<button class="stepbtn" data-step="5" aria-label="Больше">+</button></div>'
    +'<div class="subj-bar"><i></i></div><div class="subj-note"></div></div>';
  }).join('');
}
function paintSubj(tile){
  const s=tile.dataset.subj,v=state.ege[s]||0;
  const warn=false;
  tile.classList.toggle('warn',warn);
  tile.querySelector('.subj-bar i').style.width=v+'%';
  tile.querySelector('.subj-note').textContent=v>0?'введён ✓':'';
  const inp=tile.querySelector('input');if(document.activeElement!==inp)inp.value=v;
}
function updateSum(){
  const vals=SUBJECTS.filter(s=>(state.ege[s]||0)>0).map(s=>state.ege[s]).sort((a,b)=>b-a);
  const sum=vals.slice(0,3).reduce((a,b)=>a+b,0);
  $('#sumVal').textContent=fmt(sum);
  $('#sumCnt').textContent='Введено предметов: '+vals.length+(vals.length<3?' (для суммы нужно 3)':'');
}
const refreshScores=debounce(()=>{refresh()},160);

/* ================= ИЗБРАННОЕ ================= */
function setFav(key,on){
  if(!state.byKey.has(key))return;
  const ix=state.favs.indexOf(key);
  if(on&&ix<0)state.favs.push(key);
  if(!on&&ix>=0)state.favs.splice(ix,1);
  store.set('pt_favs_v1',state.favs);
  $$('#grid [data-act="fav"][data-key="'+CSS.escape(key)+'"]').forEach(b=>{b.setAttribute('aria-pressed',String(on));b.classList.remove('pop');void b.offsetWidth;b.classList.add('pop')});
  renderFavorites();updateFavCount();syncDrawerFoot();
}
function updateFavCount(){$('#navFavCount').textContent=state.favs.length;$('#favCount').textContent=state.favs.length}
function renderFavorites(){
  const list=$('#favList'),items=state.favs.map(k=>state.byKey.get(k)).filter(Boolean);
  $('#favEmpty').style.display=items.length?'none':'block';
  list.innerHTML=items.map((p,i)=>'<div class="favitem" draggable="true" data-key="'+esc(p.key)+'">'
    +'<svg class="ic fav-grip"><use href="#i-grip"/></svg><span class="fav-rank">'+(i+1)+'</span>'
    +'<button class="fav-info" data-act="fav-open" data-key="'+esc(p.key)+'" type="button"><b>'+esc(p.title)+'</b><span>'+esc(p.shortInst)+' · '+esc(p.city)+' · '+esc(p.code)+' · '+esc(p.fundName)+'</span></button>'
    +'<span class="lvbadge fav-lv" style="background:'+(p.level==='bak'?'var(--info-bg)':p.level==='spec'?'#F1E8FD':'var(--honey)')+';color:'+(p.level==='bak'?'var(--blue)':p.level==='spec'?'var(--violet)':'var(--amberD)')+'">'+p.levelName+'</span>'
    +'<span class="fav-ctl"><button type="button" class="iconbtn sel-cmp" title="В сравнение" aria-label="В сравнение" data-act="fav-cmp" data-key="'+esc(p.key)+'" aria-pressed="'+state.compare.includes(p.key)+'"><svg aria-hidden="true" class="ic" style="width:16px;height:16px"><use href="#i-cmp"/></svg></button><button class="iconbtn" data-act="fav-up" data-key="'+esc(p.key)+'" title="Выше" '+(i===0?'disabled':'')+'><svg class="ic" style="width:14px;height:14px"><use href="#i-up"/></svg></button>'
    +'<button class="iconbtn" data-act="fav-down" data-key="'+esc(p.key)+'" title="Ниже" '+(i===items.length-1?'disabled':'')+'><svg class="ic" style="width:14px;height:14px"><use href="#i-chev-d"/></svg></button>'
    +'<button class="iconbtn del" data-act="fav-del" data-key="'+esc(p.key)+'" title="Убрать"><svg class="ic" style="width:14px;height:14px"><use href="#i-x"/></svg></button></span></div>').join('');
}
function moveFav(key,dir){
  const i=state.favs.indexOf(key),j=i+dir;
  if(i<0||j<0||j>=state.favs.length)return;
  [state.favs[i],state.favs[j]]=[state.favs[j],state.favs[i]];
  store.set('pt_favs_v1',state.favs);renderFavorites();
}

/* ================= СРАВНЕНИЕ ================= */
function setCmp(key,on){
  if(!state.byKey.has(key))return;
  const ix=state.compare.indexOf(key);
  if(on){if(ix>=0)return;if(state.compare.length>=3){toast('Можно сравнить до 3 программ одновременно','bad');return}state.compare.push(key)}
  else if(ix>=0)state.compare.splice(ix,1);
  $$('#grid [data-act="cmp"][data-key="'+CSS.escape(key)+'"]').forEach(b=>b.setAttribute('aria-pressed',String(on)));
  $$('#grid .card[data-key="'+CSS.escape(key)+'"]').forEach(c=>c.classList.toggle('cmp-on',on));
  store.set('pt_compare_v1',state.compare);
  $$('#favList [data-act="fav-cmp"]').filter(b=>b.dataset.key===key).forEach(b=>b.setAttribute('aria-pressed',String(on)));
  renderTray();syncDrawerFoot();
}
function renderTray(){
  const tray=$('#tray');
  tray.classList.toggle('show',state.compare.length>0);
  document.body.classList.toggle('has-tray',state.compare.length>0);
  $('#trayChips').innerHTML=state.compare.map(k=>{const p=state.byKey.get(k);if(!p)return '';
    return '<span class="tchip"><span>'+esc(p.title)+'</span><button data-tray-x="'+esc(k)+'" aria-label="Убрать">✕</button></span>'}).join('');
  const go=$('#trayGo');go.disabled=state.compare.length<2;go.textContent='Сравнить ('+state.compare.length+')';
  go.title=state.compare.length<2?'Добавьте минимум 2 программы':'';
}
let compareTrigger=null;
function openCompare(){
  const ps=state.compare.map(k=>state.byKey.get(k)).filter(Boolean);
  if(ps.length<2)return;
  if(!$('#cmpModal').classList.contains('open'))compareTrigger=document.activeElement;
  $('#cmpModal').inert=false;setModalBackground(true);
  $('#cmpCount').textContent='('+ps.length+')';
  const chs=ps.map(p=>computeChance(p));
  const rows=[
    ['Город',p=>esc(p.city)],['Заведение',p=>esc(p.shortInst)],['Уровень',p=>p.levelName],
    ['Финансирование',p=>esc(p.fundName)],
    ['Срок',p=>esc(p.duration)],['Форма (по источнику)',p=>esc(p.form)],
    ['Бюджетные места',p=>stat(p.budgetSeats),'max',p=>p.budgetSeats],
    ['Платные места',p=>stat(p.paidSeats)],
    ['Стоимость, ₽/год',p=>stat(p.tuitionPerYear),'minPos',p=>p.tuitionPerYear],
    ['Общежитие',p=>p.hasDorm?'Есть ✓':'Нет'],
    ['Условия приёма',p=>p.isVuz?p.requiredSubjects.map(g=>g.map(s=>SHORT[s]||s).join(' или ')).join(' · '):'Средний балл аттестата'],
    ['Порог бюджета',p=>p.thrBudget!=null?(p.isVuz?fmt(p.thrBudget)+' ЕГЭ':gpaStr(p.thrBudget)):UNKNOWN],
    ['Порог платного',p=>p.thrPaid!=null?(p.isVuz?fmt(p.thrPaid)+' ЕГЭ':gpaStr(p.thrPaid)):UNKNOWN],
    ['Сравнение с прошлым набором',(_p,i)=>chs[i]?esc(chs[i].label):'Введите баллы в подборе'],
    ['Форма / профиль показателей',p=>esc(p.displayScope||'Откройте карточку')],
    ['Источники',p=>sourceLink(p.sourceUrl,'Проверить на сайте ПК')]

  ];
  let html='<table class="cmptable"><thead><tr><th></th>'+ps.map(p=>'<th><span class="ct">'+esc(p.title)+'</span><span class="ci">'+esc(p.code)+' · '+esc(p.city)+'</span><button class="cmp-x" data-cmp-x="'+esc(p.key)+'">✕ убрать</button></th>').join('')+'</tr></thead><tbody>';
  rows.forEach(r=>{
    const [label,get,mode,val]=r;
    let bestIx=-1;
    if(mode&&val){const vals=ps.map((p,i)=>val(p,i));
      if(mode==='max'){const ns=vals.filter(known);if(ns.length>1){const mx=Math.max(...ns);if(ns.filter(x=>x===mx).length===1)bestIx=vals.indexOf(mx)}}
      if(mode==='minPos'){const ns=vals.filter(known);if(ns.length>1){const mn=Math.min(...ns);if(ns.filter(x=>x===mn).length===1)bestIx=vals.indexOf(mn)}}}
    html+='<tr><th>'+label+'</th>'+ps.map((p,i)=>'<td'+(i===bestIx?' class="best"':'')+'>'+get(p,i)+'</td>').join('')+'</tr>';
  });
  html+='</tbody></table>';
  $('#cmpBody').innerHTML=html;
  $('#cmpModal').classList.add('open');$('#scrim').classList.add('show');document.body.classList.add('lock');
  $('#cmpClose').focus();
}
function closeCompare(){
  $('#cmpModal').classList.remove('open');$('#cmpModal').inert=true;
  if(!$('#drawer').classList.contains('open')){$('#scrim').classList.remove('show');document.body.classList.remove('lock');setModalBackground(false)}
  focusBack(compareTrigger,$('#trayGo').disabled?$('#catalog-inst'):$('#trayGo'));compareTrigger=null;
}

/* ================= DRAWER ================= */
let drawerKey=null,lastFocus=null;
function openDrawer(key){
  const p=state.byKey.get(key);if(!p)return;
  drawerKey=key;lastFocus=document.activeElement;
  $('#drawer').inert=false;setModalBackground(true);
  const ch=computeChance(p);
  $('#drHead').className='dr-head lv-'+p.level;
  $('#drKicker').innerHTML='<span class="lvbadge">'+p.levelName+'</span>'+fundBadge(p)+'<span class="codechip">'+esc(p.code)+'</span><span class="codechip">'+esc(p.groupName)+'</span>';
  $('#drawerTitle').textContent=p.title;
  const prof=$('#drProfile');prof.hidden=!p.profile;prof.textContent=p.profile?'Профиль: '+p.profile:'';
  $('#drInst').textContent=p.institution+' · '+p.city;
  let html=sourcesHTML(p);
  if(p.onlyPaid)html+='<div class="dr-note warn"><svg class="ic"><use href="#i-alert"/></svg>Бюджетных мест в показанном варианте нет — приём только на платной основе. Бюджетные пороги не применяются; сверяйте проходной балл платного набора отдельно.</div>';
  if(p.onlyBudget)html+='<div class="dr-note ok"><svg class="ic"><use href="#i-check"/></svg>Платных мест в показанном варианте нет — обучение только на бюджетной основе.</div>';
  if(ch){
    html+='<div class="dr-sec"><h4><svg class="ic"><use href="#i-chart"/></svg>Сравнение с прошлым набором</h4>'+chanceHTML(p,ch);
    if(ch.mode==='ege'){html+='<div style="margin-top:12px">'+ch.bd.map(b=>'<div class="subjrow"><span>'+b.group.map(s=>esc(s)).join(' <span class="alts">или</span> ')+'</span><span class="sc '+(b.score>0?'ok':'miss')+'">'+(b.score>0?b.score+' · '+esc(SHORT[b.chosen]||''):'не сдан')+'</span></div>').join('')+'</div>'}
    html+='</div>';
  }
  const facts=[
    ['бюджетных мест',stat(p.budgetSeats)],
    ['платных мест',stat(p.paidSeats)],
    ['стоимость / год',stat(p.tuitionPerYear,' ₽')],
    ['срок обучения',esc(p.duration)],
    ['форма · по источнику',esc(p.form)],
    ['общежитие',esc(p.dormitory)]];
  facts.push(['проходной на бюджет · '+((p.campaignYear||0)-1),thrStr(p,p.thrBudget)]);
  facts.push(['проходной на платное · '+((p.campaignYear||0)-1),thrStr(p,p.thrPaid)]);
  if(p.displayScope)facts.unshift(['показатели для варианта',esc(p.displayScope)]);
  html+='<div class="dr-sec"><h4><svg class="ic"><use href="#i-doc"/></svg>Ключевые факты</h4><div class="facts">'
    +facts.map(f=>'<div class="fact"><b>'+f[1]+'</b><span>'+f[0]+'</span></div>').join('')+'</div></div>';
  html+='<div class="dr-sec"><h4><svg class="ic"><use href="#i-cap"/></svg>'+(p.isVuz?'Предметы ЕГЭ':'Условия приёма')+'</h4>'
    +(p.isVuz?p.requiredSubjects.map(g=>'<div class="subjrow"><span>'+g.map(s=>esc(s)).join(' <span class="alts">или</span> ')+'</span><span class="sc">справочно</span></div>').join('')
    :'<div class="subjrow"><span>Средний балл аттестата'+(p.onlyPaid?' (платно)':'')+'</span><span class="sc ok">'+(known(p.thrBudget??p.thrPaid)?gpaStr(p.thrBudget??p.thrPaid):UNKNOWN)+'</span></div><p style="font-size:12.5px;color:var(--mut);font-weight:600;margin-top:8px">Приём без ЕГЭ. Режимы: '+p.modes.map(m=>m==='9_spo'?'после 9 класса':m==='11_spo'?'после 11 класса':'вуз').join(', ')+'.</p>')
    +'</div>';
  html+='<div class="dr-sec"><h4><svg class="ic"><use href="#i-check"/></svg>Документы для подачи</h4><ul class="doclist">'+p.docs.map(d=>'<li><svg class="ic"><use href="#i-check"/></svg>'+esc(d)+'</li>').join('')+'</ul></div>';
  html+='<div class="dr-sec"><h4><svg class="ic"><use href="#i-phone"/></svg>Приёмная комиссия</h4>'
    +'<div class="dr-contact"><svg class="ic"><use href="#i-pin"/></svg>'+esc(p.address||'—')+'</div>'
    +'<div class="dr-contact"><svg class="ic"><use href="#i-phone"/></svg>'+esc(p.contacts||'—')+'</div>'
    +'<div class="contact-tools">'+[['address','Скопировать адрес'],['contacts','Скопировать контакты']].filter(([k])=>hasContactText(p[k])).map(([k,label])=>'<button type="button" class="btn btn-ghost btn-sm" data-copy-kind="'+k+'"><svg aria-hidden="true" class="ic"><use href="#i-copy"/></svg>'+label+'</button>').join('')+'</div></div>';
  html+='<div class="dr-sec"><h4><svg class="ic"><use href="#i-book"/></svg>О программе</h4><p class="dr-desc">'+esc(p.description||'')+'</p>'
    +(p.titleUncertain?'<p class="uncertain" style="margin-top:10px"><svg class="ic" style="width:12px;height:12px"><use href="#i-alert"/></svg>Название требует уточнения</p>':'')
    +(p.dupNote?'<p style="font-size:12px;color:var(--warn);font-weight:700;margin-top:8px">'+esc(p.dupNote)+'</p>':'')
    +'<p style="font-size:11.5px;color:var(--mut);font-weight:700;margin-top:12px">Источник: '+esc(p.sourceLabel)+' · условия текущего конкурса сверяйте в приёмной комиссии</p></div>';
  $('#drawerBody').innerHTML=html;
  $('#drawerBody').scrollTop=0;
  syncDrawerFoot();
  $('#drawer').classList.add('open');$('#scrim').classList.add('show');document.body.classList.add('lock');
  $('#drawerClose').focus();
  requestAnimationFrame(()=>requestAnimationFrame(()=>{$('#drawerBody').querySelectorAll('.ch-bar i').forEach(el=>{el.style.width=el.dataset.w+'%'})}));
}
function syncDrawerFoot(){
  if(!drawerKey)return;
  const fav=state.favs.includes(drawerKey),cmp=state.compare.includes(drawerKey);
  $('#drFoot').innerHTML='<button class="btn '+(fav?'btn-amber':'btn-ghost')+'" data-dr-fav="'+esc(drawerKey)+'"><svg class="ic'+(fav?' fill':'')+'"><use href="#i-star"/></svg>'+(fav?'В избранном ✓':'В избранное')+'</button>'
    +'<button class="btn '+(cmp?'btn-navy':'btn-ghost')+'" data-dr-cmp="'+esc(drawerKey)+'"><svg class="ic"><use href="#i-cmp"/></svg>'+(cmp?'В сравнении ✓':'Сравнить')+'</button>';
}
function closeDrawer(){
  $('#drawer').classList.remove('open');drawerKey=null;
  if(!$('#cmpModal').classList.contains('open')){$('#scrim').classList.remove('show');document.body.classList.remove('lock')}
  $('#drawer').inert=true;if(!$('#cmpModal').classList.contains('open'))setModalBackground(false);
  focusBack(lastFocus,$('#search'));lastFocus=null;
}

/* ================= КАРТА ================= */
const MAP_CITIES=[
['Тула',467,206,-14,-16,'end'],['Алексин',318,101,0,-18,'middle'],['Ясногорск',489,108,13,-10,'start'],
['Чернь',274,455,-13,4,'end'],['Крапивна (Щёкинский р-н)',339,296,-13,4,'end','Крапивна'],
['Щёкино',440,270,-15,16,'end'],['Болохово',530,215,11,-9,'start'],['Узловая',575,290,-11,20,'end'],
['Новомосковск',640,240,15,-6,'start'],['Донской',665,292,15,12,'start'],['Богородицк',603,347,15,6,'start'],['Ефремов',597,556,15,6,'start']];
const MAP_BRANCH=[['Белёв',62,334,10,-12,'start','ТКПТС'],['Суворов',163,229,0,-15,'middle','ТТЭК им. А. Г. Рогова'],['Липки',520,320,13,13,'start','БМТ']];
function buildMap(){
  const counts=state.cityCounts;
  let nodes='';
  MAP_CITIES.forEach(c=>{
    const [city,x,y,dx,dy,anchor,short]=c,n=counts[city]||0;if(!n)return;
    const r=7+Math.min(9,Math.sqrt(n)*0.95);
    nodes+='<g class="citynode" data-city="'+esc(city)+'" transform="translate('+x+','+y+')" tabindex="0" role="button" aria-label="'+esc(city)+': '+n+' программ">'
      +'<circle class="halo" r="'+(r+8)+'"/><circle class="core" r="'+r+'"/><circle class="inner" r="'+(r*0.42)+'"/>'
      +'<text x="'+dx+'" y="'+dy+'" text-anchor="'+anchor+'">'+esc(short||city)+'</text>'
      +'<text class="cnt" x="'+dx+'" y="'+(dy+14)+'" text-anchor="'+anchor+'">'+n+' прогр.</text></g>';
  });
  MAP_BRANCH.forEach(c=>{
    const [name,x,y,dx,dy,anchor,inst]=c;
    nodes+='<g class="citynode branch" data-branch="'+esc(name)+'" data-inst="'+esc(inst)+'" transform="translate('+x+','+y+')" tabindex="0" role="button" aria-label="Отделение в '+esc(name)+'">'
      +'<circle class="halo" r="13"/><circle class="core" r="6.5"/><circle class="inner" r="2.6"/>'
      +'<text x="'+dx+'" y="'+dy+'" text-anchor="'+anchor+'">'+esc(name)+'</text>'
      +'<text class="cnt" x="'+dx+'" y="'+(dy+13)+'" text-anchor="'+anchor+'">отделение</text></g>';
  });
  $('#mapWrap').innerHTML='<svg id="mapSvg" viewBox="0 0 760 640" xmlns="http://www.w3.org/2000/svg">'
  +'<defs><linearGradient id="mg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#FDFBF5"/><stop offset=".55" stop-color="#F3F1E9"/><stop offset="1" stop-color="#E9F0FC"/></linearGradient>'
  +'<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.1" fill="#D8D2C0"/></pattern>'
  +'<clipPath id="clip"><path d="M210 60 C300 30 430 38 520 66 C610 92 690 150 706 232 C720 300 700 360 668 420 C640 472 640 540 596 584 C552 626 470 636 400 616 C330 596 300 560 250 520 C200 480 120 470 76 420 C32 370 30 300 60 240 C90 180 140 150 160 110 C175 82 180 70 210 60 Z"/></clipPath></defs>'
  +'<path d="M210 60 C300 30 430 38 520 66 C610 92 690 150 706 232 C720 300 700 360 668 420 C640 472 640 540 596 584 C552 626 470 636 400 616 C330 596 300 560 250 520 C200 480 120 470 76 420 C32 370 30 300 60 240 C90 180 140 150 160 110 C175 82 180 70 210 60 Z" fill="url(#mg)" stroke="#C9C0A8" stroke-width="2"/>'
  +'<rect x="0" y="0" width="760" height="640" fill="url(#dots)" clip-path="url(#clip)" opacity=".7"/>'
  +'<path d="M300 130 C360 180 430 200 467 236 C505 275 520 330 560 370" fill="none" stroke="#2E6BFF" stroke-width="2.5" opacity=".14" clip-path="url(#clip)"/>'
  +'<path d="M648 235 C630 320 618 430 597 556" fill="none" stroke="#0FB5CE" stroke-width="2.5" opacity=".16" clip-path="url(#clip)"/>'
  +'<g opacity=".55"><circle cx="72" cy="86" r="20" fill="none" stroke="#B9AE8F" stroke-width="1.5"/><path d="M72 72l5 14-5-3-5 3z" fill="#B96E00"/><text x="72" y="122" text-anchor="middle" font-size="10" font-weight="700" fill="#8A8168" font-family="Manrope">С</text></g>'
  +'<g opacity=".6"><rect x="42" y="596" width="80" height="4" rx="2" fill="#B9AE8F"/><text x="42" y="590" font-size="10" font-weight="700" fill="#8A8168" font-family="Manrope">≈ 50 км</text></g>'
  +'<text x="716" y="46" text-anchor="end" font-size="11" font-weight="800" fill="#8A8168" font-family="JetBrains Mono" letter-spacing="1">ТУЛЬСКАЯ ОБЛАСТЬ · СХЕМА</text>'
  +nodes+'</svg>';
  const wrap=$('#mapWrap'),tip=$('#mapTip');
  wrap.addEventListener('click',e=>{
    const g=e.target.closest('.citynode');if(!g)return;
    if(g.dataset.city){state.filters.city=g.dataset.city;refresh();toast('Каталог отфильтрован: '+g.dataset.city,'ok');document.getElementById('catalog').scrollIntoView({behavior:reduced?'auto':'smooth'})}
    else if(g.dataset.branch){state.filters.city='all';state.filters.q=g.dataset.inst;refresh();toast('Программы организации: '+g.dataset.inst+'. Место обучения уточняйте у комиссии.','info');document.getElementById('catalog').scrollIntoView({behavior:reduced?'auto':'smooth'})}
  });
  wrap.addEventListener('keydown',e=>{if((e.key==='Enter'||e.key===' ')&&e.target.classList.contains('citynode')){e.preventDefault();e.target.dispatchEvent(new MouseEvent('click',{bubbles:true}))}});
  const showTip=g=>{
    const r=g.getBoundingClientRect(),w=$('#mapWrap').parentElement.getBoundingClientRect();
    const name=g.dataset.city||('г. '+g.dataset.branch);
    const sub=g.dataset.city?((state.cityCounts[g.dataset.city]||0)+' '+plural(state.cityCounts[g.dataset.city]||0,['программа','программы','программ'])+' · нажмите, чтобы фильтровать'):('отделение '+g.dataset.inst+' · нажмите для поиска');
    tip.innerHTML=esc(name)+'<small>'+esc(sub)+'</small>';
    tip.style.left=clamp(r.left-w.left+r.width/2-60,8,w.width-240)+'px';
    tip.style.top=(r.top-w.top-58)+'px';tip.classList.add('show');
  };
  wrap.addEventListener('mouseover',e=>{const g=e.target.closest('.citynode');if(g)showTip(g)});
  wrap.addEventListener('mouseout',e=>{if(e.target.closest('.citynode'))tip.classList.remove('show')});
  wrap.addEventListener('focusin',e=>{const g=e.target.closest('.citynode');if(g)showTip(g)});
  wrap.addEventListener('focusout',()=>tip.classList.remove('show'));
}
function updateMapActive(){$$('#mapSvg .citynode[data-city]').forEach(g=>g.classList.toggle('active',g.dataset.city===state.filters.city))}
function renderCityList(){
  const counts=state.cityCounts,max=Math.max(...Object.values(counts),1);
  $('#cityTotal').textContent=state.cities.length+' '+plural(state.cities.length,['город','города','городов']);
  $('#cityList').innerHTML=state.cities.map(c=>'<button class="cityrow'+(state.filters.city===c?' active':'')+'" data-city="'+esc(c)+'"><span class="cn">'+esc(c)+'</span><span class="bar"><i style="width:'+Math.round(counts[c]/max*100)+'%"></i></span><span class="cc">'+counts[c]+'</span></button>').join('');
}

/* ================= СТАТИСТИКА ================= */
function buildCharts(){
  const ps=state.programs;
  const paidList=ps.filter(p=>p.tuitionPerYear>0);
  const avg=paidList.length?Math.round(paidList.reduce((a,p)=>a+p.tuitionPerYear,0)/paidList.length/100)*100:0;
  $('#kpiAvg').textContent=paidList.length?fmt(avg)+' ₽':'нет данных';
  const seats=ps.map(p=>p.budgetSeats).filter(known);$('#kpiSeats').textContent=seats.length?fmt(seats.reduce((a,n)=>a+n,0)):'нет данных';
  $('#statsCoverage').textContent='В основном варианте карточки: бюджетные места подтверждены у '+seats.length+' из '+ps.length+' программ, годовая цена у '+paidList.length+'. Неизвестные значения исключены; это не итоги всего региона.';
  $('#kpiDorm').textContent=fmt(ps.filter(p=>p.hasDorm).length);
  const cMax=Math.max(...Object.values(state.cityCounts));
  $('#chartCities .bars').innerHTML=state.cities.map((c,i)=>'<div class="brow"><span class="bl">'+esc(c)+'</span><span class="bar"><i style="--w:'+Math.round(state.cityCounts[c]/cMax*100)+'%;--c:'+HUES[i%8]+';--d:'+(i*0.05)+'s"></i></span><span class="bv">'+state.cityCounts[c]+'</span></div>').join('');
  const groups={};ps.forEach(p=>{groups[p.groupName]=(groups[p.groupName]||0)+1});
  const top=Object.entries(groups).sort((a,b)=>b[1]-a[1]).slice(0,8),gMax=top[0]?top[0][1]:1;
  $('#chartGroups .bars').innerHTML=top.map((g,i)=>'<div class="brow"><span class="bl" title="'+esc(g[0])+'">'+esc(g[0])+'</span><span class="bar"><i style="--w:'+Math.round(g[1]/gMax*100)+'%;--c:'+HUES[(i+3)%8]+';--d:'+(i*0.05)+'s"></i></span><span class="bv">'+g[1]+'</span></div>').join('');
  const buckets=[[0,60,'до 60'],[60,80,'60–80'],[80,100,'80–100'],[100,120,'100–120'],[120,150,'120–150'],[150,1e9,'150+']];
  const bc=buckets.map(b=>paidList.filter(p=>p.tuitionPerYear>=b[0]*1000&&p.tuitionPerYear<b[1]*1000).length);
  const bMax=Math.max(...bc,1);
  $('#chartCost .hist').innerHTML=buckets.map((b,i)=>'<div class="hcol"><span class="hv">'+bc[i]+'</span><span class="hb" style="--h:'+Math.max(4,Math.round(bc[i]/bMax*100))+'%;--c:'+HUES[i%8]+';--d:'+(i*0.07)+'s"></span><span class="hl">'+b[2]+'</span></div>').join('');
  const lv={bak:0,spec:0,spo:0};ps.forEach(p=>lv[p.level]++);
  const total=ps.length||1,C=2*Math.PI*54;let off=0;
  const segs=[['bak','Бакалавриат','#2E6BFF'],['spec','Специалитет','#7A4FE0'],['spo','СПО','#F6A21E']];
  $('#donutSvg').innerHTML='<circle cx="70" cy="70" r="54" stroke="#EFEAE0" stroke-width="26"/>'
    +segs.map(s=>{const frac=lv[s[0]]/total,el='<circle cx="70" cy="70" r="54" stroke="'+s[2]+'" stroke-dasharray="'+(frac*C)+' '+C+'" stroke-dashoffset="'+(-off)+'" transform="rotate(-90 70 70)"/>';off+=frac*C;return el}).join('')
    +'<text x="70" y="66" text-anchor="middle" font-family="Unbounded" font-weight="700" font-size="22" fill="#151D33">'+total+'</text><text x="70" y="86" text-anchor="middle" font-family="Manrope" font-weight="700" font-size="10" fill="#6B7288">ПРОГРАММ</text>';
  $('#donutLegend').innerHTML=segs.map(s=>'<span><i style="background:'+s[2]+'"></i>'+s[1]+'<b>'+lv[s[0]]+'</b> · '+Math.round(lv[s[0]]/total*100)+'%</span>').join('');
}
function countUp(el,target){
  if(reduced){el.textContent=fmt(target);return}
  const t0=performance.now(),dur=1100;
  const tick=t=>{const k=clamp((t-t0)/dur,0,1),e=1-Math.pow(1-k,3);el.textContent=fmt(Math.round(target*e));if(k<1)requestAnimationFrame(tick)};
  requestAnimationFrame(tick);
}
function buildHero(){
  const ps=state.programs;
  const cities=state.cities.length,inst=new Set(ps.map(p=>p.shortInst)).size;
  const paid=ps.filter(p=>p.tuitionPerYear>0);
  const avg=paid.length?Math.round(paid.reduce((a,p)=>a+p.tuitionPerYear,0)/paid.length/100)*100:0;
  countUp($('#stProg'),ps.length);countUp($('#stInst'),inst);countUp($('#stCity'),cities);if(paid.length)countUp($('#stPrice'),avg);else $('#stPrice').textContent='—';
  const picks=['ТулГУ|09.03.04','ТОМК|34.02.01','НИ РХТУ|18.03.01'].map(k=>state.byKey.get(k)).filter(Boolean);
  const cls=['w1','w2','w3'],depth=[14,22,9];
  $('#heroVisual').innerHTML=picks.map((p,i)=>'<div class="hcw '+cls[i]+'" data-depth="'+depth[i]+'"><button class="hero-card lv-'+p.level+'" data-hero-key="'+esc(p.key)+'">'
    +'<div class="hc-top"><span class="lvbadge" style="background:'+(p.level==='bak'?'var(--info-bg)':p.level==='spec'?'#F1E8FD':'var(--honey)')+';color:'+(p.level==='bak'?'var(--blue)':p.level==='spec'?'var(--violet)':'var(--amberD)')+'">'+p.levelName+'</span>'+fundBadge(p)+'<span class="codechip">'+esc(p.code)+'</span></div>'
    +'<div class="hc-inst">'+esc(p.shortInst)+' · '+esc(p.city)+'</div><div class="hc-title">'+esc(p.title)+'</div>'
    +'<div class="hc-meta"><span class="hc-chip hot">'+(known(p.thrBudget??p.thrPaid)?'проходной: '+thrStr(p,p.thrBudget??p.thrPaid):'балл уточняется')+'</span><span class="hc-chip">'+(known(p.budgetSeats)?p.budgetSeats+' бюдж. мест':'места уточняются')+'</span><span class="hc-chip">'+(known(p.tuitionPerYear)?fmt(p.tuitionPerYear)+' ₽/год':'цена уточняется')+'</span></div>'
    +'</button></div>').join('')+'<span class="hero-note">Живые карточки из базы — нажмите, чтобы открыть</span>';
  if(!reduced&&matchMedia('(pointer:fine)').matches){
    const hero=$('.hero');
    hero.addEventListener('mousemove',e=>{
      const r=hero.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;
      $$('.hcw').forEach(w=>{const d=+w.dataset.depth;w.style.transform='translate3d('+(x*d)+'px,'+(y*d)+'px,0)'});
    });
    hero.addEventListener('mouseleave',()=>$$('.hcw').forEach(w=>w.style.transform=''));
  }
}

/* ================= CSV ================= */
function exportCSV(rows,name){
  const head=['Код','Программа','Заведение','Город','Уровень','Финансирование','Срок','Бюджетных мест','Платных мест','Стоимость ₽/год','Общежитие','Проходной бюджет','Проходной платно','Сравнение с прошлым набором','Форма / профиль','Год плана','Год баллов','Источник','Баллы и приказы','Официальный сайт','Статус'];
  const quote=value=>'"'+String(value??'').replace(/"/g,'""')+'"';
  const lines=[head.map(quote).join(';')];
  rows.forEach(x=>{const p=x.p||x,ch=x.ch!==undefined?x.ch:computeChance(p);
    lines.push([p.code,p.title,p.institution,p.city,p.levelName,p.fundName,p.duration,p.budgetSeats,p.paidSeats,p.tuitionPerYear,p.hasDorm?'Есть':'Нет',
      p.thrBudget!=null?(p.isVuz?p.thrBudget:gpaStr(p.thrBudget)):'',
      p.thrPaid!=null?(p.isVuz?p.thrPaid:gpaStr(p.thrPaid)):'',
      ch?.label??'',p.displayScope||'',p.campaignYear,p.campaignYear-1,p.sourceUrl||'',p.scoresUrl||'',p.officialSite||'',p.sourceLabel].map(quote).join(';'));});
  const blob=new Blob(['\uFEFF'+lines.join('\r\n')],{type:'text/csv;charset=utf-8'});
  const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),2000);
  toast('CSV выгружен: '+rows.length+' '+plural(rows.length,['строка','строки','строк']),'ok');
}

/* ================= ОБНОВЛЕНИЕ БАЗЫ ================= */
const upd={server:false,token:null,base:'',running:false,es:null,timer:null,pct:0,target:92,tick:null,finishTimer:null,finishing:false,gotProgress:false,poll:null,lastServerStageAt:0};
const UPD_STAGES={
  prep:'Подготовка к обновлению…',
  collect:'Сбор актуальных данных…',
  save:'Проверка и сохранение каталога…',
  done:'База данных успешно обновлена'
};
const UPD_AUTO_MAX=92,UPD_TICK_MS=500,UPD_STAGE_LOCK_MS=2200;
function updClamp(v){return Math.max(0,Math.min(100,Number(v)||0))}
function updRender(){
  const pct=Math.round(updClamp(upd.pct));
  const fill=$('#updFill'),bar=$('#updBar');
  if(fill)fill.style.width=pct+'%';
  if(bar)bar.setAttribute('aria-valuenow',String(pct));
  const label=$('#updPercent');if(label)label.textContent=pct+'%';
}
function updStopAnim(){if(upd.tick){clearInterval(upd.tick);upd.tick=null}}
function updStopFinish(){if(upd.finishTimer){clearInterval(upd.finishTimer);upd.finishTimer=null}upd.finishing=false}
function updStopPolling(){if(upd.poll){clearInterval(upd.poll);upd.poll=null}}
function updStartAnim(){
  if(upd.tick)return;
  upd.tick=setInterval(()=>{
    if(!upd.running||upd.finishing){updStopAnim();return}
    // Плавный фоновый рост 5% → 92% с замедлением у конца, даже если сервер молчит.
    if(upd.pct<UPD_AUTO_MAX){
      const diff=UPD_AUTO_MAX-upd.pct;
      upd.pct=Math.min(UPD_AUTO_MAX,upd.pct+Math.max(0.12,diff*0.03));
      updRender();
    }
    // Нейтральные этапы меняются по прогрессу, пока сервер не присылает свой этап.
    if(Date.now()-upd.lastServerStageAt>UPD_STAGE_LOCK_MS){
      const auto=upd.pct<35?UPD_STAGES.prep:upd.pct<78?UPD_STAGES.collect:UPD_STAGES.save;
      const el=$('#updStage');
      if(el&&el.textContent!==auto)el.textContent=auto;
    }
  },UPD_TICK_MS);
}
function updAdvanceTo(pct){
  if(upd.finishing)return;
  const p=Math.min(UPD_AUTO_MAX,updClamp(pct));
  if(p>upd.pct){
    upd.pct=Math.min(p,upd.pct+(p-upd.pct)*0.55);
    updRender();
  }
}
function updSetProgress(pct,immediate){
  const p=updClamp(pct);
  if(immediate){updStopAnim();updStopFinish();upd.pct=p;updRender()}
  else updAdvanceTo(p);
}
function updSetStage(text){const el=$('#updStage');if(el)el.textContent=text}
function updResetProgress(){
  updStopAnim();updStopFinish();upd.pct=0;upd.target=UPD_AUTO_MAX;upd.gotProgress=false;upd.lastServerStageAt=0;updRender();
}
function updStageFor(text){
  const t=String(text||'').toLowerCase();
  if(/подготов|запуск/.test(t))return UPD_STAGES.prep;
  if(/сбор|опрос/.test(t))return UPD_STAGES.collect;
  if(/провер|очист|сохран|синхрон/.test(t))return UPD_STAGES.save;
  if(/успеш|готов/.test(t))return UPD_STAGES.done;
  return 'Обновление базы данных…';
}
async function probeServer(){
  if(!IS_LOCAL)return null;
  const tries=upd.capable&&['http:','https:'].includes(location.protocol)?['']:[];
  for(const base of tries){
    try{
      const c=new AbortController();const t=setTimeout(()=>c.abort(),1600);
      const r=await fetch(base+'/api/state',{signal:c.signal,cache:'no-store'});clearTimeout(t);
      if(!r.ok)continue;
      const s=await r.json();
      if(s&&typeof s.count==='number'){upd.server=true;upd.token=s.token||null;upd.base=base;return s}
    }catch(e){}
  }
  upd.server=false;upd.token=null;upd.base='';return null;
}
function updRun(on){
  upd.running=on;
  const b=$('#updBtn');b.classList.toggle('run',on);b.disabled=on;
  const m=$('#updBtnM');m.classList.toggle('run',on);m.disabled=on;
  $('#updCancel').disabled=!on;
  $('#updPanel').classList.toggle('run',on);
  if(on)$('#updPanel').classList.remove('ok','bad');
  if(!on){updStopAnim();updStopPolling();updStopFinish()}
}
function setReloadLabel(txt){$('#updReload').innerHTML='<svg class="ic" style="width:14px;height:14px"><use href="#i-reset"/></svg>'+esc(txt)}
function showOffline(){
  const p=$('#updPanel');p.classList.add('open');p.classList.remove('run','ok','bad');
  $('#updStatus').textContent='локальный каталог';
  updResetProgress();updSetStage('Локальный каталог');
  $('#updNote').innerHTML='Для обновления с официальных сайтов запустите локальный сервер: откройте терминал в папке сайта, выполните <code>python serve.py</code> и перейдите на <code>http://127.0.0.1:8000</code>.';
  $('#updCopy').hidden=false;$('#updOpen').hidden=false;$('#updRetry').hidden=true;
  $('#updHint').textContent='';
  setReloadLabel('Перечитать каталог');
}
function updHandleMessage(m){
  if(!m||typeof m!=='object')return;
  const type=String(m.type||'').toLowerCase();
  const state=String(m.state||m.status||'').toLowerCase();
  if(type==='log'||(m.line!==undefined&&!state))return;
  const progress=typeof m.progress==='number'?m.progress
    :typeof m.percent==='number'?m.percent
    :typeof m.pct==='number'?m.pct:null;
  const terminal=type==='done'||type==='error'||state==='done'||state==='error'||m.ok===true||m.ok===false&&progress===null;
  if(terminal){
    if(type==='error'||state==='error'||m.ok===false){
      finishUpdate({ok:false,error:m.error||m.message||'Ошибка обновления базы'});
    }else{
      finishUpdate({ok:true,count:m.count,updated_at:m.updated_at});
    }
    return;
  }
  if(type==='status'||type==='progress'||type==='in_progress'||type==='running'||state==='in_progress'||state==='running'){
    upd.lastServerStageAt=Date.now();
    const text=m.text||m.stage||m.message||'';
    if(text)updSetStage(updStageFor(text));
    if(progress!==null&&progress>0){upd.gotProgress=true;updAdvanceTo(progress)}
    return;
  }
  if(progress!==null&&progress>0){
    upd.lastServerStageAt=Date.now();
    upd.gotProgress=true;updAdvanceTo(progress);
    if(m.text||m.stage)updSetStage(updStageFor(m.text||m.stage));
  }
}
function updStartPolling(){
  if(upd.poll)return;
  let misses=0,idle=0;
  upd.poll=setInterval(async()=>{
    if(!upd.running){updStopPolling();return}
    try{
      const r=await fetch('/api/state',{cache:'no-store'});
      if(!r.ok)return;
      const s=await r.json();misses=0;
      const st=String(s.state||'').toLowerCase();
      if(s.running||s.in_progress||st==='running'||st==='in_progress'){
        idle=0;upd.lastServerStageAt=Date.now();
        if(s.stage||s.text)updSetStage(updStageFor(s.stage||s.text));
        if(typeof s.progress==='number'&&s.progress>0){upd.gotProgress=true;updAdvanceTo(s.progress)}
        return;
      }
      if(st==='done'||s.done===true){
        updStopPolling();finishUpdate({ok:true,count:s.count,updated_at:s.updated_at});return;
      }
      if(st==='error'||s.error){
        updStopPolling();finishUpdate({ok:false,error:s.error||'Ошибка обновления базы'});return;
      }
      if(++idle>=3){
        updStopPolling();finishUpdate({ok:false,error:'Не удалось запустить обновление. Обновите страницу и попробуйте ещё раз.'});
      }
    }catch(_){
      if(++misses>=3){
        updStopPolling();finishUpdate({ok:false,error:'Связь с локальным сервером прервана'});
      }
    }
  },700);
}
function startUpdate(){
  if(!IS_LOCAL)return;
  const p=$('#updPanel');p.classList.add('open');
  if(upd.running)return;
  if(upd.timer){clearInterval(upd.timer);upd.timer=null}
  updStopPolling();
  probeServer().then(s=>{
    if(!s){showOffline();return}
    if(upd.base){location.href=upd.base;return}
    updResetProgress();
    $('#updNote').innerHTML='Собираем актуальные данные с официальных сайтов учебных заведений и сохраняем обновлённый каталог. Это может занять несколько минут.';
    $('#updCopy').hidden=true;$('#updOpen').hidden=true;$('#updRetry').hidden=true;
    $('#updHint').textContent='';setReloadLabel('Перечитать каталог');
    updRun(true);$('#updStatus').textContent='обновление…';
    updSetStage(UPD_STAGES.prep);
    updSetProgress(5,true);
    upd.lastServerStageAt=Date.now();
    updStartAnim();
    const es=new EventSource('/api/update?token='+encodeURIComponent(upd.token||''));
    upd.es=es;
    es.onmessage=e=>{
      let m;try{m=JSON.parse(e.data)}catch(_){return}
      updHandleMessage(m);
    };
    es.onerror=()=>{
      if(upd.es===es){es.close();upd.es=null}
      // Соединение SSE могло закрыться после завершения или оборваться — уточняем статус через /api/state.
      if(upd.running&&!upd.finishing)updStartPolling();
    };
  });
}
function finishUpdate(m){
  if(upd.finishing||!upd.running)return;
  if(upd.es){try{upd.es.close()}catch(_){}upd.es=null}
  updStopPolling();updStopAnim();
  const p=$('#updPanel');
  if(m&&m.ok){
    upd.finishing=true;
    $('#updStatus').textContent='сохранение…';
    const from=Math.max(upd.pct,5),dur=reduced?120:650,t0=performance.now();
    const ease=t=>1-Math.pow(1-t,3);
    upd.finishTimer=setInterval(()=>{
      const t=Math.min(1,(performance.now()-t0)/dur);
      upd.pct=from+(100-from)*ease(t);
      updRender();
      if(t>=1){updStopFinish();upd.pct=100;updRender();updFinishSuccess(m)}
    },30);
  }else{
    updFinishError(m||{});
  }
}
function updFinishSuccess(m){
  const p=$('#updPanel');
  updRun(false);
  p.classList.remove('bad');p.classList.add('ok');
  $('#updStatus').textContent='готово ✓';
  updSetStage(UPD_STAGES.done);
  $('#updNote').textContent='Каталог обновлён. Данные на странице уже обновлены.';
  try{sessionStorage.setItem('pt_updated',JSON.stringify({count:m.count,updated_at:m.updated_at}))}catch(_){}
  refreshCatalog();
  let n=3;$('#updHint').textContent='Страница обновится через '+n+'…';
  setReloadLabel('Обновить сейчас');
  upd.timer=setInterval(()=>{n--;if(n<=0){clearInterval(upd.timer);location.reload()}else $('#updHint').textContent='Страница обновится через '+n+'…'},1000);
}
function updFinishError(m){
  const p=$('#updPanel');
  updRun(false);
  if(upd.pct<5){upd.pct=5;updRender()}
  p.classList.remove('ok');p.classList.add('bad');
  $('#updStatus').textContent='ошибка';
  updSetStage('Не удалось обновить базу');
  const msg=String(m.error||'');
  let note='Не удалось обновить базу. Попробуйте ещё раз позже.';
  if(/уже выполняется/.test(msg))note='Обновление уже выполняется в другой вкладке.';
  else if(/токен|token/i.test(msg))note='Сессия обновления устарела. Обновите страницу и попробуйте ещё раз.';
  else if(/связ|сервер|прерван/i.test(msg))note='Связь с локальным сервером прервана. Проверьте, что он запущен, и попробуйте ещё раз.';
  else if(msg)note='Не удалось обновить базу: '+msg;
  $('#updNote').textContent=note;
  if(/токен|token/i.test(msg))probeServer();
}
async function refreshCatalog(){
  try{
    if(!['http:','https:'].includes(location.protocol))return false;
    const res=await fetch('programs.json',{cache:'no-store'});
    if(!res.ok)return false;
    const json=await res.json();
    if(!Array.isArray(json.programs)||!json.programs.length)return false;
    state.programs=json.programs.map(normalize);
    const universities=new Set(state.programs.filter(p=>p.modes.includes('11_vuz')).map(p=>p.institution));
    state.programs.forEach(p=>{p.institutionType=universities.has(p.institution)?'vuz':'college'});
    state.updated=CLEAN(json.updated_at)||'—';
    flagDuplicates();
    state.byKey=new Map(state.programs.map(p=>[p.key,p]));
    state.cityCounts={};state.programs.forEach(p=>{state.cityCounts[p.city]=(state.cityCounts[p.city]||0)+1});
    state.cities=Object.keys(state.cityCounts).sort((a,b)=>state.cityCounts[b]-state.cityCounts[a]);
    if(!state.cities.includes(state.filters.city))state.filters.city='all';
    $$('select[data-bind="city"]').forEach(sel=>{
      const cur=sel.value;
      [...sel.options].forEach(o=>{if(o.value!=='all')o.remove()});
      state.cities.forEach(c=>{const o=document.createElement('option');o.value=c;o.textContent=c+' ('+state.cityCounts[c]+')';sel.appendChild(o)});
      sel.value=[...sel.options].some(o=>o.value===cur)?cur:'all';
    });
    state.compare=state.compare.filter(k=>state.byKey.has(k));
    state.favs=state.favs.filter(k=>state.byKey.has(k));
    const au=$('#aboutUpdated'),fu=$('#footUpdated');if(au)au.textContent=state.updated;if(fu)fu.textContent=state.updated;
    buildHero();buildMap();buildCharts();renderFavorites();updateFavCount();renderTray();refresh();
    return true;
  }catch(_){return false}
}
function bindUpdater(){
  if(!IS_LOCAL)return;
  $('#updBtn').addEventListener('click',startUpdate);
  $('#updBtnM').addEventListener('click',()=>{setMenu(false);startUpdate()});
  $('#updClose').addEventListener('click',()=>$('#updPanel').classList.remove('open'));
  $('#updReload').addEventListener('click',()=>{if(upd.timer)clearInterval(upd.timer);location.reload()});
  $('#updCancel').addEventListener('click',()=>{
    if(!upd.running||!upd.server)return;
    if(upd.es){upd.es.close();upd.es=null}
    updStopPolling();updStopFinish();
    fetch('/api/cancel?token='+encodeURIComponent(upd.token||'')).catch(()=>{});
    updRun(false);$('#updStatus').textContent='отменено';
    updSetStage('Обновление отменено');
    $('#updNote').textContent='Обновление отменено. Текущие данные каталога не изменены.';
  });
  $('#updCopy').addEventListener('click',()=>{
    const cmd='python serve.py';
    const ok=()=>toast('Команда скопирована: '+cmd,'ok');
    if(navigator.clipboard&&navigator.clipboard.writeText)navigator.clipboard.writeText(cmd).then(ok,()=>toast('Скопируйте вручную: '+cmd,'info'));
    else toast('Скопируйте вручную: '+cmd,'info');
  });
  $('#updRetry').addEventListener('click',()=>{
    $('#updStatus').textContent='проверка…';
    updSetStage('Проверка подключения…');
    probeServer().then(s=>{
      if(s){ if(upd.base){location.href=upd.base}else{toast('Сервер найден — запускаю обновление','ok');startUpdate()} }
      else{$('#updStatus').textContent='локальный каталог';updSetStage('Локальный каталог');toast('Сервер не отвечает. Запустите локальный сервер и попробуйте снова.','bad')}
    });
  });
}

/* ================= СОБЫТИЯ ================= */
function setMenu(open){
  const menu=$('#mmenu'),toggle=$('#burger');
  menu.classList.toggle('open',open);toggle.setAttribute('aria-expanded',String(open));
}
function focusBack(target,fallback){
  const good=target?.isConnected&&!target.matches(':disabled')&&!target.closest('[inert]')&&target.getClientRects().length;
  (good?target:fallback)?.focus({preventScroll:true});
}
function setModalBackground(active){
  ['#topnav','#mmenu','.hero','main','footer','#tray','#backtop','#updPanel','.skip-link'].forEach(s=>{
    const el=document.querySelector(s);if(el)el.inert=active;
  });
}
function installDialogKeys(){
  document.addEventListener('keydown',e=>{
    if(e.key!=='Tab')return;
    const modal=$('#cmpModal.open')||$('#drawer.open');if(!modal)return;
    const items=[...modal.querySelectorAll('a[href],button:not(:disabled),input:not(:disabled),select:not(:disabled),textarea:not(:disabled),[tabindex="0"]')].filter(x=>!x.closest('[inert]')&&x.getClientRects().length);
    if(!items.length)return;
    const first=items[0],last=items[items.length-1],cur=document.activeElement;
    if(!modal.contains(cur)||(e.shiftKey?cur===first:cur===last)){e.preventDefault();(e.shiftKey?last:first).focus()}
  });
}
function hasContactText(s){return typeof s==='string'&&s.trim()!==''&&!/^(—|-|нет|не указан[ыа]?)$/i.test(s.trim())}
async function copyContact(text,trigger){
  if(navigator.clipboard?.writeText){
    try{await navigator.clipboard.writeText(text);return true}catch(_){}
  }
  const area=document.createElement('textarea');
  area.className='clipboard-copy-area';area.value=text;area.setAttribute('aria-label','Текст для копирования');area.readOnly=true;
  trigger.parentElement.append(area);area.focus({preventScroll:true});area.select();area.setSelectionRange(0,area.value.length);
  let ok=false;try{ok=document.execCommand('copy')===true}catch(_){}
  area.remove();focusBack(trigger,$('#drawerClose'));return ok;
}

function bindEvents(){
  $('#grid').addEventListener('click',e=>{
    const act=e.target.closest('[data-act]');if(!act)return;
    const key=act.dataset.key;
    if(act.dataset.act==='fav'){const on=act.getAttribute('aria-pressed')!=='true';setFav(key,on);toast(on?'Добавлено в избранное ⭐':'Убрано из избранного',on?'ok':'',on?null:{label:'Вернуть',fn:()=>setFav(key,true)})}
    else if(act.dataset.act==='cmp'){setCmp(key,!state.compare.includes(key))}
    else if(act.dataset.act==='open'){
      const trigger=act.matches('article')?act.querySelector('.more-link'):act;
      trigger.focus({preventScroll:true});openDrawer(key);
    }
  });
  
  $('#moreBtn').addEventListener('click',()=>{state.visible+=PAGE;renderCatalog()});
  $('#emptyReset').addEventListener('click',()=>{resetFilters();state.traj=null;refresh();toast('Фильтры сброшены','ok')});
  $('#chips').addEventListener('click',e=>{
    const b=e.target.closest('[data-clear]');if(!b)return;
    const k=b.dataset.clear;
    if(k==='traj')state.traj=null;else if(k==='q')state.filters.q='';else state.filters[k]='all';
    refresh();
  });
  $('#search').addEventListener('input',debounce(e=>{state.filters.q=e.target.value;refresh()},200));
  $$('[data-bind]').forEach(el=>el.addEventListener('change',()=>{state.filters[el.dataset.bind]=el.value;refresh()}));
  $('#fundSeg').addEventListener('click',e=>{const b=e.target.closest('[data-fund]');if(!b)return;state.filters.fund=b.dataset.fund;refresh()});
  $('#traj').addEventListener('click',e=>{
    const b=e.target.closest('.traj');if(!b)return;
    state.traj=state.traj===b.dataset.traj?null:b.dataset.traj;
    refresh();
  });
  $('#egeGrid').addEventListener('click',e=>{
    const b=e.target.closest('[data-step]');if(!b)return;
    const tile=b.closest('.subj'),s=tile.dataset.subj;
    state.ege[s]=clamp((state.ege[s]||0)+ +b.dataset.step,0,100);
    paintSubj(tile);updateSum();refreshScores();
  });
  $('#egeGrid').addEventListener('input',e=>{
    const inp=e.target.closest('[data-subj-input]');if(!inp)return;
    const s=inp.dataset.subjInput,v=clamp(parseInt(inp.value||'0',10)||0,0,100);
    state.ege[s]=v;paintSubj(inp.closest('.subj'));updateSum();refreshScores();
  });
  $('#egeReset').addEventListener('click',()=>{state.ege={};$$('#egeGrid .subj').forEach(paintSubj);updateSum();refresh();toast('Баллы ЕГЭ сброшены','ok')});
  $('#gpaRange').addEventListener('input',e=>{
    state.gpa=+e.target.value;
    $('#gpaVal').textContent=state.gpa.toFixed(2).replace('.',',');
    $('#gpaHonors').classList.toggle('show',state.gpa>=4.75);
    refreshScores();
  });
  $('#saveBtn').addEventListener('click',()=>{
    store.set('pt_saved_v1',{traj:state.traj,ege:state.ege,gpa:state.gpa,filters:state.filters});
    $('#savedNote').classList.add('show');setTimeout(()=>$('#savedNote').classList.remove('show'),3500);
    toast('Подбор сохранён — восстановим при следующем визите','ok');
  });
  $('#resetAll').addEventListener('click',()=>{
    store.set('pt_saved_v1',null);
    state.traj=null;state.ege={};state.gpa=4.2;$('#gpaRange').value=4.2;$('#gpaVal').textContent='4,20';$('#gpaHonors').classList.remove('show');
    resetFilters();$$('#egeGrid .subj').forEach(paintSubj);updateSum();refresh();toast('Подбор сброшен','ok');
  });
  $('#cityList').addEventListener('click',e=>{
    const b=e.target.closest('[data-city]');if(!b)return;
    state.filters.city=state.filters.city===b.dataset.city?'all':b.dataset.city;
    refresh();if(state.filters.city!=='all')document.getElementById('catalog').scrollIntoView({behavior:reduced?'auto':'smooth'});
  });
  $('#mapReset').addEventListener('click',()=>{state.filters.city='all';refresh();toast('Показаны все города','ok')});
  $('#favList').addEventListener('click',e=>{
    const act=e.target.closest('[data-act]');if(!act)return;
    const key=act.dataset.key,a=act.dataset.act;
    if(a==='fav-del'){setFav(key,false);toast('Убрано из избранного','',{label:'Вернуть',fn:()=>setFav(key,true)})}
    else if(a==='fav-cmp')setCmp(key,!state.compare.includes(key));
    else if(a==='fav-up')moveFav(key,-1);
    else if(a==='fav-down')moveFav(key,1);
    else if(a==='fav-open')openDrawer(key);
  });
  
  let dragKey=null;
  $('#favList').addEventListener('dragstart',e=>{const li=e.target.closest('.favitem');if(!li)return;dragKey=li.dataset.key;li.classList.add('dragging');e.dataTransfer.effectAllowed='move';try{e.dataTransfer.setData('text/plain',dragKey)}catch(_){}});
  $('#favList').addEventListener('dragover',e=>{e.preventDefault();const li=e.target.closest('.favitem');$$('#favList .favitem').forEach(x=>x.classList.remove('drop-hint'));if(li&&li.dataset.key!==dragKey)li.classList.add('drop-hint')});
  $('#favList').addEventListener('drop',e=>{
    e.preventDefault();
    if(!dragKey)return;
    const li=e.target.closest('.favitem');
    const from=state.favs.indexOf(dragKey);
    if(from<0)return;
    if(li&&li.dataset.key!==dragKey){
      const to=state.favs.indexOf(li.dataset.key);
      if(to>=0){state.favs.splice(from,1);state.favs.splice(to,0,dragKey)}
    }else if(!li){
      state.favs.splice(from,1);state.favs.push(dragKey);
    }
    store.set('pt_favs_v1',state.favs);renderFavorites();
  });
  $('#favList').addEventListener('dragend',()=>{dragKey=null;$$('#favList .favitem').forEach(x=>x.classList.remove('dragging','drop-hint'))});
  $('#favClear').addEventListener('click',()=>{
    if(!state.favs.length)return;
    const snap=[...state.favs];state.favs=[];store.set('pt_favs_v1',[]);renderFavorites();updateFavCount();
    $$('#grid [data-act="fav"]').forEach(b=>b.setAttribute('aria-pressed','false'));
    toast('Избранное очищено','bad',{label:'Вернуть всё',fn:()=>{state.favs=snap;store.set('pt_favs_v1',snap);renderFavorites();updateFavCount();refresh()}});
  });
  $('#favExport').addEventListener('click',()=>{
    const rows=state.favs.map(k=>state.byKey.get(k)).filter(Boolean);
    if(!rows.length){toast('Список избранного пуст','bad');return}
    exportCSV(rows,'izbrannoe-postupai-tula.csv');
  });
  const doCsv=()=>{if(!state.filtered.length){toast('Нечего экспортировать — каталог пуст','bad');return}exportCSV(state.filtered,'postupai-tula-2026.csv')};
  $('#csvBtn').addEventListener('click',doCsv);$('#csvBtnM').addEventListener('click',()=>{doCsv();setMenu(false)});
  $('#trayChips').addEventListener('click',e=>{const b=e.target.closest('[data-tray-x]');if(b)setCmp(b.dataset.trayX,false)});
  $('#trayGo').addEventListener('click',openCompare);
  $('#trayClear').addEventListener('click',()=>{[...state.compare].forEach(k=>setCmp(k,false))});
  $('#cmpClose').addEventListener('click',closeCompare);
  $('#cmpModal').addEventListener('click',e=>{if(e.target===e.currentTarget)closeCompare()});
  $('#cmpBody').addEventListener('click',e=>{
    const b=e.target.closest('[data-cmp-x]');if(!b)return;
    setCmp(b.dataset.cmpX,false);
    if(state.compare.length<2)closeCompare();else openCompare();
  });
  $('#drawerClose').addEventListener('click',closeDrawer);
  $('#scrim').addEventListener('click',()=>{if($('#cmpModal').classList.contains('open'))closeCompare();else closeDrawer()});
  $('#drFoot').addEventListener('click',e=>{
    const f=e.target.closest('[data-dr-fav]'),c=e.target.closest('[data-dr-cmp]');
    if(f){const on=!state.favs.includes(f.dataset.drFav);setFav(f.dataset.drFav,on);toast(on?'Добавлено в избранное ⭐':'Убрано из избранного',on?'ok':'')}
    if(c)setCmp(c.dataset.drCmp,!state.compare.includes(c.dataset.drCmp));
  });
  $('#drawerBody').addEventListener('click',async e=>{
    const b=e.target.closest('[data-copy-kind]');if(!b)return;
    const p=state.byKey.get(drawerKey),k=b.dataset.copyKind;
    if(!p||!['address','contacts'].includes(k)||!hasContactText(p[k]))return;
    const ok=await copyContact(p[k],b);
    toast(ok?(k==='address'?'Адрес скопирован':'Контакты скопированы'):'Не удалось скопировать автоматически. Выделите текст в карточке и скопируйте вручную.',ok?'ok':'info');
  });
  $('#heroVisual').addEventListener('click',e=>{const b=e.target.closest('[data-hero-key]');if(b)openDrawer(b.dataset.heroKey)});
  $('#burger').addEventListener('click',()=>setMenu(!$('#mmenu').classList.contains('open')));
  document.addEventListener('pointerdown',e=>{if(!e.target.closest('#mmenu,#burger'))setMenu(false)});
  matchMedia('(min-width:1024px)').addEventListener('change',e=>{if(e.matches)setMenu(false)});
  $$('#mmenu a').forEach(a=>a.addEventListener('click',()=>setMenu(false)));
  document.addEventListener('keydown',e=>{
    if(e.key==='Escape'){
      if($('#cmpModal').classList.contains('open'))closeCompare();
      else if($('#drawer').classList.contains('open'))closeDrawer();
      else if($('#updPanel').classList.contains('open')&&!upd.running)$('#updPanel').classList.remove('open');
      else if($('#mmenu').classList.contains('open')){setMenu(false);$('#burger').focus()}
    }
    if(e.key==='/'&&!document.querySelector('#drawer.open,#cmpModal.open')&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&!/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)){e.preventDefault();$('#search').focus();$('#search').select()}
  });
  const onScroll=()=>{
    const h=document.documentElement,max=h.scrollHeight-h.clientHeight;
    $('#prog').style.width=(max>0?h.scrollTop/max*100:0)+'%';
    $('#backtop').classList.toggle('show',h.scrollTop>600);$('#backtop').tabIndex=h.scrollTop>600?0:-1;
  };
  onScroll();addEventListener('scroll',()=>requestAnimationFrame(onScroll),{passive:true});
  $('#backtop').addEventListener('click',()=>scrollTo({top:0,behavior:reduced?'auto':'smooth'}));
}
function resetFilters(){state.filters={q:'',fund:'all',city:'all',dorm:'all',level:'all',sort:'rec',institutionType:'all',subject:'all'}}

/* ================= НАБЛЮДАТЕЛИ ================= */
function initObservers(){
  const rv=new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('in');rv.unobserve(x.target)}}),{threshold:.12});
  $$('.rv').forEach(el=>rv.observe(el));
  const chartObs=new IntersectionObserver(es=>es.forEach(x=>{if(x.isIntersecting){x.target.classList.add('grow');chartObs.unobserve(x.target)}}),{threshold:.3});
  $$('.chart').forEach(el=>chartObs.observe(el));
  const links=$$('.navlinks a[data-spy]');
  const spy=new IntersectionObserver(es=>es.forEach(x=>{
    if(x.isIntersecting){links.forEach(a=>a.classList.toggle('active',a.dataset.spy===x.target.id))}
  }),{rootMargin:'-40% 0px -55% 0px'});
  ['podbor','map','catalog','stats','favorites','about'].forEach(id=>{const el=document.getElementById(id);if(el)spy.observe(el)});
}

/* ================= ЗАГРУЗКА / СТАРТ ================= */
async function loadData(){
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
  return Array.isArray(json?.programs)&&json.programs.length ? {json, demo:false} : {json:{programs:[],updated_at:''},demo:true};
}
(async function init(){
  buildEge();
  const {json,demo}=await loadData();
  state.demo=demo;state.updated=CLEAN(json.updated_at)||'—';
  state.programs=json.programs.map(normalize);
  // Identify the institution, not merely this programme's level: a university may offer СПО.
  const universities=new Set(state.programs.filter(p=>p.modes.includes('11_vuz')).map(p=>p.institution));
  state.programs.forEach(p=>{p.institutionType=universities.has(p.institution)?'vuz':'college'});
  const subjectSelect=$('#catalog-subject');
  [...new Set(state.programs.flatMap(p=>p.declaredSubjects))].sort((a,b)=>a.localeCompare(b,'ru')).forEach(s=>subjectSelect.add(new Option(s,s)));
  flagDuplicates();
  state.byKey=new Map(state.programs.map(p=>[p.key,p]));
  state.cityCounts={};state.programs.forEach(p=>{state.cityCounts[p.city]=(state.cityCounts[p.city]||0)+1});
  state.cities=Object.keys(state.cityCounts).sort((a,b)=>state.cityCounts[b]-state.cityCounts[a]);
  $$('select[data-bind="city"]').forEach(sel=>{state.cities.forEach(c=>{const o=document.createElement('option');o.value=c;o.textContent=c+' ('+state.cityCounts[c]+')';sel.appendChild(o)})});
  const compared=store.get('pt_compare_v1',[]);
  state.compare=Array.isArray(compared)?[...new Set(compared.filter(k=>state.byKey.has(k)))].slice(0,3):[];
  const favs=store.get('pt_favs_v1',[]);state.favs=Array.isArray(favs)?[...new Set(favs.filter(k=>state.byKey.has(k)))]:[];
  const saved=store.get('pt_saved_v1',null);
  if(saved && typeof saved==='object' && !Array.isArray(saved)){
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
    }
    $('#gpaRange').value=state.gpa;$('#gpaVal').textContent=state.gpa.toFixed(2).replace('.',',');$('#gpaHonors').classList.toggle('show',state.gpa>=4.75);
    setTimeout(()=>toast('Ваш сохранённый подбор восстановлен','info'),900);
  }
  $('#egeGrid').addEventListener('change',e=>{const i=e.target.closest('[data-subj-input]');if(i)i.value=state.ege[i.dataset.subjInput]||'';});
  $$('#egeGrid .subj').forEach(paintSubj);updateSum();
  $('#aboutUpdated').textContent=state.updated;$('#footUpdated').textContent=state.updated;
  buildHero();buildMap();buildCharts();renderFavorites();updateFavCount();renderTray();
  bindEvents();installDialogKeys();refresh();initObservers();
  if(IS_LOCAL){
    ['#updBtn','#updBtnM','#updPanel'].forEach(s=>{const el=$(s);if(el)el.hidden=false});
    bindUpdater();
    probeServer().then(s=>{
      const b=$('#updBtn');
      if(s){b.classList.add('on');b.title='Сервер обновлений доступен · '+s.count+' программ · обновлено '+s.updated_at}
      else b.title='Обновление базы: нажмите — запустим опрос сайтов или подскажем команду';
    });
  }else{
    ['#updBtn','#updBtnM','#updPanel'].forEach(s=>{const el=$(s);if(el)el.hidden=true});
  }
  try{
    const f=sessionStorage.getItem('pt_updated');
    if(f){sessionStorage.removeItem('pt_updated');const d=JSON.parse(f);
      setTimeout(()=>toast('База обновлена: '+d.count+' '+plural(d.count,['программа','программы','программ'])+' · '+d.updated_at,'ok'),700)}
  }catch(_){}
  if(demo){$('#demoNote').hidden=false;setTimeout(()=>toast('Каталог не загрузился. Проверьте programs.json и assets/programs.snapshot.js в папке сайта.','info'),1400)}
})();
