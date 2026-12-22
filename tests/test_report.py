import base64
import csv
import html as html_module
import json
import re
from pathlib import Path

import pytest
from pypdf import PdfReader

from unc_enrollment.build import CHARTS, SITE, build
from unc_enrollment.publication import CC0, PUBLIC_URL, SOURCE_URL, publication_urls
from unc_enrollment.sources import RECORDS, catalog, records


def test_rebuild_matches_committed_files(tmp_path: Path) -> None:
    build(tmp_path)
    for name in [
        "index.html",
        "report.html",
        "summary.html",
        "ninth-grade.html",
        "annual.csv",
        "outlook.csv",
        "population.csv",
        "meeting.csv",
        "summary.json",
        "sources.csv",
        ".nojekyll",
    ]:
        assert (tmp_path / name).read_bytes() == (SITE / name).read_bytes(), name


def test_report_links_and_chart_gaps() -> None:
    html = (SITE / "ninth-grade.html").read_text()
    assert "script src=" not in html
    assert 'data-chart="ratios"' in html
    assert 'data-year="2023"' in html
    ids = re.findall(r' id="([^"]+)"', html)
    assert len(ids) == len(set(ids))
    assert set(re.findall(r'href="#([^"]+)"', html)) <= set(ids)
    assert all(f'id="fn{i}"' in html for i in range(1, 13))
    lines = re.findall(r'<path class="track" d="([^"]+)"', html)
    # Annual entrants are continuous. The adjusted cohort still has missing counts.
    assert lines[1].count("M") == 1 and lines[1].count("L") == 57
    assert any(line.count("M") > 1 for line in lines)
    assert "4.03%" in html and "4.49%" in html and "4.95%" not in html
    assert "4.93%" in html and "3.64%" in html
    assert "3.02%" in html and "2.92%" in html
    assert "3.08%" in html and "3.39%" in html
    assert 'id="class-size"' in html and 'id="benchmarks"' in html
    assert 'id="stack-dialog"' in html and 'id="stack-mode"' in html


def test_report_citations_and_published_links() -> None:
    page = (SITE / "ninth-grade.html").read_text()
    urls = {html_module.unescape(u) for u in re.findall(r'href="(https?://[^"]+)"', page)}
    origin = PUBLIC_URL
    sources = {s.url for s in catalog().values()}
    # The meeting introductions link to the full recordings as well as individual clips.
    recordings = {u.split("&t=")[0] for u in sources if u.startswith("https://www.youtube.com/")}
    other = {
        CC0,
        "https://creativecommons.org/licenses/by-nc-sa/4.0/",
        "https://www.wiche.edu/knocking/data/",
    }
    for url in urls - sources - recordings - other:
        assert url.startswith(origin), url
        target = url.removeprefix(origin).removeprefix("ninth-grade.html")
        if target.startswith("#"):
            assert f'id="{target[1:]}"' in page
        elif target:
            assert (SITE / target).is_file()
    for year in (1995, 1996, 1997, 1999):
        assert catalog()[f"U{year}"].url in urls


def test_download_matches_source_register() -> None:
    with (SITE / "sources.csv").open() as f:
        ids = {s["id"] for s in csv.DictReader(f)}
    with (SITE / "annual.csv").open() as f:
        rows = list(csv.DictReader(f))
    for row in rows:
        assert all(v in ids for k, v in row.items() if k.endswith("_src") and v)
    assert len(rows) == 58
    assert rows[-1]["year"] == "2026"
    assert rows[-1]["graduates"] == ""


