"""Local static review transport with bounded, single byte ranges for media.

Owned review artifacts only; loopback server is constructed by the caller.
ADAPTER_PATH: the same transport can serve an operator's local review assets.
"""
import re
from pathlib import Path
from http.server import SimpleHTTPRequestHandler

RANGE = re.compile(r"bytes=(\d*)-(\d*)\Z")

class StaticReviewHandler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass

    def send_head(self):
        self._remaining = None
        root = Path(self.directory).resolve()
        path = Path(self.translate_path(self.path)).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            self.send_error(404)
            return None
        try:
            handle = path.open("rb")
            size = path.stat().st_size
        except OSError:
            self.send_error(404)
            return None
        start, end = 0, size-1
        requested = self.headers.get("Range")
        if requested is not None:
            m = RANGE.fullmatch(requested)
            try:
                if not m or not size or not any(m.groups()):
                    raise ValueError
                a,b=m.groups()
                if a:
                    start=int(a);end=min(int(b),size-1) if b else size-1
                else:
                    suffix=int(b)
                    if suffix<=0: raise ValueError
                    start=max(0,size-suffix)
                if not 0<=start<=end<size: raise ValueError
            except ValueError:
                handle.close()
                self.send_response(416)
                self.send_header("Content-Range",f"bytes */{size}")
                self.send_header("Content-Length","0")
                self.end_headers()
                return None
        count=end-start+1 if size else 0
        self.send_response(206 if requested is not None else 200)
        self.send_header("Content-Type",self.guess_type(str(path)))
        self.send_header("Accept-Ranges","bytes")
        self.send_header("Content-Length",str(count))
        if requested is not None:
            self.send_header("Content-Range",f"bytes {start}-{end}/{size}")
        self.end_headers()
        handle.seek(start)
        self._remaining=count
        return handle

    def copyfile(self,source,outputfile):
        remaining=self._remaining
        while remaining:
            chunk=source.read(min(65536,remaining))
            if not chunk: break
            outputfile.write(chunk)
            remaining-=len(chunk)
