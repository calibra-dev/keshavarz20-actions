() => {
  const visible=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none'&&!e.closest('[inert],[aria-hidden="true"]')};
  const round=n=>Math.round(n*100)/100;
  const rect=e=>{const r=e.getBoundingClientRect();return {x:round(r.x),y:round(r.y),w:round(r.width),h:round(r.height)}};
  const selector=e=>{const p=[];for(let i=0;e&&e.nodeType===1&&i<12;i++,e=e.parentElement){let n=1;for(let k=e.previousElementSibling;k;k=k.previousElementSibling)if(k.tagName===e.tagName)n++;p.unshift(e.tagName.toLowerCase()+':nth-of-type('+n+')')}return p.join(' > ')};
  const name=e=>!!((e.getAttribute('aria-label')||'').trim()||(e.getAttribute('aria-labelledby')||'').trim()||(e.getAttribute('title')||'').trim()||(e.innerText||'').trim()||(e.labels&&[...e.labels].some(l=>l.textContent.trim()))||e.querySelector('svg title,img[alt]:not([alt=""])'));
  const root=document.documentElement,issues=[],groups={},tokens={};
  const add=(code,e,data={})=>issues.push({code,selector:selector(e),rect:rect(e),...data});
  if(root.scrollWidth>innerWidth+2)issues.push({code:'PAGE_HORIZONTAL_OVERFLOW',width:root.scrollWidth,viewport:innerWidth});
  const controls=[...document.querySelectorAll('button,a[href],input:not([type=hidden]),select,textarea,[role=button],[role=checkbox],[role=switch]')].filter(visible);
  const region=e=>e.closest('nav,aside,[role=navigation]')?'navigation':e.closest('header')?'header':e.closest('table')?'table':'content';
  for(const e of controls){
    const r=e.getBoundingClientRect(),s=getComputedStyle(e);
    if(!name(e))add('POSSIBLE_MISSING_ACCESSIBLE_NAME',e);
    if((r.width<24||r.height<24)&&!e.matches('input[type=checkbox],input[type=radio]')&&!e.closest('table'))add('SMALL_TARGET_CANDIDATE',e);
    if((r.left< -2||r.right>innerWidth+2)&&r.bottom>0&&r.top<innerHeight){
      let clipped=false;for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement)if(['auto','scroll','hidden','clip'].includes(getComputedStyle(p).overflowX)){clipped=true;break;}
      if(!clipped)add('CONTROL_OFF_VIEWPORT',e);
    }
    if(e.clientWidth>0&&e.scrollWidth>e.clientWidth+3&&['hidden','clip'].includes(s.overflowX)&&s.textOverflow!=='ellipsis')add('CLIPPED_CONTROL_CANDIDATE',e);
    const g=region(e)+'/'+e.tagName.toLowerCase(),key=[s.fontSize,s.fontWeight,s.lineHeight,s.borderRadius,s.paddingInlineStart,s.paddingInlineEnd,s.gap].join('|');(tokens[g]??={})[key]=((tokens[g]??{})[key]||0)+1;
  }
  for(const e of [...document.querySelectorAll('svg')].filter(visible)){
    const r=e.getBoundingClientRect();if(r.width<8||r.height<8||r.width>48||r.height>48||e.closest('[role=img],figure,[data-chart],.recharts-wrapper'))continue;
    const c=e.closest('button,a,[role=button]');if(!c)continue;const cr=c.getBoundingClientRect();
    const k=region(e)+'/'+(c.matches('a')?'link':'button')+'/'+((c.innerText||'').trim()?'labelled':'icon-only');
    const shapes=[...e.querySelectorAll('path,line,rect,circle,polyline,polygon')].slice(0,20);
    const strokes=[...new Set(shapes.map(x=>getComputedStyle(x)).filter(s=>s.stroke!=='none').map(s=>s.strokeWidth))].sort().join(',')||getComputedStyle(e).strokeWidth;
    (groups[k]??=[]).push({selector:selector(e),width:round(r.width),height:round(r.height),stroke:strokes,offset_x:round(r.x+r.width/2-cr.x-cr.width/2),offset_y:round(r.y+r.height/2-cr.y-cr.height/2)});
  }
  const forms=[...document.querySelectorAll('form')].filter(visible).map(f=>({selector:selector(f),fields:f.querySelectorAll('input,select,textarea,[contenteditable=true]').length,required:f.querySelectorAll('[required],[aria-required=true]').length}));
  return {width:innerWidth,height:innerHeight,direction:getComputedStyle(root).direction,controls:controls.length,forms,tabs:[...document.querySelectorAll('[role=tab]')].filter(visible).length,token_groups:tokens,icon_groups:groups,issues:issues.slice(0,200),issue_count:issues.length};
}
