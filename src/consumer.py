"""Independent consumer-confidence source (Fedesarrollo EOC).

Fail closed on discovery, parsing or validation failures. A failure of this
complementary source must not stop publication of validated DANE data.
"""
import hashlib
import json
import re
import tempfile
import unicodedata
from pathlib import Path
from html.parser import HTMLParser
from io import BytesIO
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen
from pypdf import PdfReader

SOURCE = "https://www.fedesarrollo.org.co/series/encuesta-opinion-del-consumidor"
HOST = "www.fedesarrollo.org.co"
PDF_HOST = "repository.fedesarrollo.org.co"
MONTHS = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
SHORT = "ene feb mar abr may jun jul ago sep oct nov dic".split()
SLUG = re.compile(r"/publicaciones/encuesta-de-opinion-del-consumidor-resultados-("+"|".join(MONTHS)+r")-de-(20\d{2})/?$")
PDF_PATH = re.compile(r"/server/api/core/bitstreams/[a-f0-9-]{36}/content$")
ROW = re.compile(r"^([a-z]{3})-(\d{2})[ \t]+([+-]?\d+,\d)[ \t]+([+-]?\d+,\d)[ \t]+([+-]?\d+,\d)[ \t]*$",re.M)
OUTPUT = Path("data/processed/consumer_confidence.json")

def normalize(s):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD",s.lower()) if not unicodedata.combining(c)).split())

class Page(HTMLParser):
    def __init__(self, base):
        super().__init__(); self.base=base; self.links=[]; self.text=[]; self.href=None; self.label=[]; self.skip=0
    def handle_starttag(self,tag,attrs):
        if tag in ("script","style"): self.skip+=1
        if tag=="a":
            self.href=urljoin(self.base,dict(attrs).get("href","")); self.label=[]
    def handle_data(self,data):
        if not self.skip:
            self.text.append(data)
            if self.href: self.label.append(data)
    def handle_endtag(self,tag):
        if tag in ("script","style") and self.skip: self.skip-=1
        if tag=="a" and self.href:
            self.links.append((self.href," ".join(self.label)));self.href=None
def page(url, html):
    p=Page(url);p.feed(html);return p
def allowed(url,host):
    u=urlparse(url)
    return u.scheme=="https" and u.hostname==host and u.port in (None,443) and not u.username and not u.password

def get(url,host,cap):
    if not allowed(url,host): raise ValueError("Unexpected source URL")
    with urlopen(Request(url,headers={"User-Agent":"Mozilla/5.0"}),timeout=30) as r:
        if not allowed(r.geturl(),host): raise ValueError("Unexpected redirect")
        data=r.read(cap+1)
        if len(data)>cap: raise ValueError("Source body exceeds size limit")
        return data

def discover(html):
    issues={}
    for url,_ in page(SOURCE,html).links:
        if not allowed(url,HOST): continue
        m=SLUG.fullmatch(urlparse(url).path)
        if m:
            key=f"{m[2]}-{MONTHS.index(m[1])+1:02d}"
            if key in issues and issues[key]!=url: raise ValueError("Ambiguous publication")
            issues[key]=url
    if not issues: raise ValueError("No dated EOC publications found")
    latest=max(issues)
    return latest,issues[latest]

def issue(period,url,html):
    p=page(url,html)
    candidates={h for h,label in p.links if allowed(h,PDF_HOST) and PDF_PATH.fullmatch(urlparse(h).path) and "historico" in normalize(label)}
    if len(candidates)!=1: raise ValueError("Historical annex unavailable or ambiguous")
    y,m=period.split("-")
    # Compare the PDF with the independent headline on the publication page.
    summary=normalize(" ".join(p.text))
    key=MONTHS[int(m)-1]+" de "+y
    balances=set()
    for match in re.finditer(r"en "+key+r"[, ]+el indice de confianza del consumidor \(icc\)[^.]{0,100}?balance de[l]?\s*([+-]?\d+[,.]\d)\s*%",summary):
        balances.add(float(match[1].replace(",",".")))
    if len(balances)!=1: raise ValueError("Published ICC headline unavailable or ambiguous")
    return next(iter(candidates)),next(iter(balances))

