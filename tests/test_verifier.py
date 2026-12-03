import tempfile
import unittest
from pathlib import Path
from uiux_verify import verify, reference, validate
from uiux_verify.preflight import syntax_preflight
import shutil

BRIEF={"product":"Test","audience":"Operator","outcome":"Complete review","checks":[
    {"kind":"click_visible","selector":"#review","expect":"#done"},
    {"kind":"keyboard_visible","selector":"#review","key":"Enter","expect":"#done"}]}

class VerifyTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.candidate = self.root / "candidate"
        self.candidate.mkdir()
        reference(BRIEF,self.candidate)

    def test_requires_interaction_and_valid_check(self):
        for checks in [[{"kind":"visible","selector":"h1"}],[None],
                       [{"kind":"click_visible","selector":"button","expect":""}]]:
            with self.assertRaises(ValueError):
                validate({**BRIEF,"checks":checks})

    def test_reject_symlink(self):
        (self.candidate/"outside").symlink_to("/etc/passwd")
        with self.assertRaises(ValueError):
            verify(BRIEF,self.candidate,self.root/"out")

    def test_reject_output_inside_candidate(self):
        with self.assertRaises(ValueError):
            verify(BRIEF,self.candidate,self.candidate/"out")

    @unittest.skipUnless(shutil.which("node"),"Node unavailable")
    def test_inline_syntax_error(self):
        path = self.candidate/"index.html"
        path.write_text("<script>const = ;</script>")
        self.assertEqual(syntax_preflight(self.candidate)["status"],"FAIL")
        self.assertFalse(verify(BRIEF,self.candidate,self.root/"syntax")["passed"])

    def test_real_browser_positive_and_negative(self):
        good = verify(BRIEF,self.candidate,self.root/"good")
        self.assertTrue(good["passed"])
        self.assertEqual(len(good["viewports"]),3)
        for v in good["viewports"]:
            self.assertTrue((self.root/"good"/v["screenshot"]).stat().st_size>0)
        path = self.candidate/"index.html"
        path.write_text(path.read_text().replace(' hidden class="status"',' class="status"'))
        bad=verify(BRIEF,self.candidate,self.root/"bad")
        self.assertFalse(bad["passed"])
        self.assertTrue(all(not v["passed"] for v in bad["viewports"]))

    def test_fill_interaction(self):
        brief = {**BRIEF, "checks":[{"kind":"fill_visible","selector":"#name",
                                    "value":"example","expect":"#done"}]}
        (self.candidate/"index.html").write_text(
            '<!doctype html><html lang="en"><title>Fill</title><body>'
            '<label>Name <input id="name"></label><p hidden id="done">Ready</p>'
            '<script>document.querySelector("#name").addEventListener("input",'
            '()=>{document.querySelector("#done").hidden=false})</script></body></html>')
        receipt=verify(brief,self.candidate,self.root/"fill")
        self.assertTrue(receipt["passed"])
        self.assertTrue(all(v["checks"][0]["passed"] for v in receipt["viewports"]))

    def test_nonlocal_requests_blocked(self):
        path=self.candidate/"index.html"
        path.write_text(path.read_text().replace("</body>",
            '<script>fetch("https://example.invalid/blocked").catch(()=>{});'
            'new WebSocket("wss://example.invalid/blocked")</script></body>'))
        receipt=verify(BRIEF,self.candidate,self.root/"network")
        self.assertFalse(receipt["passed"])
        self.assertEqual(len(receipt["viewports"]),3)
        for view in receipt["viewports"]:
            self.assertIn("websocket",view["blocked_requests"])
            self.assertIn("https://example.invalid/blocked",view["blocked_requests"])