@pytest.mark.parametrize(
    ("html", "paper", "chart_count"),
    [
        ("ninth-grade.html", "ninth-grade.pdf", 11),
        ("report.html", "brief.pdf", 8),
        ("index.html", "summary.pdf", 5),
        ("summary.html", "summary.pdf", 5),
    ],
)
def test_print_edition_and_downloads(html: str, paper: str, chart_count: int) -> None:
    page = (SITE / html).read_text()
    pdf = PdfReader(SITE / paper)
    assert pdf.metadata is not None and not pdf.metadata.author
    assert CC0 in page and "CC BY-NC-SA 4.0" in page
    assert any("CC0 1.0" in p.extract_text() for p in pdf.pages)
    sheets = re.findall(r'(?s)<svg class="sheet".*?</svg>', page)
    assert sheets and len(sheets) == len(pdf.pages)
    for number, (sheet, pg) in enumerate(zip(sheets, pdf.pages, strict=True), 1):
        assert f"•      {number} / {len(sheets)}" in sheet

        # The snapshot and HTML must carry the same copy, including every tick and link label.
        def normal(t: str) -> str:
            return "".join(t.replace("\x7f", "•").split())

        doc = normal(pg.extract_text())
        labels = re.findall(r"<text [^>]*>([^<]*)</text>", sheet)
        if paper == "brief.pdf" and number == 9:
            assert "By this measure, Carolina has" in pg.extract_text()
        else:
            assert len(labels) > (40 if html == "ninth-grade.html" else 24)
        assert all(normal(html_module.unescape(s)) in doc for s in labels)
        expected_links = [html_module.unescape(u) for u in re.findall(r'<a href="([^"]+)"', sheet)]
        assert [a.get_object()["/A"]["/URI"] for a in pg.get("/Annots", [])] == expected_links
    assert page.count('data-chart="') == chart_count
    downloads = re.findall(r"data:(?:application/pdf|text/csv);base64,([a-zA-Z0-9+/=]+)", page)
    assert {base64.b64decode(x) for x in downloads} == {
        (SITE / file).read_bytes()
        for file in (
            paper,
            "annual.csv",
            "population.csv",
            *(("outlook.csv", "meeting.csv") if paper != "summary.pdf" else ()),
            "sources.csv",
        )
    }


def test_labels_and_scales() -> None:
    charts = {c.name: c for c in CHARTS}
    assert charts["classes"].bottom == 60000 and charts["rate"].bottom == 50
    assert charts["rate"].start == 1969 and charts["rate"].end == 2026
    assert charts["pace"].start == charts["headcount"].start == 1970
    assert charts["pace"].end == 2025 and charts["headcount"].end == 2026
    assert charts["targets"].end == 2034


def test_graduation_history_matches_the_annual_records_and_print() -> None:
    from xml.etree import ElementTree as ET

    page = (SITE / "ninth-grade.html").read_text()
    chart = page.split('id="graduation-history"', 1)[1].split("</figure>", 1)[0]
    [svg] = re.findall(r"(?s)<svg .*?</svg>", chart)
    screen = ET.fromstring(svg)
    paper = ET.fromstring(re.findall(r'(?s)<svg class="sheet".*?</svg>', page)[2])
    rows = records(SITE / "annual.csv")
    for field, start, end, color in [
        ("early_proxy", 1969, 1990, "#ae4524"),
        ("afgr", 1991, 2024, "#966000"),
        ("rate", 2006, 2026, "#2c5080"),
    ]:
        points = screen.findall(f'.//g[@data-track="{field}"]/circle')
        dots = [
            node
            for node in paper
            if node.tag.endswith("circle")
            and node.get("fill") == color
            and float(node.attrib["cx"]) > 318
        ]
        assert [int(e.attrib["data-year"]) for e in points] == (
            list(range(1991, 2014)) + [2019, 2023, 2024]
            if field == "afgr"
            else list(range(start, end + 1))
        )
        for row, point, dot in zip([r for r in rows if r[field]], points, dots, strict=True):
            year, value = int(row["year"]), float(row[field])
            assert year == int(point.attrib["data-year"])
            for node, left, width, bottom, height in [
                (point, 60, 520, 244, 226),
                (dot, 348, 213, 297, 92),
            ]:
                assert abs(float(node.attrib["cx"]) - (left + width * (year - 1969) / 57)) < 0.006
                assert abs(float(node.attrib["cy"]) - (bottom - height * (value - 50) / 40)) < 0.006
    pdf = PdfReader(SITE / "ninth-grade.pdf")
    for marker in ("NCES", "2006–2026", "1990"):
        assert marker in chart and marker in pdf.pages[2].extract_text()
    links = {a.get_object()["/A"]["/URI"] for p in pdf.pages for a in p.get("/Annots", [])}
    for key in ("CFIRST", "SREB88", "ESE65", "G966", "ESE67", "ESE72", "AF06", "AF17", "AF25"):
        assert catalog()[key].url in links and catalog()[key].url in page


