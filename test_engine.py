import os
import unittest
from playwright.sync_api import sync_playwright
from engine import allowed, validate, scan, VIEWPORTS, audit

ORIGIN="https://example.invalid"
TENANT="/test-tenant"
CONFIG={"origin":ORIGIN,"tenant":TENANT,"routes":["/dashboard"],"admin_selector":"#admin","expected_direction":"rtl"}

class EngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=sync_playwright().start()
        opts={"headless":True}
        if os.environ.get("SYSTEM_CHROMIUM")=="1":opts["executable_path"]="/usr/bin/chromium"
        cls.browser=getattr(cls.p,os.environ.get("RAAYTI_BROWSER","chromium")).launch(**opts)
    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls.p.stop()
    def setUp(self):
        self.page=self.browser.new_page(viewport={"width":390,"height":844})
    def tearDown(self):
        self.page.close()
    def codes(self,html):
        self.page.set_content(html)
        return {i["code"] for i in scan(self.page)["issues"]}
    def test_scope(self):
        self.assertTrue(allowed(ORIGIN+TENANT+"/products",ORIGIN,TENANT))
        for bad in ["https://other.invalid/test-tenant/products",ORIGIN+"/another",ORIGIN+TENANT+"-other/x",ORIGIN+TENANT+"/%2e%2e/x",ORIGIN+TENANT+"/../x"]:
            self.assertFalse(allowed(bad,ORIGIN,TENANT))
    def test_invalid_config(self):
        with self.assertRaises(ValueError):validate(dict(CONFIG,routes=["//other.invalid"]))
    def test_fifteen_viewports(self):
        self.assertEqual(len(VIEWPORTS),15)
        for width,height in VIEWPORTS:
            self.page.set_viewport_size({"width":width,"height":height})
            self.page.set_content("<html dir=rtl><body>fixture</body></html>")
            result=scan(self.page)
            self.assertEqual((result["width"],result["height"]),(width,height))
    def test_icon_size(self):
        icons="".join(f'<button aria-label="action" style="width:40px;height:40px"><svg width="{size}" height="{size}"><path d="M0 0 L10 10" stroke="black"/></svg></button>' for size in [16,16,16,24])
        self.assertIn("ICON_SIZE_OR_STROKE_CANDIDATE",self.codes("<html dir=rtl><nav>"+icons+"</nav></html>"))
    def test_icon_stroke(self):
        icons="".join(f'<button aria-label="action"><svg width="16" height="16"><path d="M0 0 L10 10" stroke="black" stroke-width="{s}"/></svg></button>' for s in [1,1,1,3])
        self.assertIn("ICON_SIZE_OR_STROKE_CANDIDATE",self.codes("<html dir=rtl><nav>"+icons+"</nav></html>"))
    def test_overflow(self):
        self.assertIn("PAGE_HORIZONTAL_OVERFLOW",self.codes('<html dir=rtl><div style="width:900px">wide</div></html>'))
    def test_accessible_name(self):
        self.assertIn("POSSIBLE_MISSING_ACCESSIBLE_NAME",self.codes("<html dir=rtl><button><svg width=16 height=16></svg></button></html>"))
    def test_direction(self):
        self.assertIn("UNEXPECTED_DOCUMENT_DIRECTION",self.codes("<html dir=ltr><body>fixture</body></html>"))
    def test_uniform_icons(self):
        icons='<button aria-label="action"><svg width="16" height="16"></svg></button>'*4
        self.assertNotIn("ICON_SIZE_OR_STROKE_CANDIDATE",self.codes("<html dir=rtl><nav>"+icons+"</nav></html>"))
    def test_live_ci_guard(self):
        old=os.environ.get("GITHUB_ACTIONS")
        os.environ["GITHUB_ACTIONS"]="true"
        try:
            with self.assertRaisesRegex(RuntimeError,"LIVE_AUDIT_DISABLED"):audit(CONFIG,"missing","chromium")
        finally:
            if old is None:os.environ.pop("GITHUB_ACTIONS",None)
            else:os.environ["GITHUB_ACTIONS"]=old

if __name__=="__main__":unittest.main(verbosity=2)
