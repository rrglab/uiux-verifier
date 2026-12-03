"""Non-executing syntax preflight for classic and module inline JavaScript."""
from html.parser import HTMLParser
from pathlib import Path
import shutil
import subprocess

class Scripts(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False);self.active=None;self.scripts=[]
    def handle_starttag(self,tag,attrs):
        if tag!="script":return
        attrs=dict(attrs);kind=(attrs.get("type") or "").strip().lower()
        if "src" not in attrs and kind in ("","module","text/javascript","application/javascript","text/ecmascript","application/ecmascript"):
            self.active=[self.getpos()[0],kind=="module",""]
    def handle_data(self,data):
        if self.active is not None:self.active[2]+=data
    def handle_endtag(self,tag):
        if tag=="script" and self.active is not None:
            self.scripts.append(self.active);self.active=None

def syntax_preflight(candidate):
    node=shutil.which("node")
    if not node:return {"status":"SKIPPED_NODE_UNAVAILABLE","checked":0,"errors":[]}
    errors=[];checked=0
    for path in sorted(Path(candidate).rglob("*.html")):
        parser=Scripts();parser.feed(path.read_text(encoding="utf-8"));parser.close()
        for line,module,script in parser.scripts:
            checked+=1
            try:
                result=subprocess.run([node,"--check","--input-type="+("module" if module else "commonjs")],
                                      input="\n"*(line-1)+script,text=True,capture_output=True,timeout=8)
            except subprocess.TimeoutExpired:
                return {"status":"VERIFIER_TIMEOUT","checked":checked,"errors":errors}
            if result.returncode:
                errors.append({"file":str(path.relative_to(candidate)),"script_start_line":line,"diagnostic":result.stderr[:1800]})
    return {"status":"FAIL" if errors else "PASS","checked":checked,"errors":errors}
