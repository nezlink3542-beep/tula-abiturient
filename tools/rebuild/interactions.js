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