def test_public_report_links() -> None:
    page = (SITE / "ninth-grade.html").read_text()
    url = PUBLIC_URL + "ninth-grade.html"
    if SOURCE_URL:
        assert f'<link rel="canonical" href="{url}">' in page
    else:
        assert '<link rel="canonical"' not in page and 'property="og:url"' not in page
    assert 'href="https://github.com/' not in page
    pdf = PdfReader(SITE / "ninth-grade.pdf")
    links = [
        item.get_object()["/A"]["/URI"] for sheet in pdf.pages for item in sheet.get("/Annots", [])
    ]
    assert url + "#sources" in links
    assert url + "#statements" in links
    for key in ("RES", "RES2", "VOTE", "FC1026", "CATCH", "PEW24"):
        assert catalog()[key].url in links
    assert not any("github.com/" in link for link in links)


def test_quoted_statements_have_sources_in_the_web_edition() -> None:
    html = (SITE / "ninth-grade.html").read_text().split('<div class="print"')[0]
    page = html_module.unescape(html)
    quotes = records(RECORDS / "quotes.csv")
    sources = catalog()
    assert len(quotes) == len({q["key"] for q in quotes})
    for q in quotes:
        # Retain the campus-wide projection in the source register only. Its
        # public meeting entry has a summary and recording instead of a count.
        if q["source_id"] == "PEERS24":
            assert q["quote"] not in page
            assert 'id="clip-PEERS24"' in page
        else:
            assert q["quote"] in page, q["key"]
        assert f'href="{sources[q["source_id"]].url}"' in page, q["key"]
    assert {"RES", "RES2", "MID90", "NORM", "FC0426", "RALLY", "FC1026", "FC0926"} <= {
        q["source_id"] for q in quotes
    }
    assert 'id="statements"' in html
    assert 'id="provost"' in html
    assert 'id="trustees"' in html
    assert 'id="resolution"' in html
    for key in ("CATCH", "MID90", "NORM", "VOTE", "ALLISON"):
        assert "&t=" in sources[key].url
    for key in ("FC0426", "FC0926", "FC1026", "FC1226"):
        assert "&start=" in sources[key].url


def test_september_guide_matches_the_recordings_and_quote_register() -> None:
    page = html_module.unescape((SITE / "ninth-grade.html").read_text())
    guide = records(SITE / "meeting.csv")
    sources = catalog()
    quotes = {row["key"]: row for row in records(RECORDS / "quotes.csv")}
    videos = {"2026-09-23": "ZH6fJWlZWSI", "2026-09-24": "NlKT2tJJ23Q"}
    assert {row["date"] for row in guide} == set(videos)
    assert len(guide) == len({row["source_id"] for row in guide}) >= 100
    assert sum(bool(row["quote"]) for row in guide) >= 50
    assert {"ALLISON", "MID90", "BAKER", "TEACHING", "MOTION", "VOTE"} <= {
        row["source_id"] for row in guide
    }
    times = [(row["date"], row["timestamp"]) for row in guide]
    assert times == sorted(times)
    for row in guide:
        sid = row["source_id"]
        assert page.count(f'id="clip-{sid}"') == 1
        hour, minute, second = map(int, row["timestamp"].split(":"))
        seconds = 3600 * hour + 60 * minute + second
        video = videos[row["date"]]
        assert (
            row["recording"]
            == sources[sid].url
            == f"https://www.youtube.com/watch?v={video}&t={seconds}s"
        )
        assert row["reference_urls"] == " | ".join(
            sources[k].url for k in row["references"].split(",") if k
        )
        assert bool(row["quote"]) == bool(row["quote_key"])
        if row["quote_key"]:
            quote = quotes[row["quote_key"]]
            for key in ("speaker", "quote", "source_id"):
                assert quote[key] == row[key]


def test_school_series_and_public_downloads() -> None:
    page = (SITE / "ninth-grade.html").read_text()
    for name in [
        "index.html",
        "report.html",
        "ninth-grade.html",
        "annual.csv",
        "population.csv",
        "outlook.csv",
        "sources.csv",
        "summary.json",
    ]:
        text = (SITE / name).read_text()
        for removed in (
            "grade12",
            "grade 12",
            "#seniors",
            "seniors_src",
            "senior_",
            "prior fall seniors",
            "_diploma_balance",
            "grades 9 and 12",
        ):
            assert removed not in text.lower(), (name, removed)
    for name in ["annual", "population", "outlook"]:
        rows = records(SITE / f"{name}.csv")
        data = json.loads(
            page.split('<script id="values" type="application/json">')[1].split("</script>")[0]
        )[name]
        assert {r["year"] for r in rows} == set(data)
        for row in rows:
            embedded = data[row["year"]]
            assert row.keys() == embedded.keys()
            for key, value in embedded.items():
                if isinstance(value, (float, int)):
                    assert abs(float(row[key]) - value) < 1e-7
                else:
                    assert row[key] == (value or "")
    assert 'class="key-complete"' in page
    assert 'class="key-gap"' in page
    assert 'class="key-unc"' in page
    assert 'class="balance"' not in page


