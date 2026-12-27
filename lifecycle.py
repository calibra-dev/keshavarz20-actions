"""Explicit fixture lifecycle adapter. No guessed destructive controls."""
import argparse
import json
import os
import re
import uuid
from pathlib import Path
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright
from engine import allowed, validate

class Blocked(RuntimeError): pass

def ci_guard():
    if os.environ.get("GITHUB_ACTIONS")=="true":
        if os.environ.get("RAAYTI_PRIVATE_CI")!="1" or os.environ.get("RAAYTI_REPOSITORY_PRIVATE")!="true":
            raise Blocked("AUTHENTICATED_RUN_REQUIRES_PRIVATE_CI")

def locate(root, spec):
    if "role" in spec:return root.get_by_role(spec["role"],name=spec["name"],exact=True)
    if "label" in spec:return root.get_by_label(spec["label"],exact=True)
    if "testid" in spec:return root.get_by_test_id(spec["testid"])
    if "text" in spec:return root.get_by_text(spec["text"],exact=True)
    raise Blocked("UNSUPPORTED_LOCATOR")

def one(root,spec):
    loc=locate(root,spec).filter(visible=True)
    loc.first.wait_for(state="visible",timeout=10000)
    if loc.count()!=1:raise Blocked("AMBIGUOUS_CONTROL")
    return loc.first

def run_flow(page, config, flow, visit=None):
    origin,tenant,_=validate(config)
    name="RAAYTI-QA-"+uuid.uuid4().hex[:12].upper()
    edited=name+"-EDIT"
    results=[]
    detail=None
    owner=name
    submit_attempted=False
    trashed=False
    controls=flow["controls"]
    detail_re=re.compile(re.escape(tenant)+flow["detail_pattern"])
    def note(test,status,observed):
        results.append({"test":test,"status":status,"observed":observed})
    def at(url):
        if not allowed(url,origin,tenant):raise Blocked("OUTSIDE_TENANT")
        if visit:visit(url)
        else:page.goto(url,wait_until="domcontentloaded",timeout=30000)
        if not allowed(page.url,origin,tenant) or urlsplit(page.url).path.rstrip("/")!=urlsplit(url).path.rstrip("/"):
            raise Blocked("UNEXPECTED_ROUTE")
        one(page,config["admin_locator"])
    def ctrl(key,root=None):return one(root or page,controls[key])
    def expect_detail():
        page.wait_for_url(lambda u:allowed(u,origin,tenant) and bool(detail_re.fullmatch(urlsplit(u).path.rstrip("/"))),timeout=15000)
        return page.url
    def status():
        return ctrl("status").inner_text().strip()
    def assert_owner(allow_title=False):
        if not detail or page.url!=detail or not allowed(page.url,origin,tenant):raise Blocked("UNVERIFIED_RECORD_ROUTE")
        if not detail_re.fullmatch(urlsplit(detail).path.rstrip("/")):raise Blocked("UNVERIFIED_RECORD_ID")
        try:
            value=ctrl("name").input_value()
        except Exception:
            if not allow_title or "title" not in controls:raise Blocked("OWNER_FIELD_NOT_VISIBLE")
            value=ctrl("title").inner_text().strip()
        if value!=owner or not owner.startswith("RAAYTI-QA-"):raise Blocked("RECORD_OWNERSHIP_MISMATCH")
    def delete_owned():
        nonlocal trashed
        assert_owner()
        if "delete_menu" in controls:ctrl("delete_menu").click()
        ctrl("delete").click()
        dialog=ctrl("dialog")
        if owner not in dialog.inner_text():raise Blocked("DELETE_CONFIRMATION_OWNERSHIP_MISMATCH")
        ctrl("confirm",dialog).click()
        if status()!=flow["trash_status"]:raise Blocked("TRASH_NOT_VERIFIED")
        trashed=True
    def set_fields(fields):
        for f in fields:one(page,f["locator"]).fill(str(f["value"]))
    try:
        at(origin+tenant+flow["create_path"])
        ctrl("name").fill(name)
        set_fields(flow.get("create_fields",[]))
        submit_attempted=True
        ctrl("create").click()
        detail=expect_detail()
        assert_owner()
        note("create","PASS","Unique fixture and new record route verified")
        current=status()
        if current!=flow["draft_status"]:
            note("draft_status","FAIL","Unexpected status after draft save")
        else:
            note("draft_status","PASS","Draft status verified")
            at(detail);assert_owner()
            if status()!=flow["draft_status"]:note("reload","FAIL","Draft status changed after reload")
            else:
                note("reload","PASS","Name and draft status persist")
                ctrl("name").fill(edited)
                set_fields(flow.get("edit_fields",[]))
                ctrl("save").click()
                # Allow UI save acknowledgement if specified, then read a fresh document.
                if "saved" in controls:ctrl("saved")
                # Keep the previously verified route and accept only exact generated names during recovery.
                owner=edited
                at(detail);assert_owner()
                actual_ok=all(one(page,f["locator"]).input_value()==str(f["value"]) for f in flow.get("edit_fields",[]))
                note("edit_reload","PASS" if actual_ok and status()==flow["draft_status"] else "FAIL","Edited fields and draft status checked after reload")
        # Delete/restore only an exact owned fixture. Unexpected publication is cleaned without further edits.
        delete_owned()
        note("trash","PASS","Owned fixture trash state verified")
        if current==flow["draft_status"] and "restore" in controls:
            assert_owner(allow_title=True)
            ctrl("restore").click()
            if status()!=flow["draft_status"]:note("restore","FAIL","Restored state was not draft")
            else:note("restore","PASS","Draft restored")
            trashed=False
            assert_owner()
            delete_owned()
            note("cleanup","PASS","Restored fixture returned to trash")
        else:note("restore","NOT_RUN","Restore not configured or unsafe after unexpected publication")
    except Exception as exc:
        note("flow","BLOCKED",str(exc) if isinstance(exc,Blocked) else type(exc).__name__)
    finally:
        if detail and not trashed:
            try:
                at(detail)
                # A failed save may leave the original or edited name. Both are generated for this exact ID.
                actual=ctrl("name").input_value()
                if actual not in (name,edited):raise Blocked("CLEANUP_OWNER_MISMATCH")
                owner=actual
                delete_owned()
                note("cleanup","PASS","Owned fixture moved to trash")
            except Exception as exc:
                note("cleanup","BLOCKED",str(exc) if isinstance(exc,Blocked) else type(exc).__name__)
        elif submit_attempted and detail is None:
            note("cleanup","BLOCKED","Submission attempted but new ID not verified; inspect exact fixture name privately")
    return {"fixture":name,"detail":detail,"results":results}

