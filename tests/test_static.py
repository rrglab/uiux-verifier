import http.client
import tempfile
import unittest
from functools import partial
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from uiux_verify.static import StaticReviewHandler

class TestStaticReview(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.content=bytes(range(100));(self.root/"clip.mp4").write_bytes(self.content)
        self.server=ThreadingHTTPServer(("127.0.0.1",0),partial(StaticReviewHandler,directory=str(self.root)))
        self.thread=Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.temp.cleanup()
    def request(self,method="GET",path="/clip.mp4",headers=None):
        c=http.client.HTTPConnection("127.0.0.1",self.server.server_port,timeout=5)
        try:
            c.request(method,path,headers=headers or {})
            r=c.getresponse();return r.status,dict(r.getheaders()),r.read()
        finally:c.close()
    def test_full_and_head(self):
        status,h,data=self.request();self.assertEqual((status,data),(200,self.content));self.assertEqual(h["Accept-Ranges"],"bytes")
        status,h,data=self.request("HEAD");self.assertEqual((status,h["Content-Length"],data),(200,"100",b""))
    def test_ranges(self):
        for spec,expected,rng in [("bytes=10-19",self.content[10:20],"bytes 10-19/100"),("bytes=95-",self.content[95:],"bytes 95-99/100"),("bytes=-4",self.content[-4:],"bytes 96-99/100")]:
            status,h,data=self.request(headers={"Range":spec});self.assertEqual((status,h["Content-Range"],data),(206,rng,expected))
    def test_invalid_ranges(self):
        for v in ("bytes=100-","bytes=50-40","bytes=-0","bytes=0-3,7-9","bytes=-"):
            status,h,data=self.request(headers={"Range":v});self.assertEqual((status,h["Content-Range"],data),(416,"bytes */100",b""))
    def test_directory_and_outside_link(self):
        (self.root/"outside").symlink_to("/etc/passwd")
        self.assertEqual(self.request(path="/outside")[0],404);self.assertEqual(self.request(path="/")[0],404)
