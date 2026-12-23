from urllib.request import Request, urlopen
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse
from pathlib import Path
from zipfile import is_zipfile

URL = (
    "https://www.dane.gov.co/index.php/"
    "estadisticas-por-tema/comercio-interno/"
    "encuesta-mensual-de-comercio-emc"
)

TARGETS = {
    "comercio_minorista": "anex-emc-comerciominorista-",
    "series_historicas": "anex-emc-seriesindiceempalmados-"
}

HEADERS = {"User-Agent": "Mozilla/5.0"}

OUTPUT_DIR = Path("data/raw")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


class ExcelLinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            href = dict(attrs).get("href", "")

            if href.lower().split("?")[0].endswith(".xlsx"):
                self.links.append(urljoin(URL, href))


# Consultar la página oficial
request = Request(URL, headers=HEADERS)

with urlopen(request, timeout=30) as response:
    html = response.read().decode("utf-8", errors="replace")

parser = ExcelLinkParser()
parser.feed(html)

links = sorted(set(parser.links))

# Identificar y descargar los archivos objetivo
for name, pattern in TARGETS.items():

    matches = [
        link for link in links
        if Path(urlparse(link).path).name.lower().startswith(pattern)
    ]

    if len(matches) != 1:
        raise RuntimeError(
            f"{name}: se esperaba un enlace y se encontraron "
            f"{len(matches)}."
        )

    link = matches[0]
    filename = Path(urlparse(link).path).name
    destination = OUTPUT_DIR / filename
    temporary = destination.with_suffix(".tmp")

    print(f"\nDescargando: {filename}")

    request = Request(link, headers=HEADERS)

    with urlopen(request, timeout=60) as response:
        temporary.write_bytes(response.read())

    # Validación básica del formato Excel
    if not is_zipfile(temporary):
        temporary.unlink()
        raise ValueError(f"Archivo inválido: {filename}")

    temporary.replace(destination)

    print(f"Guardado en: {destination}")
    print(f"Tamaño: {destination.stat().st_size:,} bytes")
    print("Validación básica: OK")

print("\nDescarga completada correctamente.")