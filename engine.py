import argparse
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, unquote
import json
import os
from playwright.sync_api import sync_playwright

SCRIPT = Path(__file__).with_name("dom_audit.js").read_text(encoding="utf-8")
from deep_probe import VIEWPORTS, measure, scroll_samples

def valid_path(path):
    return isinstance(path,str) and path.startswith("/") and not path.startswith("//") and not any(x in path for x in ("\\","%","?","#")) and not any(x in (".","..") for x in path.split("/"))

def allowed(url, origin, tenant):
    try:
        p=urlsplit(url)
        return p.scheme=="https" and p.netloc==urlsplit(origin).netloc and not p.username and not p.password and valid_path(p.path) and (p.path==tenant or p.path.startswith(tenant+"/"))
    except (TypeError,ValueError):
        return False

def validate(config):
    origin=config["origin"]
    p=urlsplit(origin)
    tenant=config["tenant"]
    if p.scheme!="https" or not p.hostname or p.username or p.password or origin!=f"https://{p.netloc}" or not valid_path(tenant) or tenant=="/" or tenant.endswith("/"):
        raise ValueError("INVALID_SCOPE")
    routes=config["routes"]
    if not isinstance(routes,list) or not routes or len(routes)>200 or not all(valid_path(r) for r in routes):
        raise ValueError("INVALID_ROUTES")
    if not isinstance(config["admin_selector"],str) or not config["admin_selector"].strip():
        raise ValueError("ADMIN_SELECTOR_REQUIRED")
    return origin,tenant,routes

def icon_candidates(groups):
    issues=[]
    for group,items in groups.items():
        if len(items)<3: continue
        sizes=Counter((i["width"],i["height"],i["stroke"]) for i in items)
        baseline,n=sizes.most_common(1)[0]
        if n/len(items)>=.6:
            for i in items:
                actual=(i["width"],i["height"],i["stroke"])
                if actual!=baseline:
                    issues.append({"code":"ICON_SIZE_OR_STROKE_CANDIDATE","group":group,"selector":i["selector"],"actual":list(actual),"baseline":list(baseline)})
        if group.endswith("/icon-only") and sum(abs(i["offset_x"])<=2 and abs(i["offset_y"])<=2 for i in items)/len(items)>=.6:
            for i in items:
                if abs(i["offset_x"])>2 or abs(i["offset_y"])>2:
                    issues.append({"code":"ICON_CENTER_ALIGNMENT_CANDIDATE","group":group,"selector":i["selector"],"offset_x":i["offset_x"],"offset_y":i["offset_y"]})
    return issues

def scan(page, direction="rtl", deep_options=None):
    data=page.evaluate(SCRIPT)
    data["issues"]+=icon_candidates(data["icon_groups"])
    if data["direction"]!=direction:
        data["issues"].append({"code":"UNEXPECTED_DOCUMENT_DIRECTION","actual":data["direction"],"expected":direction})
    data["navigation_timing"]=page.evaluate("() => {const e=performance.getEntriesByType('navigation')[0];return e?{response_start_ms:e.responseStart,dom_content_loaded_ms:e.domContentLoadedEventEnd,load_ms:e.loadEventEnd,resource_count:performance.getEntriesByType('resource').length}:null}")
    data["deep"]=measure(page,deep_options)
    data["issues"]+=data["deep"]["issues"]
    return data

def audit(config,state,browser_name,system=False):
    if os.environ.get("GITHUB_ACTIONS")=="true":
        raise RuntimeError("LIVE_AUDIT_DISABLED_IN_PUBLIC_WORKFLOW")
    origin,tenant,routes=validate(config)
    if not Path(state).is_file(): raise RuntimeError("AUTH_STATE_MISSING")
    records=[]
    with sync_playwright() as p:
        opts={"headless":True}
        if system and browser_name=="chromium":opts["executable_path"]="/usr/bin/chromium"
        browser=getattr(p,browser_name).launch(**opts)
        try:
            for width,height in VIEWPORTS:
                context=browser.new_context(viewport={"width":width,"height":height},storage_state=state,accept_downloads=False,has_touch=width<=430,device_scale_factor=2 if width<=430 else 1,service_workers="block")
                try:
                    for route in routes:
                        item={"route":route,"viewport":[width,height],"status":"NOT_RUN","browser":browser_name}
                        records.append(item)
                        page=context.new_page()
                        errors=Counter()
                        page.on("pageerror",lambda _:errors.update(["pageerror"]))
                        page.on("console",lambda msg:errors.update(["console_error"]) if msg.type=="error" else None)
                        page.on("requestfailed",lambda _:errors.update(["request_failed"]))
                        page.on("response",lambda res:errors.update(["http_"+str(res.status)]) if res.status>=400 else None)
                        # Block navigations outside the approved tenant. Do not block app asset/API subresources.
                        def guard(r):
                            if r.request.is_navigation_request() and r.request.frame==page.main_frame and not allowed(r.request.url,origin,tenant):r.abort()
                            else:r.continue_()
                        page.route("**/*",guard)
                        try:
                            url=origin+tenant+route
                            if not allowed(url,origin,tenant):raise RuntimeError("OUT_OF_SCOPE")
                            response=page.goto(url,wait_until="domcontentloaded",timeout=30000)
                            if not allowed(page.url,origin,tenant) or urlsplit(page.url).path.rstrip("/")!=urlsplit(url).path.rstrip("/"):raise RuntimeError("UNEXPECTED_REDIRECT")
                            if response and response.status>=400:raise RuntimeError("HTTP_ERROR")
                            page.locator(config["admin_selector"]).first.wait_for(state="visible",timeout=10000)
                            page.evaluate("() => Promise.race([document.fonts.ready,new Promise(r=>setTimeout(r,1500))])")
                            deep_options={**config.get("deep_options",{}),"touch":width<=430}
                            item["dom"]=scan(page,config.get("expected_direction","rtl"),deep_options)
                            item["scroll_probe"]=scroll_samples(page,deep_options,max_samples=8)
                            item["status"]="MEASURED"
                        except Exception as exc:
                            item["status"]="BLOCKED"
                            item["reason"]=type(exc).__name__
                        finally:
                            item["runtime_counts"]=dict(errors)
                            page.close()
                finally:context.close()
        finally:browser.close()
    return {"verdict":"INCOMPLETE_FUNCTIONAL_QA","pages":records,"navigation_counts":dict(Counter(r["status"] for r in records))}

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--config",required=True);parser.add_argument("--state",required=True);parser.add_argument("--out",required=True)
    parser.add_argument("--browser",choices=["chromium","firefox","webkit"],default="chromium")
    parser.add_argument("--system-chromium",action="store_true")
    args=parser.parse_args()
    if Path(args.out).exists():raise SystemExit("BLOCKED: report already exists")
    data=audit(json.loads(Path(args.config).read_text(encoding="utf-8")),args.state,args.browser,args.system_chromium)
    with Path(args.out).open("x",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps(data["navigation_counts"]))
    return 2 if data["navigation_counts"].get("BLOCKED") else 0

if __name__=="__main__":raise SystemExit(main())
