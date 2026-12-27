(options={}) => {
  const controlsSelector='button,a[href],input:not([type=hidden]),select,textarea,summary,[role=button],[role=tab],[role=menuitem],[role=checkbox],[role=switch],[role=combobox],[role=slider],[contenteditable=true]';
  const round=n=>Math.round(n*100)/100;
  const box=r=>({x:round(r.left),y:round(r.top),w:round(r.width),h:round(r.height)});
  const vw=innerWidth,vh=innerHeight;
  const viewport={left:0,top:0,right:vw,bottom:vh,width:vw,height:vh};
  const sel=e=>{
    const p=[];
    for(let n=e;n&&n.nodeType===1;n=n.parentElement){
      let i=1;for(let k=n.previousElementSibling;k;k=k.previousElementSibling)if(k.localName===n.localName)i++;
      p.unshift(n.localName+':nth-of-type('+i+')');
    }
    return p.join(' > ');
  };
  const intersect=(a,b)=>{
    const l=Math.max(a.left,b.left),t=Math.max(a.top,b.top),r=Math.min(a.right,b.right),b1=Math.min(a.bottom,b.bottom);
    return {left:l,top:t,right:r,bottom:b1,width:Math.max(0,r-l),height:Math.max(0,b1-t)};
  };
  const area=r=>r.width*r.height;
  const visible=e=>{
    const r=e.getBoundingClientRect(),s=getComputedStyle(e);
    return r.width>0&&r.height>0&&s.visibility==='visible'&&s.display!=='none'&&Number(s.opacity)>0&&!e.closest('[inert],[aria-hidden=true]');
  };
  const clippedRect=(e,r)=>{
    let x=intersect(r,viewport);
    for(let p=e.parentElement;p&&p!==document.documentElement;p=p.parentElement){
      const s=getComputedStyle(p),b=p.getBoundingClientRect();
      const clipX=['hidden','clip','auto','scroll'].includes(s.overflowX);
      const clipY=['hidden','clip','auto','scroll'].includes(s.overflowY);
      if(clipX||clipY)x=intersect(x,{left:clipX?b.left+p.clientLeft:x.left,right:clipX?b.left+p.clientLeft+p.clientWidth:x.right,top:clipY?b.top+p.clientTop:x.top,bottom:clipY?b.top+p.clientTop+p.clientHeight:x.bottom});
    }
    return x;
  };
  const pts=r=>[.15,.5,.85].flatMap(x=>[.15,.5,.85].map(y=>[r.left+r.width*x,r.top+r.height*y]));
  const hit=(e,r)=>{
    const samples=pts(r),blocked=[];
    for(const [x,y] of samples){
      const top=document.elementFromPoint(x,y);
      if(top&&top!==e&&!e.contains(top))blocked.push(top);
    }
    return {ratio:blocked.length/samples.length,blocked_samples:blocked.length,total_samples:samples.length,occluder:blocked[0]?sel(blocked[0]):null};
  };
  const issues=[],limit=500;
  let issueCount=0;
  const add=(code,e,data={})=>{issueCount++;if(issues.length<limit)issues.push({code,selector:sel(e),rect:box(e.getBoundingClientRect()),...data});};
  const all=[...document.querySelectorAll(controlsSelector)].filter(visible);
  const onscreen=all.map(e=>({e,r:e.getBoundingClientRect()})).filter(({e,r})=>area(clippedRect(e,r))>0);
  const capped=onscreen.slice(0,400);
  const enabled=e=>!e.matches(':disabled,[aria-disabled=true]');
  const stateCounts={disabled:0,expanded:0,collapsed:0,selected:0,pressed:0,invalid:0,checked:0};
  for(const e of all){
    if(!enabled(e))stateCounts.disabled++;
    if(e.getAttribute('aria-expanded')==='true')stateCounts.expanded++;
    if(e.getAttribute('aria-expanded')==='false')stateCounts.collapsed++;
    if(e.getAttribute('aria-selected')==='true')stateCounts.selected++;
    if(e.getAttribute('aria-pressed')==='true')stateCounts.pressed++;
    if(e.getAttribute('aria-invalid')==='true'||e.matches(':invalid'))stateCounts.invalid++;
    if(e.getAttribute('aria-checked')==='true'||e.matches(':checked'))stateCounts.checked++;
  }
  for(const {e,r} of capped){
    const s=getComputedStyle(e),v=clippedRect(e,r);
    if(enabled(e)){
      const h=hit(e,v);
      if(h.blocked_samples>=3)add('CONTROL_HIT_AREA_OBSCURED',e,{blocked_ratio:round(h.ratio),blocked_samples:h.blocked_samples,total_samples:h.total_samples,occluder:h.occluder});
      if((r.width<24||r.height<24)&&!e.matches('input[type=checkbox],input[type=radio]'))add('TARGET_24_CANDIDATE',e,{note:'Check WCAG spacing and other exceptions manually'});
      if(options.touch===true&&(r.width<44||r.height<44))add('TOUCH_44_DESIGN_CANDIDATE',e,{note:'Internal mobile design target, not a WCAG AA pass/fail'});
    }
    if(e.matches('button,a,[role=button],[role=tab],[role=menuitem],summary')){
      const w=document.createTreeWalker(e,NodeFilter.SHOW_TEXT);let n,count=0,full=0,shown=0;
      while((n=w.nextNode())&&count<60){
        if(!n.nodeValue.trim()||!n.parentElement||!visible(n.parentElement))continue;
        count++;
        const range=document.createRange();range.selectNodeContents(n);
        for(const rr of range.getClientRects()){
          if(!area(rr))continue;
          full+=area(rr);
          let q=clippedRect(n.parentElement,rr);
          const ps=getComputedStyle(n.parentElement),pr=n.parentElement.getBoundingClientRect();
          if(['hidden','clip','auto','scroll'].includes(ps.overflowX))q=intersect(q,{left:pr.left,right:pr.right,top:q.top,bottom:q.bottom});
          if(['hidden','clip','auto','scroll'].includes(ps.overflowY))q=intersect(q,{left:q.left,right:q.right,top:pr.top,bottom:pr.bottom});
          shown+=area(q);
        }
      }
      if(full>0&&shown/full<.88&&area(v)/area(r)>.95)add('CONTROL_TEXT_CLIPPED_CANDIDATE',e,{visible_text_fraction:round(shown/full),intentional_ellipsis:s.textOverflow==='ellipsis'});
    }
  }
  for(let i=0;i<capped.length;i++)for(let j=i+1;j<capped.length;j++){
    const a=capped[i],b=capped[j];
    if(a.e.contains(b.e)||b.e.contains(a.e)||!enabled(a.e)||!enabled(b.e))continue;
    const p=intersect(clippedRect(a.e,a.r),clippedRect(b.e,b.r));
    if(p.width>=3&&p.height>=3&&area(p)/Math.min(area(a.r),area(b.r))>=.10)
      add('PEER_CONTROL_OVERLAP_CANDIDATE',a.e,{other:sel(b.e),overlap:box(p),smaller_control_fraction:round(area(p)/Math.min(area(a.r),area(b.r)))});
  }
  const mapRoots=options.map_selector?[...document.querySelectorAll(options.map_selector)]:[...document.querySelectorAll('[data-qa-map]')];
  let mapLabels=0;
  for(const m of mapRoots.filter(visible)){
    const ls=[...m.querySelectorAll(options.map_label_selector||'[data-qa-map-label],svg text')].filter(visible);
    const cs=[...m.querySelectorAll(options.map_control_selector||'[data-qa-map-control]')].filter(visible);
    for(const l of ls.slice(0,400)){
      const r=l.getBoundingClientRect();
      if(!area(clippedRect(l,r)))continue;
      mapLabels++;
      if(r.height<11)add('MAP_LABEL_READABILITY_CANDIDATE',l,{rendered_height_css_px:round(r.height),note:'Internal readability threshold; check font, zoom and alternate accessible data'});
      for(const c of cs){
        if(c.contains(l))continue;
        const overlap=intersect(clippedRect(l,r),clippedRect(c,c.getBoundingClientRect()));
        if(area(overlap)/area(r)>.10)add('MAP_LABEL_TOOLBAR_OVERLAP',l,{toolbar:sel(c),covered_fraction:round(area(overlap)/area(r))});
      }
    }
  }
  const active=document.activeElement;
  if(active&&active!==document.body&&active!==document.documentElement&&visible(active)&&enabled(active)){
    const r=active.getBoundingClientRect(),v=clippedRect(active,r);
    if(area(v)===0||hit(active,v).ratio===1)add('FOCUSED_CONTROL_OBSCURED_CANDIDATE',active);
  }
  const dragOverlay=options.drag_overlay_selector||'[data-qa-drag-overlay]';
  const dragActive=options.drag_active_selector||'[data-qa-drag-active=true]';
  if(!document.querySelector(dragActive)){
    for(const e of [...document.querySelectorAll(dragOverlay)].filter(visible))add('DRAG_OVERLAY_WITHOUT_ACTIVE_STATE',e);
  }
  for(const e of document.querySelectorAll('[data-qa-delta][data-qa-trend]')){
    const raw=e.getAttribute('data-qa-delta'),d=Number(raw),t=e.getAttribute('data-qa-trend');
    if(raw!==''&&Number.isFinite(d)&&t!==(d===0?'neutral':d>0?'up':'down'))add('TREND_DIRECTION_MISMATCH',e);
  }
  return {issues,issue_count:issueCount,issues_truncated:issueCount>limit,controls_total:all.length,controls_in_view:onscreen.length,controls_measured:capped.length,controls_truncated:onscreen.length>capped.length,map_roots:mapRoots.length,map_labels_measured:mapLabels,states:stateCounts,scroll:{x:round(scrollX),y:round(scrollY),height:document.documentElement.scrollHeight,viewport_height:vh}};
}