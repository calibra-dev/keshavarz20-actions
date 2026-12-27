"""Geometry and state probes; candidates are not conformance findings."""
from pathlib import Path
from itertools import combinations, product
from collections import Counter

SCRIPT=Path(__file__).with_name("deep_probe.js").read_text(encoding="utf-8")
VIEWPORTS=[(320,720),(360,800),(375,812),(390,844),(412,915),(430,932),(480,900),(600,900),(768,1024),(1024,768),(1280,800),(1366,768),(1440,900),(1920,1080),(2560,1440)]
FACTORS={"width_group":["narrow","mobile","tablet","desktop"],"theme":["light","dark"],"pointer":["mouse","touch"],"content":["normal","long_mixed_rtl","empty"],"dpr":[1,2,3]}

def pair_keys(row):
    return {(i,row[i],j,row[j]) for i,j in combinations(range(len(row)),2)}

def pairwise(factors):
    """Deterministic greedy covering array for the supplied unconstrained factors."""
    names=list(factors)
    if len(names)<2 or any(not factors[k] for k in names):raise ValueError("At least two nonempty factors required")
    rows=list(product(*(factors[k] for k in names)))
    if len(rows)>50000:raise ValueError("Factor space too large")
    cache=[pair_keys(r) for r in rows]
    missing=set().union(*cache)
    chosen=[]
    while missing:
        k=max(range(len(rows)),key=lambda i:len(cache[i]&missing))
        covered=cache[k]&missing
        if not covered:raise RuntimeError("Coverage stalled")
        chosen.append(dict(zip(names,rows[k])))
        missing-=covered
    return chosen

def measure(page,options=None):
    return page.evaluate(SCRIPT,options or {})

def scroll_samples(page,options=None,max_samples=8):
    """Measure viewport states without clicking, then restore original scroll."""
    if not 2<=max_samples<=12:raise ValueError("invalid sample limit")
    original=page.evaluate("() => ({x:scrollX,y:scrollY})")
    samples=[]
    try:
        height=page.evaluate("() => document.documentElement.scrollHeight")
        vh=page.evaluate("() => innerHeight")
        max_y=max(0,height-vh)
        positions=list(range(0,max_y+1,max(1,int(vh*.75))))
        if positions[-1]!=max_y:positions.append(max_y)
        total=len(positions)
        if len(positions)>max_samples:
            positions=sorted({round(i*max_y/(max_samples-1)) for i in range(max_samples)})
        for y in positions:
            page.evaluate("(y) => {window.scrollTo({left:0,top:y,behavior:'instant'})}",y)
            page.evaluate("() => new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
            samples.append(measure(page,options))
        return {"samples":samples,"planned_positions":total,"sampled_positions":len(samples),"sample_limited":total>len(samples),"initial_height":height,"final_height":page.evaluate("() => document.documentElement.scrollHeight")}
    finally:
        page.evaluate("({x,y}) => window.scrollTo({left:x,top:y,behavior:'instant'})",original)
