import json
import unittest
import os
from playwright.sync_api import sync_playwright
from lifecycle import run_flow, ci_guard, Blocked

ORIGIN="https://example.invalid"
TENANT="/test"
CONFIG={"origin":ORIGIN,"tenant":TENANT,"routes":["/products/new"],"admin_selector":"#admin","admin_locator":{"testid":"admin"}}
C=lambda name:{"role":"button","name":name}
FLOW={"id":"products","create_path":"/products/new","detail_pattern":r"/products/[0-9]+","draft_status":"Draft","trash_status":"Trashed","controls":{"name":{"label":"Name"},"create":C("Save draft"),"save":C("Save"),"status":{"testid":"status"},"delete":C("Trash"),"dialog":{"role":"dialog","name":"Confirm deletion"},"confirm":C("Confirm"),"restore":C("Restore"),"title":{"testid":"title"},"saved":{"testid":"saved"}},"create_fields":[{"locator":{"label":"Price"},"value":"100"}],"edit_fields":[{"locator":{"label":"Price"},"value":"200"}]}

def html(publish=False,wrong_owner=False):
    return """<!DOCTYPE html><html><body><main data-testid="admin"><h1>Fixture</h1><div id="app"></div></main><script>
    const publish="""+json.dumps(publish)+""", wrongOwner="""+json.dumps(wrong_owner)+""";
    const app=document.getElementById('app');
    const existing=()=>JSON.parse(localStorage.getItem('fixture')||'null');
    const put=o=>localStorage.setItem('fixture',JSON.stringify(o));
    const form=()=>'<label>Name <input id="name"></label><label>Price <input id="price"></label>';
    const btn=(text,fn)=>{const b=document.createElement('button');b.textContent=text;b.onclick=fn;app.appendChild(b);return b};
    if(location.pathname.endsWith('/new')){
       app.innerHTML=form();
       btn('Save draft',()=>{put({name:wrongOwner?'OTHER-RECORD':document.getElementById('name').value,price:document.getElementById('price').value,status:publish?'Published':'Draft'});location.href='/test/products/1'});
    }else{
       let obj=existing();
       if(obj){
          app.innerHTML='<h2 data-testid="title"></h2><p data-testid="status"></p>'+form();
          document.querySelector('[data-testid=title]').textContent=obj.name;
          document.querySelector('[data-testid=status]').textContent=obj.status;
          document.getElementById('name').value=obj.name;
          document.getElementById('price').value=obj.price;
          const st=s=>{obj.status=s;put(obj);document.querySelector('[data-testid=status]').textContent=s};
          btn('Save',()=>{obj.name=document.getElementById('name').value;obj.price=document.getElementById('price').value;put(obj);const s=document.createElement('span');s.dataset.testid='saved';s.textContent='Saved';app.appendChild(s)});
          btn('Trash',()=>{const d=document.createElement('div');d.setAttribute('role','dialog');d.setAttribute('aria-label','Confirm deletion');d.textContent=obj.name;const b=document.createElement('button');b.textContent='Confirm';b.onclick=()=>{st('Trashed');d.remove()};d.appendChild(b);app.appendChild(d)});
          btn('Restore',()=>st('Draft'));
       }
    }
    </script></body></html>"""

class LifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=sync_playwright().start()
        cls.b=getattr(cls.p,os.environ.get("RAAYTI_BROWSER","chromium")).launch()
    @classmethod
    def tearDownClass(cls):
        cls.b.close();cls.p.stop()
    def fixture(self,publish=False,wrong_owner=False):
        c=self.b.new_context()
        self.addCleanup(c.close)
        c.route(ORIGIN+"/**",lambda r:r.fulfill(status=200,content_type="text/html",body=html(publish,wrong_owner)))
        return c.new_page()
    def test_full_lifecycle(self):
        p=self.fixture()
        r=run_flow(p,CONFIG,FLOW)
        statuses={i["test"]:i["status"] for i in r["results"]}
        for k in ("create","draft_status","reload","edit_reload","trash","restore","cleanup"):self.assertEqual(statuses.get(k),"PASS",r)
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('fixture')).status"),"Trashed")
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('fixture')).price"),"200")
    def test_bad_draft_detected_and_cleaned(self):
        p=self.fixture(publish=True)
        r=run_flow(p,CONFIG,FLOW)
        self.assertIn({"test":"draft_status","status":"FAIL","observed":"Unexpected status after draft save"},r["results"])
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('fixture')).status"),"Trashed")
    def test_wrong_record_not_deleted(self):
        p=self.fixture(wrong_owner=True)
        r=run_flow(p,CONFIG,FLOW)
        self.assertTrue(any(x["status"]=="BLOCKED" for x in r["results"]))
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('fixture')).status"),"Draft")
        self.assertEqual(p.evaluate("JSON.parse(localStorage.getItem('fixture')).name"),"OTHER-RECORD")
    def test_public_ci_guard(self):
        names=("GITHUB_ACTIONS","RAAYTI_PRIVATE_CI","RAAYTI_REPOSITORY_PRIVATE")
        saved={k:os.environ.get(k) for k in names}
        try:
            os.environ["GITHUB_ACTIONS"]="true";os.environ.pop("RAAYTI_PRIVATE_CI",None);os.environ.pop("RAAYTI_REPOSITORY_PRIVATE",None)
            with self.assertRaises(Blocked):ci_guard()
        finally:
            for k,v in saved.items():
                if v is None:os.environ.pop(k,None)
                else:os.environ[k]=v

if __name__=="__main__":unittest.main()
