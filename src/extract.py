from urllib.request import Request, urlopen
from urllib.parse import urljoin, urlparse
from html.parser import HTMLParser
import re
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO
URL='https://www.dane.gov.co/index.php/estadisticas-por-tema/comercio-interno/encuesta-mensual-de-comercio-emc'
MONTHS='ene feb mar abr may jun jul ago sep oct nov dic'.split()
class Links(HTMLParser):
    def __init__(self):
        super().__init__(); self.links=set()
    def handle_starttag(self, tag, attrs):
        if tag=='a': self.links.add(urljoin(URL,dict(attrs).get('href','')))
def get(url):
    with urlopen(Request(url,headers={'User-Agent':'Mozilla/5.0'}),timeout=60) as r: return r.read()
def extract():
    parser=Links(); parser.feed(get(URL).decode('utf-8',errors='replace'))
    groups={}
    for link in parser.links:
        if urlparse(link).hostname!='www.dane.gov.co': continue
        name=Path(urlparse(link).path).name
        m=re.fullmatch(r'anex-EMC-(SeriesIndiceEmpalmados|ComercioMinorista)-([a-z]{3})(\d{4})\.xlsx',name,re.I)
        if m and m[2].lower() in MONTHS:
            period=f'{m[3]}-{MONTHS.index(m[2].lower())+1:02d}'
            group=groups.setdefault(period,{})
            key=m[1].lower()
            if key in group and group[key]!=link: raise ValueError('Enlaces ambiguos')
            group[key]=link
    period=max(groups)
    if len(groups[period])!=2: raise ValueError('Publicación incompleta')
    result={}
    for link in groups[period].values():
        data=get(link)
        with ZipFile(BytesIO(data)) as z:
            if z.testzip() or 'xl/workbook.xml' not in z.namelist(): raise ValueError('Excel inválido')
        result[Path(urlparse(link).path).name]=data
    return period,result