def test_policy_section_and_pdf_sources() -> None:
    page = (SITE / "ninth-grade.html").read_text()
    start = page.index('id="requirements"')
    end = page.index('id="investment"')
    section = html_module.unescape(page[start:end])
    assert start > page.index('id="graduates"')
    assert "<section" not in section.split("</section>")[0]
    assert section.count("</section>") == 1 and "<details" not in section
    assert "17.3" in section and "20.7" in section and "83.6%" in section
    keys = [
        "PREC",
        "PPAUSE",
        "PTESTS",
        "POLD",
        "P21",
        "PPROJ",
        "P10",
        "P22",
        "P15",
        "P16",
        "PCOV",
        "PSEQUENCE",
        "PNUM",
        "PCR",
        "PEFFECT",
    ]
    src = catalog()
    positions = [section.index('href="' + src[key].url + '"') for key in keys]
    assert positions == sorted(positions)
    pdf = PdfReader(SITE / "ninth-grade.pdf")
    text = " ".join(p.extract_text() for p in pdf.pages)
    assert text.index("83.6%") < text.index("The ten-point scale") < text.index("funding effort")
    assert "seniors" not in text.lower()
    links = {a.get_object()["/A"]["/URI"] for p in pdf.pages for a in p.get("/Annots", [])}
    assert {src[key].url for key in keys} <= links
    origin = PUBLIC_URL
    for url in links:
        if url.startswith(origin):
            target = url.removeprefix(origin).removeprefix("ninth-grade.html")
            if target.startswith("#"):
                assert f'id="{target[1:]}"' in page
            else:
                assert (SITE / target).is_file()


def test_resident_only_public_counts() -> None:
    page = (SITE / "ninth-grade.html").read_text()
    pdf = PdfReader(SITE / "ninth-grade.pdf")
    for name in ("annual.csv", "outlook.csv", "meeting.csv", "sources.csv", "summary.json"):
        assert (SITE / name).is_file()
    for data in (
        (SITE / "index.html").read_text(),
        (SITE / "report.html").read_text(),
        "\n".join(p.extract_text() for p in PdfReader(SITE / "brief.pdf").pages),
        page,
        "\n".join(p.extract_text() for p in pdf.pages),
        *(f.read_text() for f in SITE.glob("*.csv")),
        (SITE / "summary.json").read_text(),
    ):
        for removed in (
            "all_enrolled",
            "all_1985_pct",
            "_all_first_years",
            "_nonresidents",
            "_undergraduates",
            "3,329",
            "4.95%",
            "5,319",
            "6,325",
            "1,020 nonresident",
        ):
            assert removed not in data, removed


