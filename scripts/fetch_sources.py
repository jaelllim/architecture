"""Fetch only explicitly selected public school pages; never follows login links."""
import json, re, hashlib, ssl
import certifi
from pathlib import Path
from urllib.request import Request, urlopen
from html.parser import HTMLParser
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
class Text(HTMLParser):
    def __init__(self):
        super().__init__(); self.skip=0; self.parts=[]
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"): self.skip+=1
        if tag in ("p","br","div","tr","li","h1","h2","h3"): self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in ("script", "style") and self.skip: self.skip-=1
    def handle_data(self, data):
        if not self.skip: self.parts.append(data)

def main():
    records=json.loads((ROOT/"data/sources.json").read_text())
    for record in records:
        req=Request(record["url"],headers={"User-Agent":"ERICA-Campus-Guide-coursework/0.1"})
        try:
            with urlopen(req,timeout=30,context=ssl.create_default_context(cafile=certifi.where())) as response:
                raw=response.read(); content_type=response.headers.get("Content-Type","")
        except Exception as exc:
            print(record["id"], type(exc).__name__, str(exc), flush=True)
            continue
        if "pdf" in content_type or raw.startswith(b"%PDF"):
            import io
            from pypdf import PdfReader
            text="\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(raw)).pages)
        else:
            parser=Text(); parser.feed(raw.decode("utf-8")); text="".join(parser.parts)
        lines=[re.sub(r"[ \t]+"," ",s).strip() for s in text.splitlines()]
        text="\n".join(s for s in lines if s)
        # Exclude site-wide navigation, adjacent posts and campus footers.
        if "computer.hanyang.ac.kr" in record["url"]:
            text = text.split("게시물 상세\n", 1)[1].split("\n이전글", 1)[0]
        elif record["id"] == "academic-register":
            text = text[text.index("2026학년도 2학기 휴학, 복학, 자진유급 신청 기간 안내"):].split("\n단과대학 및 부서별 문의처",1)[0]
        elif record["id"] == "academic-timeoff":
            start = re.search(r"1\.?\s*휴학 안내", text)
            if not start: raise ValueError("휴학 본문 경계를 확인할 수 없습니다")
            text = text[start.start():].split("\nERICA캠퍼스 단과대학별 연락처",1)[0]
        expected = record.get("expected_text")
        if expected and expected not in text:
            raise ValueError(f"Source mismatch: {record['id']}")
        (ROOT/"data/official"/(record["id"]+".txt")).write_text(text)
        record["retrieved_at"]=datetime.now(ZoneInfo("Asia/Seoul")).isoformat()
        record["sha256"]=hashlib.sha256(raw).hexdigest()
        print(record["id"], len(text), text[:90], flush=True)
    (ROOT/"data/sources.json").write_text(json.dumps(records,ensure_ascii=False,indent=2)+"\n")
if __name__=="__main__": main()
