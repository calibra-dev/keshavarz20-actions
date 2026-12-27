# RAAYTI QA — isolated QA engine branch

This is a standalone, public-safe browser QA toolkit, not the K20 production control plane. Do not merge this standalone tree into main. No target URL, account, session, customer data, authenticated output or secrets are included. Main and existing workflows remain unchanged.

## Run the public-safe self-test
Install Python 3.12, then:
```sh
python -m pip install -r requirements.txt
python -m playwright install chromium
python -m unittest -v test_engine
```
The GitHub workflow executes only synthetic, in-memory fixtures. It never connects to a store or uses repository secrets.

## Private authenticated audit
Use this source in a separate private checkout/runner, not a public GitHub Actions workflow. Supply a local JSON configuration with an HTTPS origin, an explicitly approved tenant path prefix, a route list relative to that prefix, and an authenticated Playwright storage state file captured securely from a dedicated staging test account. Do not commit that file, config, screenshots or reports. Invoke:
```sh
python engine.py --config private-config.json --state .auth/state.json --out private-evidence.json
```
A configuration example is included with a reserved example.invalid domain. The engine requires an explicit admin UI selector and rejects redirected/out-of-scope documents. It measures 7 viewports, collects CSS/DOM candidates and counts runtime errors without logging their contents. Use --browser firefox/webkit when installed. Page navigation/visual measurement does NOT verify CRUD, payments, permission boundaries, accessibility conformance or all workflows. Functional tests must be executed separately with disposable fixtures, sandbox services and explicit evidence. The original private QA bundle contains the tenant-specific route and scenario plan; it must not be uploaded to this public branch. Never run against production.