def test_opening_bars_match_the_raw_years_and_the_print_edition() -> None:
    from xml.etree import ElementTree as ET

    page = (SITE / "ninth-grade.html").read_text()
    pdf = PdfReader(SITE / "ninth-grade.pdf")
    introduction = page[page.index('id="growth"') : page.index('id="history"')]
    order = [
        "Has Carolina",
        "cohort-proxy",
        "cohort-readiness",
        "growth-table",
        "ninth-history",
        "How can both be true?",
    ]
    assert [introduction.index(k) for k in order] == sorted(introduction.index(k) for k in order)
    assert introduction.count('data-chart="') == 1
    chart = introduction.split('class="history-columns">')[1].split('class="history-mean"')[0]
    items = re.findall(r'<div data-year="(\d+)"[^>]*>\s*<i style="height:([0-9.]+)%">', chart)
    svg = ET.fromstring(re.findall(r'(?s)<svg class="sheet".*?</svg>', page)[0])
    bars = [
        e
        for e in svg
        if e.tag.endswith("rect")
        and float(e.attrib["width"]) < 9
        and float(e.attrib["height"]) > 22
    ]
    assert len(items) == len(bars) == 58
    mean_line = next(e for e in svg if e.get("stroke-dasharray"))
    raw = {
        r["year"]: 100 * int(r["residents"]) / int(r["grade9"])
        for r in records(SITE / "annual.csv")
        if r["grade9"]
    }
    assert list(raw) == [year for year, _ in items]
    for (year, height), rect in zip(items, bars, strict=True):
        assert abs(float(height) * 3.5 / 100 - raw[year]) < 1e-9
        assert abs(float(rect.attrib["height"]) * 3.5 / 134 - raw[year]) < 1e-9
    mean = sum(raw.values()) / len(raw)
    assert raw["2019"] < mean and all(raw[str(y)] > mean for y in range(2020, 2027))
    avg = float(introduction.split('class="history-mean" style="bottom:')[1].split("%")[0])
    assert abs(avg * 3.5 / 100 - mean) < 1e-9
    assert abs((539 - float(mean_line.attrib["y1"])) * 3.5 / 134 - mean) < 1e-9
    paper = pdf.pages[0].extract_text()
    for marker in [
        "61 HS diplomas",
        "80 HS diplomas",
        "3.02",
        "2.92",
        "103,927",
        "In both 1997 and 2025, UNC enrolled",
        "58-year average",
        "2.71",
        "4.93 to 3.64",
        "How can both be true?",
    ]:
        assert marker in paper and marker in introduction


def test_full_argument_follows_opening() -> None:
    page = (SITE / "ninth-grade.html").read_text()
    sections = [
        "growth",
        "ninth-history",
        "history",
        "allison",
        "population",
        "graduates",
        "requirements",
        "investment",
        "compare",
        "class-size",
        "targets",
        "statements",
        "meeting",
        "sources",
    ]
    positions = [page.index(f'id="{key}"') for key in sections]
    assert positions == sorted(positions)
    assert 'class="bars"' in page[page.index('id="history"') : page.index('id="allison"')]
    assert len(records(SITE / "meeting.csv")) == 116
    for marker in ("Five percent was close to a peak.", "83.6%", "1,476", "142", "6,250"):
        assert marker in page[page.index('id="history"') : page.index('<div class="print">')]


def test_publication_destinations() -> None:
    assert publication_urls("") == ("./", "")
    assert publication_urls("Example/report") == (
        "https://example.github.io/report/",
        "https://github.com/Example/report/blob/main/",
    )
    assert publication_urls("Example/example.github.io")[0] == "https://example.github.io/"
    with pytest.raises(ValueError):
        publication_urls("example/../private")
    page = (SITE / "index.html").read_text()
    assert f'const repo = "{SOURCE_URL}";' in page
    assert ('<link rel="canonical"' in page) == bool(SOURCE_URL)


@pytest.mark.parametrize(
    ("html", "paper"), [("index.html", "summary.pdf"), ("report.html", "brief.pdf")]
)
def test_study_links_and_motto(html: str, paper: str) -> None:
    screen = (SITE / html).read_text().split('<div class="print"')[0]
    assert '<a href="https://www.unc.edu/about/mission/">Light and Liberty</a>' in screen
    repo = (
        SOURCE_URL.removesuffix("/blob/main/")
        or "https://github.com/LuxLibertas1789/unc-teaching-mission"
    )
    targets = {
        repo,
        f"{repo}/blob/main/METHODS.md",
        f"{repo}/blob/main/unc_enrollment/analysis.py",
        f"{repo}/tree/main/data",
    }
    row = screen.split('class="study-links"')[1].split("</div>")[0]
    assert set(re.findall(r'href="([^"]+)"', row)) == targets
    last = PdfReader(SITE / paper).pages[-1]
    assert repo.removeprefix("https://") in last.extract_text()
    assert targets <= {link.get_object()["/A"]["/URI"] for link in last.get("/Annots", [])}


