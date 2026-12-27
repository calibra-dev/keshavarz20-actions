import os
import unittest
from itertools import product
from playwright.sync_api import sync_playwright
from deep_probe import measure,scroll_samples,pairwise,pair_keys,FACTORS,VIEWPORTS

class DeepProbeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.p=sync_playwright().start()
        name=os.environ.get("RAAYTI_BROWSER","chromium")
        opts={"headless":True}
        if name=="chromium" and os.environ.get("SYSTEM_CHROMIUM")=="1":opts["executable_path"]="/usr/bin/chromium"
        cls.b=getattr(cls.p,name).launch(**opts)
    @classmethod
    def tearDownClass(cls):
        cls.b.close();cls.p.stop()
    def setUp(self):
        self.page=self.b.new_page(viewport={"width":390,"height":844})
    def tearDown(self):
        self.page.close()
    def run_html(self,html,options=None):
        self.page.set_content("<!doctype html><html dir=rtl><head><style>body{margin:0}*{box-sizing:border-box}button{font-size:16px}</style></head><body>"+html+"</body></html>")
        return measure(self.page,options)
    def codes(self,html,options=None):
        return {r["code"] for r in self.run_html(html,options)["issues"]}
    def test_map_back_chip_overlap(self):
        h='<div style="position:relative;height:100px"><button style="position:absolute;left:50px;top:10px;width:180px;height:40px">Back to national map</button><button style="position:absolute;left:30px;top:10px;width:90px;height:40px;z-index:3">Province</button></div>'
        result=self.run_html(h)
        c={x["code"] for x in result["issues"]}
        self.assertIn("PEER_CONTROL_OVERLAP_CANDIDATE",c)
        self.assertIn("CONTROL_HIT_AREA_OBSCURED",c)
        self.assertTrue(any(x.get("blocked_samples")==3 and x.get("total_samples")==9 for x in result["issues"] if x["code"]=="CONTROL_HIT_AREA_OBSCURED"),result)
    def test_map_back_chip_fixed(self):
        h='<div style="display:flex;gap:8px;flex-wrap:wrap"><button style="width:170px;height:44px">Back to map</button><button style="width:90px;height:44px">Province</button></div>'
        c=self.codes(h)
        self.assertNotIn("PEER_CONTROL_OVERLAP_CANDIDATE",c)
        self.assertNotIn("CONTROL_HIT_AREA_OBSCURED",c)
    def test_control_text_clipping(self):
        h='<button style="width:75px;height:44px;white-space:nowrap;overflow:hidden">Long navigation control label</button>'
        self.assertIn("CONTROL_TEXT_CLIPPED_CANDIDATE",self.codes(h))
    def test_map_label_toolbar_and_tiny_label(self):
        h='<div data-qa-map style="position:relative;width:350px;height:250px"><svg width="350" height="250"><text x="15" y="24" font-size="7">County</text></svg><div data-qa-map-control style="position:absolute;left:0;top:0;width:100px;height:44px;background:white">Zoom</div></div>'
        c=self.codes(h)
        self.assertIn("MAP_LABEL_TOOLBAR_OVERLAP",c)
        self.assertIn("MAP_LABEL_READABILITY_CANDIDATE",c)
    def test_drag_stale_and_active(self):
        overlay='<div data-qa-drag-overlay style="position:fixed;top:5px;left:5px;width:160px;height:40px">Drag preview</div>'
        self.assertIn("DRAG_OVERLAY_WITHOUT_ACTIVE_STATE",self.codes(overlay))
        self.assertNotIn("DRAG_OVERLAY_WITHOUT_ACTIVE_STATE",self.codes('<div data-qa-drag-active=true>Moving</div>'+overlay))
    def test_zero_delta_must_be_neutral(self):
        self.assertIn("TREND_DIRECTION_MISMATCH",self.codes('<div data-qa-delta="0" data-qa-trend="up">0%</div>'))
        self.assertNotIn("TREND_DIRECTION_MISMATCH",self.codes('<div data-qa-delta="0" data-qa-trend="neutral">0%</div>'))
    def test_target_size_is_control_not_icon(self):
        h='<button style="width:44px;height:44px"><svg width="16" height="16"></svg></button>'
        c=self.codes(h,{"touch":True})
        self.assertNotIn("TARGET_24_CANDIDATE",c)
        self.assertNotIn("TOUCH_44_DESIGN_CANDIDATE",c)
        self.assertIn("TARGET_24_CANDIDATE",self.codes('<button style="width:20px;height:20px">X</button>'))
    def test_sticky_occlusion_focus(self):
        self.run_html('<button id="focus" style="position:absolute;top:0;left:0;width:80px;height:40px">Focus</button><div style="position:fixed;top:0;left:0;width:100px;height:50px;z-index:10;background:white">Overlay</div>')
        self.page.locator("#focus").focus()
        c={r["code"] for r in measure(self.page)["issues"]}
        self.assertIn("FOCUSED_CONTROL_OBSCURED_CANDIDATE",c)
    def test_scroll_sampling_finds_below_fold(self):
        self.run_html('<div style="height:1500px"></div><div style="position:relative;height:200px"><button style="position:absolute;left:0;top:0;width:100px;height:44px">A</button><button style="position:absolute;left:25px;top:0;width:100px;height:44px">B</button></div>')
        report=scroll_samples(self.page,max_samples=8)
        self.assertTrue(any(r["code"]=="PEER_CONTROL_OVERLAP_CANDIDATE" for s in report["samples"] for r in s["issues"]))
        self.assertEqual(self.page.evaluate("scrollY"),0)
    def test_pairwise_coverage(self):
        names=list(FACTORS)
        expected=set().union(*(pair_keys(r) for r in product(*(FACTORS[k] for k in names))))
        rows=pairwise(FACTORS)
        actual=set().union(*(pair_keys(tuple(r[k] for k in names)) for r in rows))
        self.assertEqual(actual,expected)
        self.assertLess(len(rows),len(list(product(*(FACTORS[k] for k in names)))))
    def test_every_viewport(self):
        self.assertEqual(len(VIEWPORTS),15)
        for w,h in VIEWPORTS:
            with self.subTest(width=w):
                self.page.set_viewport_size({"width":w,"height":h})
                r=self.run_html('<button style="width:44px;height:44px">OK</button>')
                self.assertEqual(r["controls_measured"],1)
                self.assertEqual(r["scroll"]["viewport_height"],h)

if __name__=="__main__":unittest.main()