def parse_pdf(data,period,headline):
    if not data.startswith(b"%PDF-"): raise ValueError("Invalid PDF")
    reader=PdfReader(BytesIO(data))
    if not 1 <= len(reader.pages) <= 20: raise ValueError("Unexpected annex length")
    texts=[p.extract_text() or "" for p in reader.pages]
    if any("indice de confianza del consumidor agregado y por componentes" not in normalize(t) for t in texts):
        raise ValueError("Unexpected annex title")
    text="\n".join(texts)
    if any(x not in normalize(text) for x in ("(icc)","(iec)","(ice)")):
        raise ValueError("Missing expected component headers")
    rows=[]
    for mon,y,a,b,c in ROW.findall(text):
        if mon not in SHORT: raise ValueError("Unknown month")
        year=2000+int(y)
        month=f"{year:04d}-{SHORT.index(mon)+1:02d}"
        icc,iec,ice=[float(x.replace(",",".")) for x in (a,b,c)]
        rows.append({"period":month,"icc":icc,"iec":iec,"ice":ice})
    validate_rows(rows,period)
    if abs(rows[-1]["icc"]-headline)>0.05: raise ValueError("Official headline mismatch")
    return rows

def validate_rows(rows,period):
    if not rows or rows[0]["period"]!="2001-11" or rows[-1]["period"]!=period: raise ValueError("Unexpected coverage")
    for i,row in enumerate(rows):
        year,month=divmod(2001*12+10+i,12)
        if row["period"]!=f"{year:04d}-{month+1:02d}": raise ValueError("Missing, duplicated or out-of-order period")
        vals=[row[k] for k in ("icc","iec","ice")]
        if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not -100<=v<=100 for v in vals):
            raise ValueError("Invalid balance")
        # ICC = 60% IEC + 40% ICE; allow independent rounding to one decimal.
        if abs(vals[0]-(.6*vals[1]+.4*vals[2]))>.101: raise ValueError("Component identity mismatch")

def load(path=OUTPUT):
    if not path.exists(): return {"schema":1,"status":"unavailable"}
    record=json.loads(path.read_text(encoding="utf-8"))
    if record.get("schema")!=1 or record.get("status") not in ("validated","retained","unavailable"):
        raise ValueError("Invalid consumer artifact")
    if record["status"]!="unavailable":
        if not allowed(record["source"],HOST) or not allowed(record["annex"],PDF_HOST):
            raise ValueError("Invalid source metadata")
        validate_rows(record["history"],record["period"])
        if len(record["history"])!=record["observations"]: raise ValueError("Consumer artifact count mismatch")
    return record

def write(record,path=OUTPUT):
    path.parent.mkdir(parents=True,exist_ok=True)
    data=json.dumps(record,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n"
    if path.exists() and path.read_text(encoding="utf-8")==data: return
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",dir=path.parent,delete=False,suffix=".tmp") as f:
        f.write(data); name=f.name
    Path(name).replace(path)

def fetch():
    latest,url=discover(get(SOURCE,HOST,3_000_000).decode("utf-8"))
    pdf_url,headline=issue(latest,url,get(url,HOST,3_000_000).decode("utf-8"))
    pdf=get(pdf_url,PDF_HOST,4_000_000)
    rows=parse_pdf(pdf,latest,headline)
    return {"schema":1,"status":"validated","period":latest,"source":url,"annex":pdf_url,
            "sha256":hashlib.sha256(pdf).hexdigest(),"observations":len(rows),"history":rows}

def refresh(path=OUTPUT,fetcher=fetch):
    try: previous=load(path)
    except (ValueError,KeyError,TypeError,OSError):
        previous={"schema":1,"status":"unavailable"}
    try:
        record=fetcher()
        validate_rows(record["history"],record["period"])
        if record.get("observations")!=len(record["history"]): raise ValueError("Consumer count mismatch")
        if previous.get("period","")>record["period"]: raise ValueError("Source period regressed")
        write(record,path)
        print(f"Consumer confidence validated: {record['period']} | {record['observations']} months")
        return record
    except Exception as error:
        # Keep the failure visible in logs and report; no downgrade of DANE.
        record={**previous,"status":"retained" if previous.get("period") else "unavailable"}
        write(record,path)
        print(f"WARNING: consumer source {record['status']}: {type(error).__name__}: {error}")
        return record

if __name__=="__main__":
    refresh()