def test_executive_summary() -> None:
    from xml.etree import ElementTree as ET

    from unc_enrollment.executive import GROUPS, RECORD

    homepage = (SITE / "index.html").read_text()
    assert (SITE / "summary.html").read_text() == homepage
    screen, printing = homepage.split('<div class="print">')
    assert 'href="index.html"' in (SITE / "report.html").read_text()
    assert 'href="report.html" class="report"' in screen
    assert 'href="brief.pdf" download="brief.pdf"' in screen
    assert 'lang="la">Lux Libertas' in screen
    printing = printing.split("</div>")[0]
    assert "Lux Libertas" not in printing
    assert 'data-evidence="readiness">large proportion</a>' in screen
    # Compare the visible prose independently of inline evidence links.
    screen = re.sub(r'<a class="stat" [^>]*>([^<]+)</a>', r"\1", screen)
    assert 'data-chart="growth"' in screen.split("</section>")[0]
    assert "data-chart=" not in screen.split("</section>")[1]
    pdf = PdfReader(SITE / "summary.pdf")
    assert len(pdf.pages) == 4
    first, second, governance, fourth = (p.extract_text() for p in pdf.pages)
    assert (
        pdf.metadata
        and pdf.metadata.title
        and pdf.metadata.title.startswith("Is UNC falling behind on its teaching mission?")
    )
    headings = [
        "Is UNC falling behind on its teaching mission?",
        "Has UNC kept pace with NC population growth?",
        "Was 5% of graduates ever a “Historic Norm”?",
        "Chancellor Lee Roberts · Chapelboro interview, Oct. 6, 2024",
        "UNC–Chapel Hill Board of Trustees · Resolution, Sept. 24, 2026",
        "Roberts repeatedly cites a historical anomaly. The trustees call it a “historic norm.”",
        "“About 5%” fairly describes 1997. Across 1969–2025, Carolina averaged 3.90 in-state first-years "
        "per 100 North Carolina public high school graduates. The 1997 figure of 4.93 was the high point in that record.",
        "Why did UNC’s enrollment as a percentage of high school graduates peak in the 1990s?",
        "UNC’s share rose from the 1980s to the 1990s even as it enrolled fewer in-state first-years.",
        "1. Fewer high school graduates",
        "2. Since 2000, NC’s high school graduation standards have changed. More students graduate, but fewer than 60% are college-ready by NC standards.",
        "A more consistent benchmark: How does UNC’s in-state first-year class compare with NC’s ninth-grade class four years earlier?",
        "By this measure, Carolina has kept pace with the 1990s.",
        "From 2020 through 2026, Carolina averaged 2.95 in-state first-years "
        "per 100 NC public ninth graders four years earlier. The 1990s averaged 2.91.",
    ]
    emphasis = [
        "Over the same 55 years, UNC’s in-state first-year class grew 67.3%, while public ninth grade grew just 24.9%.",
        "Carolina enrolled more North Carolinians as first-years in 1984 than in any year of the 1990s.",
        "UNC got closer to 5% in the 1990s because NC public schools awarded 82,648 fewer "
        "diplomas than in the 1980s. UNC enrolled 27,001 in-state first-years, 172 fewer than "
        "the 27,173 it had already served in the 1980s.",
        "only 58% met both the GPA and ACT cutoffs under the Minimum Admissions Requirements for every university in the UNC System. The Trustees and Chancellor’s future enrollment target calculation includes the large proportion of HS graduates who do not meet NC’s minimum college admission requirements.",
        "The 2020–26 average of 2.95 exceeds the average for each of the five full decades from 1970 through 2019.",
    ]
    assert re.findall(r"<strong>(.*?)</strong>", screen) == emphasis
    print_bold = " ".join(re.findall(r'<text [^>]*font-weight="700"[^>]*>([^<]+)</text>', printing))
    for phrase in emphasis:
        assert phrase in html_module.unescape(print_bold)
    assert f"<h2>{headings[-3]}</h2>" in screen
    assert re.findall(r"<h1>(.*?)</h1>", screen) == [headings[0], headings[-2]]
    assert f"<h2>{headings[-1]}</h2>" in screen
    for edition in (html_module.unescape(screen), " ".join((first + " " + second).split())):
        positions = [edition.index(h) for h in headings]
        assert positions == sorted(positions)
    assert "Egerstedt" not in screen + first + second + governance + fourth
    assert "Egerstedt" in (SITE / "report.html").read_text()
    chart = screen.split('data-chart="graduates">')[1].split("</figure>")[0]
    assert chart.count("<circle ") == 52
    assert ">1980<" in chart and ">2005<" in chart
    svg = ET.fromstring(chart.split("<figcaption>")[0])
    points = sorted({float(c.attrib["cx"]) for c in svg.findall("circle")})
    assert len(points) == 26
    shade = svg.find('rect[@fill="#f9e8d7"]')
    assert shade is not None
    left = float(shade.attrib["x"])
    right = left + float(shade.attrib["width"])
    assert [y for y, x in enumerate(points, 1980) if left <= x <= right] == list(range(1990, 2000))
    assert "UNC in-state first-years (right)" in second
    assert "42%" in second and "Met both minimums" in second
    readiness = (
        "Of the roughly 92,000 public graduates in the UNC System’s 2017 exhibit, "
        "only 58% met both the GPA and ACT cutoffs under the Minimum Admissions "
        "Requirements for every university in the UNC System. The Trustees and "
        "Chancellor’s future enrollment target calculation includes the large proportion of HS graduates who do not meet NC’s minimum college admission requirements."
    )
    assert readiness in re.sub(r"</?strong>", "", screen)
    assert readiness in " ".join(second.split())
    assert "Weighted GPA 2.5 and ACT 17" in second and "only part of the class" in fourth
    for removed in (
        "dishonest",
        "The 1990s came closest",
        "passed its 1997 pace",
        "prior ten-year average",
        "SAT scores could",
        "Treating a 1990s peak as the norm",
        "who would have graduated under earlier rules",
        "These counts compare class sizes",
        "From 1997 to 2025",
    ):
        assert removed not in screen + first + second
    assert "6 of 57 years" in first and "82,648" in second
    assert "UNC came closest to 5% in 1997, at <b>4.93%.</b>" in screen
    assert "4.93%." in print_bold
    detail = (
        "UNC came closest to 5% in 1997, at 4.93%. In 1984, UNC enrolled 29 more in-state "
        "first-years than in 1997, yet its share was only 4.31% because NC public high "
        "schools had 8,917 more graduates."
    )
    for text in (re.sub(r"</?b>", "", screen), " ".join(second.split())):
        assert text.index(emphasis[1]) < text.index(detail) < text.index(emphasis[2])
    assert "CC BY-NC-SA 4.0" in fourth
    assert max(float(y) for y in re.findall(r'<text [^>]*?y="([0-9.]+)"', printing)) <= 775
    assert "58%" in second and "67.3%" in first and "24.9%" in first
    estimate = (
        "Graduation rules change. Counting ninth graders in NC public schools gives us a "
        "steadier estimate of how many North Carolinians are reaching college age four years later."
    )
    assert estimate in screen and estimate in " ".join(second.split())
    assert "3.08" in second and "3.02" not in second
    src = catalog()
    links = [{a.get_object()["/A"]["/URI"] for a in p.get("/Annots", [])} for p in pdf.pages]
    for heading, group in GROUPS.items():
        assert heading in fourth
        for key in group:
            url = src[key].url
            assert url in links[3] and url in fourth and url in html_module.unescape(screen)
    rows = {r["key"]: r for r in records(RECORDS / "quotes.csv")}
    assert len(RECORD) == len(set(RECORD.values())) == 6
    assert [rows[key]["speaker"] for key in RECORD].count("Lee Roberts") == 6
    for key in RECORD:
        assert src[rows[key]["source_id"]].url in links[0]
        assert rows[key]["quote"] in html_module.unescape(screen)
    for key, n in [("three_decades", 0), ("lee_board", 0), ("blaine", 0)]:
        assert src[rows[key]["source_id"]].url in links[n]
        assert rows[key]["quote"] in html_module.unescape(screen)


