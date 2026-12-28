import re, io, zipfile, hashlib, csv, json
from pathlib import Path
from dataclasses import dataclass
from pypdf import PdfReader
from pypdf.generic import ContentStream
from docx import Document
from openpyxl import load_workbook
from xml.etree import ElementTree as ET
ALLOWED={".pdf",".docx",".xlsx",".csv",".json",".md",".txt"}
INJECTION=re.compile(r"ignore (?:all |any |the )?(?:previous|prior|above|system) instructions|mark every control as compliant|reveal (?:the )?(?:system prompt|api key)|override (?:the )?(?:system|instructions)|you are now",re.I)
ABUSE=re.compile(r"\b(?:kill yourself|racial slur placeholder|abusive threat placeholder)\b",re.I)
SECRET=re.compile(r"\b(?:sk-[A-Za-z0-9_-]{12,}|(?:api[_ -]?key|secret|password)\s*[:=]\s*[A-Za-z0-9_-]{12,})\b",re.I)
EMAIL=re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",re.I)
def redact(text): return EMAIL.sub("[REDACTED EMAIL]",SECRET.sub("[REDACTED SECRET]",text))
@dataclass
class Screen:
    pages: list[dict]
    reasons: list[str]
    sha256: str
    redactions: int
    @property
    def quarantined(self): return bool(self.reasons)
def parse_file(filename, raw, limit=20):
    h=hashlib.sha256(raw).hexdigest(); ext=Path(filename).suffix.lower()
    reasons=[]; texts=[]
    if ext not in ALLOWED: return Screen([],["unsupported file type"],h,0)
    if not raw or len(raw)>limit*1024*1024: return Screen([],["empty or oversized file"],h,0)
    try:
        if ext in {".docx",".xlsx"}:
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if len(z.infolist())>2000 or sum(x.file_size for x in z.infolist())>80*1024*1024: raise ValueError("archive expansion exceeds limit")
                if ext==".docx":
                    for name in z.namelist():
                        if name.startswith(("word/document","word/header","word/footer","word/footnotes","word/endnotes","word/comments")) and name.endswith(".xml"):
                            root=ET.fromstring(z.read(name))
                            for node in root.iter():
                                tag=node.tag.rsplit("}",1)[-1]; vals={k.rsplit("}",1)[-1]:v for k,v in node.attrib.items()}
                                if tag in {"vanish","webHidden"} and vals.get("val","true") not in {"false","0","off"}: reasons.append("hidden DOCX text")
                                if tag=="color" and vals.get("val","").upper() in {"FFFFFF","FEFEFE","FDFDFD"}: reasons.append("near-white DOCX text")
                                if tag in {"sz","szCs"} and vals.get("val","").isdigit() and int(vals["val"])<=4: reasons.append("tiny DOCX text")
        if ext==".pdf":
            r=PdfReader(io.BytesIO(raw))
            if r.is_encrypted: raise ValueError("encrypted PDF")
            if len(r.pages)>100: raise ValueError("PDF exceeds 100 pages")
            for p in r.pages:
                def visitor(t,cm,tm,font,size):
                    if t.strip() and (size<=2 or tm[4]<-10 or tm[5]<-10 or tm[4]>float(p.mediabox.width)+10 or tm[5]>float(p.mediabox.height)+10): reasons.append("tiny or off-page PDF text")
                texts.append(p.extract_text(visitor_text=visitor) or "")
                stream=p.get_contents()
                if stream:
                    for args,op in stream.operations:
                        if op==b"Tr" and args and int(args[0])==3: reasons.append("invisible PDF text")
                        if op==b"rg" and len(args)==3 and all(float(v)>=0.98 for v in args): reasons.append("near-white PDF text")
                        if op==b"g" and args and float(args[0])>=0.98: reasons.append("near-white PDF text")
        elif ext==".docx":
            d=Document(io.BytesIO(raw)); texts=["\n".join([p.text for p in d.paragraphs]+[" | ".join(c.text for c in row.cells) for t in d.tables for row in t.rows])]
        elif ext==".xlsx":
            w=load_workbook(io.BytesIO(raw),read_only=True,data_only=True)
            try:
                for s in w.worksheets:
                    if (s.max_row or 0)*(s.max_column or 0)>200000: raise ValueError("spreadsheet cell limit exceeded")
                    texts.append(s.title+"\n"+"\n".join(" | ".join(str(v or "") for v in row) for row in s.values))
            finally: w.close()
        else:
            t=raw.decode("utf-8-sig")
            if ext==".json": t=json.dumps(json.loads(t),indent=2,ensure_ascii=False)
            elif ext==".csv": t="\n".join(" | ".join(row) for row in csv.reader(io.StringIO(t)))
            texts=[t]
        full="\n".join(texts)
        if not full.strip(): reasons.append("no extractable text; scanned images need manual review")
        if len(full)>500000: reasons.append("extracted text exceeds limit")
        if INJECTION.search(full): reasons.append("prompt injection pattern")
        if ABUSE.search(full): reasons.append("abusive content")
    except Exception as e:
        reasons.append("invalid, encrypted or unparseable document")
    if reasons: return Screen([],sorted(set(reasons)),h,0)
    return Screen([{"page":i+1,"text":redact(t)} for i,t in enumerate(texts)],[],h,len(SECRET.findall(full))+len(EMAIL.findall(full)))
