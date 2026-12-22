# /// script
# requires-python = ">=3.12"
# dependencies = ["reportlab==4.4.10", "fonttools==4.69.1", "brotli==1.2.0", "svglib==1.5.1"]
# ///
"""Export the very same print SVG as a linked vector PDF. Run after the offline build."""

from base64 import b64decode
from io import BytesIO
from pathlib import Path
from re import findall
from xml.etree import ElementTree as ET

from fontTools.ttLib import TTFont as WebFont  # type: ignore[import-not-found]
from reportlab.graphics import renderPDF  # type: ignore[import-untyped]
from reportlab.lib.colors import HexColor  # type: ignore[import-untyped]
from reportlab.pdfbase import pdfmetrics  # type: ignore[import-untyped]
from reportlab.pdfbase.ttfonts import TTFont  # type: ignore[import-untyped]
from reportlab.pdfgen.canvas import Canvas  # type: ignore[import-untyped]
from svglib.svglib import svg2rlg  # type: ignore[import-not-found]

BASE = Path(__file__).resolve().parents[1] / "docs"
FONTS = BASE.parent / "web" / "fonts"
FACES = {"b": "Helvetica-Bold", "r": "Helvetica", "s": "Times-Roman"}


for weight in (400, 700):
    pdfmetrics.registerFont(TTFont(f"OpenSans-{weight}", str(FONTS / f"OpenSans-{weight}.ttf")))

# Reuse the screen fonts. ReportLab needs the underlying TrueType outlines.
for style in ("regular", "italic"):
    font = WebFont(FONTS / f"SourceSerif4-{style}.woff2", recalcTimestamp=False)
    font.flavor = None
    buffer = BytesIO()
    font.save(buffer)
    buffer.seek(0)
    FACES[style] = "SourceSerif4-" + style
    pdfmetrics.registerFont(TTFont(FACES[style], buffer))


def convert(c: Canvas, root: ET.Element, url: str = "") -> None:
    for e in root:
        tag = e.tag.split("}")[-1]
        a = e.attrib
        if tag == "a":
            convert(c, e, a["href"])
            continue
        if tag == "image":
            # The cover uses the same vector engraving as the standalone HTML.
            data = a["href"].removeprefix("data:image/svg+xml;base64,")
            drawing = svg2rlg(BytesIO(b64decode(data, validate=True)))
            c.saveState()
            c.translate(float(a["x"]), 792 - float(a["y"]) - float(a["height"]))
            c.scale(float(a["width"]) / drawing.width, float(a["height"]) / drawing.height)
            renderPDF.draw(drawing, c, 0, 0)
            c.restoreState()
            continue
        if tag == "line":
            c.setStrokeColor(HexColor(a["stroke"]))
            c.setLineWidth(float(a["stroke-width"]))
            c.setDash([float(v) for v in a.get("stroke-dasharray", "").split()])
            c.line(float(a["x1"]), 792 - float(a["y1"]), float(a["x2"]), 792 - float(a["y2"]))
            continue
        c.setFillColor(HexColor(a["fill"]))
        if tag == "circle":
            c.circle(float(a["cx"]), 792 - float(a["cy"]), float(a["r"]), stroke=0, fill=1)
            continue
        x, y = float(a["x"]), 792 - float(a["y"])
        if tag == "rect":
            height = float(a["height"])
            c.rect(x, y - height, float(a["width"]), height, stroke=0, fill=1)
        elif tag == "text":
            s = e.text or ""
            size = float(a["font-size"])
            face = FACES[a["data-face"]]
            if a["font-family"].startswith("Open Sans"):
                face = "OpenSans-" + a["font-weight"]
            c.setFont(face, size)
            width = c.stringWidth(s, face, size)
            x -= width * {"end": 1, "start": 0, "middle": 0.5}[a["text-anchor"]]
            if x + width > 572 or x < 39:
                raise ValueError(f"Review bounds: {x:.1f} to {x + width:.1f}, {s}")
            c.drawString(x, y, s)
            if url:
                c.linkURL(url, (x, y - 2, x + width, y + size), relative=0, thickness=0)
        else:
            raise ValueError(tag)


def export(filename: str, paper: str, title: str) -> None:
    markup = (BASE / filename).read_text()
    pages = findall(r'(?s)<svg class="sheet".*?</svg>', markup)
    if not pages:
        raise ValueError(f"Missing print sheets in {filename}")
    pdf = Canvas(str(BASE / paper), pagesize=(612, 792), invariant=1, pageCompression=1)
    pdf.setTitle(title)
    pdf.setAuthor("")
    pdf.setSubject("Original work dedicated under CC0 1.0. Third-party terms apply.")
    for i, svg in enumerate(pages):
        page = ET.fromstring(svg)
        if not any(
            (t.text or "").endswith(f"•      {i + 1} / {len(pages)}")
            for t in page.findall("{*}text")
        ):
            raise ValueError(f"Incorrect page number on sheet {i + 1} of {filename}")
        pdf.bookmarkPage(f"p{i}")
        pdf.addOutlineEntry(page.attrib["aria-label"], f"p{i}")
        pdf.setLineCap(1)
        convert(pdf, page)
        pdf.showPage()
    pdf.save()


if __name__ == "__main__":
    export(
        "index.html",
        "summary.pdf",
        "Is UNC falling behind on its teaching mission? | UNC enrollment executive summary",
    )
    export(
        "report.html",
        "brief.pdf",
        "Has Carolina fallen behind? Was enrolling 5% of high school graduates the “historic norm”? Or is there more to the story?",
    )
    export(
        "ninth-grade.html",
        "ninth-grade.pdf",
        "Has Carolina fallen behind? The ninth-grade comparison",
    )
