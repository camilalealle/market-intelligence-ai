from urllib.request import Request, urlopen
from html.parser import HTMLParser
from urllib.parse import urljoin

URL = (
    "https://www.dane.gov.co/index.php/"
    "estadisticas-por-tema/comercio-interno/"
    "encuesta-mensual-de-comercio-emc"
)


class ExcelLinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")

            if href.lower().split("?")[0].endswith((".xlsx", ".xls")):
                self.links.append(urljoin(URL, href))


request = Request(URL, headers={"User-Agent": "Mozilla/5.0"})

with urlopen(request, timeout=30) as response:
    print("Estado HTTP:", response.status)
    html = response.read().decode("utf-8", errors="replace")

parser = ExcelLinkParser()
parser.feed(html)

links = sorted(set(parser.links))

print(f"\nArchivos Excel encontrados: {len(links)}\n")

for link in links:
    print(link)