def main():
    ci_guard()
    p=argparse.ArgumentParser()
    p.add_argument("--config",required=True);p.add_argument("--state",required=True);p.add_argument("--out",required=True)
    p.add_argument("--confirm-fixtures",required=True)
    args=p.parse_args()
    if args.confirm_fixtures!="STAGING_DISPOSABLE_ONLY":raise SystemExit("EXPLICIT_FIXTURE_APPROVAL_REQUIRED")
    config=json.loads(Path(args.config).read_text(encoding="utf-8"))
    origin,tenant,_=validate(config)
    if not config.get("staging_only") or not Path(args.state).is_file():raise SystemExit("STAGING_OR_AUTH_MISSING")
    if Path(args.out).exists():raise SystemExit("OUTPUT_EXISTS")
    reports=[]
    with sync_playwright() as pw:
        with pw.chromium.launch() as b:
            ctx=b.new_context(storage_state=args.state,accept_downloads=False,service_workers="block",viewport={"width":1366,"height":768})
            page=ctx.new_page()
            def guard(route):
                if route.request.is_navigation_request() and not allowed(route.request.url,origin,tenant):route.abort()
                else:route.continue_()
            ctx.route("**/*",guard)
            for flow in config.get("flows",[]):
                reports.append({"module":flow["id"],**run_flow(page,config,flow)})
                # Do not continue writing after cleanup failure.
                if any(r["test"]=="cleanup" and r["status"]=="BLOCKED" for r in reports[-1]["results"]):break
            ctx.close()
    data={"flows":reports,"verdict":"INCOMPLETE_UNVERIFIED_REMAINING_MODULES"}
    with Path(args.out).open("x",encoding="utf-8") as f:json.dump(data,f,ensure_ascii=False,indent=2)
    print(json.dumps({"flows_executed":len(reports),"failures":sum(r["status"]=="FAIL" for f in reports for r in f["results"]),"blocked":sum(r["status"]=="BLOCKED" for f in reports for r in f["results"])}))
    return 1 if not reports or any(r["status"] in ("FAIL","BLOCKED") for f in reports for r in f["results"]) else 0

if __name__=="__main__":raise SystemExit(main())
