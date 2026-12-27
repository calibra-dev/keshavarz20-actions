"""Strict coverage accounting. A plan is not executed evidence."""
import json
from collections import Counter
from pathlib import Path
import argparse

PLAN = Path(__file__).with_name("admin_matrix.json")
STATUSES = {"PASS","FAIL","BLOCKED","NOT_RUN","NOT_APPLICABLE"}

def load_plan(path=PLAN):
    data=json.loads(Path(path).read_text(encoding="utf-8"))
    modules=data["modules"]
    if not modules: raise ValueError("Empty plan")
    ids=set()
    module_ids=set()
    for mod in modules:
        if mod["id"] in module_ids or not mod["cases"]:raise ValueError("Duplicate or empty module")
        module_ids.add(mod["id"])
        for c in mod["cases"]:
            if c["id"] in ids or c["mode"] not in data["modes"] or not c["expected"].strip():raise ValueError("Invalid case")
            ids.add(c["id"])
    return modules

def summarize(modules, evidence):
    known={c["id"] for m in modules for c in m["cases"]}
    records={}
    for row in evidence:
        cid=row["id"]
        if cid not in known or cid in records or row["status"] not in STATUSES:raise ValueError("Unknown/duplicate case or status")
        if row["status"] in {"PASS","FAIL"} and not all(isinstance(row.get(k),str) and row[k].strip() for k in ("observed","method","evidence_ref","target","observed_at")):raise ValueError("Executed result requires evidence fields")
        if row["status"] in {"BLOCKED","NOT_APPLICABLE"} and not str(row.get("reason","")).strip():raise ValueError("Reason required")
        records[cid]=row
    result=[]
    totals=Counter({s:0 for s in STATUSES})
    for m in modules:
        counts=Counter(records.get(c["id"],{"status":"NOT_RUN"})["status"] for c in m["cases"])
        totals.update(counts)
        result.append({"id":m["id"],"name":m["name"],"total":len(m["cases"]),"statuses":dict(counts)})
    # Even fully entered evidence is a record for review, not independently verified.
    status="INCOMPLETE"
    if totals["FAIL"]:status="KNOWN_FAILURES"
    elif not totals["BLOCKED"] and not totals["NOT_RUN"]:status="EVIDENCE_REVIEW_REQUIRED"
    return {"verdict":status,"modules":result,"totals":dict(totals),"planned_cases":len(known),"executed_cases":totals["PASS"]+totals["FAIL"]}

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--evidence",help="Private JSON array. Never commit or print raw evidence.")
    args=p.parse_args()
    if args.evidence:
        import os
        if os.environ.get("GITHUB_ACTIONS")=="true":raise SystemExit("Private evidence not permitted in public CI")
    records=json.loads(Path(args.evidence).read_text(encoding="utf-8")) if args.evidence else []
    print(json.dumps(summarize(load_plan(),records),indent=2))
if __name__=="__main__":main()