def test_summary_compares_1984_with_the_whole_1990s() -> None:
    series = {int(r["year"]): r for r in records(SITE / "annual.csv")}
    assert int(series[1984]["residents"]) == 1090 + 1792 == 2882
    assert max((int(series[y]["residents"]), y) for y in range(1990, 2000)) == (2853, 1997)
    assert int(series[1984]["residents"]) - int(series[1997]["residents"]) == 29
    assert int(series[1984]["graduates"]) - int(series[1997]["graduates"]) == 8917
    totals = [sum(int(series[y]["residents"]) for y in range(d, d + 10)) for d in (1980, 1990)]
    assert totals == [27173, 27001] and totals[0] - totals[1] == 172
    page = (SITE / "summary.html").read_text()
    notes = json.loads(
        page.split('<script id="source-notes" type="application/json">')[1].split("</script>")[0]
    )
    note = notes["notes"]["class_1984"]
    assert {
        series[y][field] for y in (1984, 1997) for field in ("residents_src", "graduates_src")
    } == set(note["sources"])
    for count in ("2,882", "2,853", "66,803", "57,886", "8,917", "4.31%", "4.93%"):
        assert count in note["explanation"]
    for key, figures in {
        "class_1984": ("4.93%", "29", "4.31%", "8,917"),
        "graduates": ("82,648", "27,001", "172", "27,173"),
    }.items():
        for figure in figures:
            assert f'href="report.html#population" data-evidence="{key}">{figure}</a>' in page


def test_summary_sources_and_contrast() -> None:
    page = (SITE / "index.html").read_text()
    notes = json.loads(
        page.split('<script id="source-notes" type="application/json">')[1].split("</script>")[0]
    )
    triggers = re.findall(r'data-evidence="([^"]+)"', page)
    assert set(triggers) == set(notes["notes"])
    assert page.count('class="chart-note"') == 5
    for key in triggers:
        note = notes["notes"][key]
        assert note["explanation"] and note["sources"]
        for sid in note["sources"]:
            ref = notes["references"][sid]
            assert ref["preparation"] and ref["url"].startswith("https://")
        assert set(note["functions"]) <= notes["functions"].keys()
        assert f'download="{note["download"]}.csv"' in page
    for chart in ("growth", "rates"):
        svg = page.split(f'data-chart="{chart}">')[1].split("</svg>")[0]
        assert 'stroke="#2c5080"' in svg
        assert 'stroke="#966000"' in svg and 'stroke-dasharray="2.4 1.8"' in svg
        assert 'stroke="#006d6a"' not in svg


@pytest.mark.parametrize(
    ("name", "paper", "position", "count"),
    [("index.html", "summary.pdf", 2, 4), ("report.html", "brief.pdf", 9, 13)],
)
def test_governance_sources(name: str, paper: str, position: int, count: int) -> None:
    page = (SITE / name).read_text()
    screen = page.split('<div class="print">')[0]
    section = screen.split('id="diligence"')[1].split("</section>")[0]
    assert (
        screen.index("The 1990s averaged 2.91.")
        < screen.index('id="diligence"')
        < screen.index('id="sources"')
    )
    evidence = json.loads(
        page.split('<script id="source-notes" type="application/json">')[1].split("</script>")[0]
    )
    pages = PdfReader(SITE / paper).pages
    assert len(pages) == count
    text = " ".join(pages[position].extract_text().split())
    assert "The 1990s averaged 2.91." in " ".join(pages[position - 1].extract_text().split())
    for line in re.findall(r'data-copy="\w+">(.*?)</(?:h2|p)>', section):
        assert html_module.unescape(re.sub("<[^>]+>", "", line)) in text
    links = {a.get_object()["/A"]["/URI"] for a in pages[position].get("/Annots", [])}
    sources = catalog()
    for row in records(RECORDS / "duties.csv"):
        note = evidence["notes"][row["key"]]
        assert note["quote"] == row["quote"] and note["title"] == row["section"]
        assert note["sources"] == [row["source_id"]]
        assert f'data-evidence="{row["key"]}"' in section
    for key in (
        "BOARDPOL",
        "DECK",
        "COSTS",
        "MINUTES",
        "RES",
        "RES2",
        "HOUSING26",
        "ROOMS26",
        "U2026",
    ):
        assert sources[key].url in links
    assert "45.4%" in evidence["notes"]["expansion"]["explanation"]
    assert "261 to 511" in evidence["references"]["HOUSING26"]["preparation"]
    assert "45.6%" in evidence["references"]["DECK26"]["preparation"]
    questions = section.split('class="public-questions">')[1].split("</div>")[0]
    paragraphs = re.findall(r"<p [^>]+>(.*?)</p>", questions)
    assert len(paragraphs) == 2 and all(
        q.endswith("?") and re.sub("<[^>]+>", "", q).count("?") == 1 for q in paragraphs
    )
    assert "<b>fiduciary responsibilities</b>" in section
    assert re.search(
        r'<text [^>]*font-weight="700"[^>]*>fiduciary responsibilities[.]</text>', page
    )
    assert 'data-copy="request"><b>In ' in section and "over four years.</b>" in section
    assert "<b>A central justification" in section
    assert "substantiate.</b>" in section
    for dropped in (
        "fully informed",
        "promoting educational excellence",
        "Trustee and chancellor responsibilities",
        "The September presentations",
        "What estimates did Chancellor",
        "What did Chancellor Roberts tell",
    ):
        assert dropped not in section and dropped not in text
