"""Verify both comparisons independently of the prose and chart code."""

import html
import json
import re
from statistics import fmean
from xml.etree import ElementTree as ET

import pytest
from pypdf import PdfReader

from unc_enrollment.build import BENCHMARK_CHARTS, SITE
from unc_enrollment.publication import PUBLIC_URL, REPORT_URL
from unc_enrollment.sources import RECORDS, catalog, records


def test_rates_and_frozen_class_sizes() -> None:
    annual = {int(r["year"]): r for r in records(SITE / "annual.csv")}
    assert set(y for y, r in annual.items() if r["early_proxy"]) == set(range(1969, 1991))
    assert set(y for y, r in annual.items() if r["afgr"]) == set(range(1991, 2014)) | {
        2019,
        2023,
        2024,
    }
    assert set(y for y, r in annual.items() if r["rate"]) == set(range(2006, 2027))
    assert annual[1997]["afgr_src"] == "AF06" and float(annual[1997]["afgr"]) == 65.5
    assert annual[1997]["rate"] == ""
    assert min((float(r["afgr"]), y) for y, r in annual.items() if r["afgr"]) == (65.4, 1999)
    assert float(annual[2026]["rate"]) == 89 and annual[2026]["graduates"] == ""
    assert float(annual[1997]["modeled_grads_1997"]) == int(annual[1997]["graduates"]) == 57886
    assert annual[1997]["pct_modeled_grads_1997"] == annual[1997]["pct_graduates"]
    for y, row in annual.items():
        assert y - 4 == int(row["grade9_fall"])
        if row["graduates"]:
            assert float(row["pct_graduates"]) == pytest.approx(
                100 * int(row["residents"]) / int(row["graduates"]), abs=1e-8
            )
        if y < 1991:
            assert float(row["early_proxy"]) == pytest.approx(
                100 * int(row["graduates"]) / int(row["grade9"])
            )
        for base, fraction in ((1997, 57886 / 94369), (2017, 0.865), (2026, 0.89)):
            modeled = int(row["grade9"]) * fraction
            assert float(row[f"modeled_grads_{base}"]) == pytest.approx(modeled)
            assert float(row[f"pct_modeled_grads_{base}"]) == pytest.approx(
                100 * int(row["residents"]) / modeled, abs=1e-8
            )


def test_college_ready_scenario_holds_the_2017_share_of_earlier_ninth_grade() -> None:
    annual = {int(r["year"]): r for r in records(SITE / "annual.csv")}
    assert int(annual[2017]["grade9"]) == 126737
    assert int(annual[2017]["grade9_fall"]) == 2013
    for row in annual.values():
        comparison = int(row["grade9"]) * 53000 / 126737
        assert float(row["modeled_gpa_act_2017"]) == pytest.approx(comparison, abs=1e-8)
        assert float(row["pct_modeled_gpa_act_2017"]) == pytest.approx(
            100 * int(row["residents"]) / comparison, abs=1e-8
        )
        # A fixed fraction of ninth grade preserves the shape of the 1997 scenario.
        assert float(row["pct_modeled_gpa_act_2017"]) == pytest.approx(
            float(row["pct_modeled_grads_1997"]) * (57886 / 94369) / (53000 / 126737),
            abs=2e-8,
        )
    assert float(annual[2017]["modeled_gpa_act_2017"]) == 53000
    row = annual[2017]
    assert float(row["pct_graduates"]) < 5 < float(row["pct_modeled_gpa_act_2017"])
    assert not annual[2026]["graduates"]


def test_earliest_classes_and_alternative_diploma_counts() -> None:
    annual = {int(r["year"]): r for r in records(SITE / "annual.csv")}
    for year, residents, diplomas, ninth, source in (
        (1969, 1537 + 430, 32879 + 34385, 98170, "ESE65"),
        (1970, 1733 + 763, 34241 + 34645, 99741, "G966"),
    ):
        row = annual[year]
        assert (int(row["residents"]), row["residents_src"]) == (residents, f"U{year}")
        assert (int(row["graduates"]), row["graduates_src"]) == (diplomas, "G6970")
        assert (int(row["grade9"]), row["grade9_src"]) == (ninth, source)
        assert int(row["grade9_fall"]) == year - 4

    for alternate in ({}, {1969: 67287, 1970: 67564}):
        shares = {
            year: 100 * int(row["residents"]) / alternate.get(year, int(row["graduates"]))
            for year, row in annual.items()
            if row["graduates"]
        }
        assert round(fmean(shares.values()), 2) == 3.90
        assert max(shares, key=shares.__getitem__) == 1997 and max(shares.values()) < 5
        assert [y for y, rate in shares.items() if rate >= 4.5] == [
            1994,
            1996,
            1997,
            1998,
            2000,
            2001,
        ]


def test_five_complete_calendar_decades() -> None:
    ratios = {
        int(r["year"]): 100 * int(r["residents"]) / int(r["grade9"])
        for r in records(SITE / "annual.csv")
    }
    decades = {
        first: fmean(ratios[y] for y in range(first, first + 10)) for first in range(1970, 2020, 10)
    }
    current = fmean(ratios[y] for y in range(2020, 2027))
    assert max(decades, key=decades.__getitem__) == 1990
    assert round(current, 2) == 2.95 and current > max(decades.values())


def test_average_diplomas_admissions_and_growth() -> None:
    annual = {int(r["year"]): r for r in records(SITE / "annual.csv")}
    stat = json.loads((SITE / "summary.json").read_text())
    ratios = {
        y: 100 * int(row["residents"]) / int(row["graduates"])
        for y, row in annual.items()
        if row["graduates"] and row["residents"]
    }
    assert len(ratios) == 57 and max(ratios, key=ratios.__getitem__) == 1997
    assert max(ratios.values()) < 5
    recent = {y: v for y, v in ratios.items() if y >= 2024}
    assert set(recent) == {2024, 2025}
    assert stat["best_year_since_roberts"] == max(recent, key=recent.__getitem__) == 2025
    for first, last in ((1970, 1979), (1980, 1989), (1990, 1999)):
        assert stat[f"mean_{first}_{last}"] == pytest.approx(
            fmean(ratios[y] for y in range(first, last + 1))
        )
    assert stat["public_80s"] == 683390
    assert stat["public_90s"] == 600742
    assert stat["fewer_diplomas"] == 82648
    assert stat["decline_pct"] == pytest.approx(100 * 82648 / 683390)
    assert float(annual[1997]["offer_pct"]) == pytest.approx(100 * 4499 / 6776)
    assert float(annual[2024]["offer_pct"]) == pytest.approx(100 * 6289 / 16553)
    assert annual[2024]["residents"] == "3910" and annual[2024]["enrolled_in_table"] == "3859"
    pop = {int(r["year"]): r for r in records(SITE / "population.csv")}
    start, end = (int(pop[y]["population"]) for y in (1989, 1999))
    assert stat["population_gain_1989_1999"] == end - start == 1_085_330
    assert stat["population_growth_1989_1999"] == pytest.approx(100 * (end - start) / start)
    assert int(pop[1970]["residents"]) == 1733 + 763 and pop[1970]["residents_src"] == "U1970"
    for y in range(1970, 2026):
        assert pop[y]["residents"] == annual[y]["residents"]
        assert float(pop[y]["residents_growth"]) == pytest.approx(
            100 * (int(pop[y]["residents"]) / 2496 - 1)
        )
        assert float(pop[y]["ninth_growth"]) == pytest.approx(
            100 * (int(pop[y]["ninth"]) / 102688 - 1)
        )


def test_decade_totals_and_diploma_extremes() -> None:
    annual = {int(r["year"]): r for r in records(SITE / "annual.csv")}
    stat = json.loads((SITE / "summary.json").read_text())
    for first, period in ((1980, "8089"), (1990, "9099")):
        years = range(first, first + 10)
        entrants = sum(int(annual[y]["residents"]) for y in years)
        diplomas = sum(int(annual[y]["graduates"]) for y in years)
        assert stat[f"entrants_{period}"] == entrants
        assert stat[f"pooled_{period}"] == pytest.approx(100 * entrants / diplomas)
    assert stat["entrants_8089"] - stat["entrants_9099"] == 172
    assert int(annual[1997]["residents"]) - int(annual[1990]["residents"]) == 206
    assert int(annual[1990]["graduates"]) - int(annual[1997]["graduates"]) == 6896
    smallest = sorted((int(r["graduates"]), y) for y, r in annual.items() if r["graduates"])[:10]
    assert sum(1990 <= year <= 1999 for _, year in smallest) == 9
    assert min((int(annual[y]["graduates"]), y) for y in range(1980, 1990)) == (65421, 1987)
    assert max((int(annual[y]["graduates"]), y) for y in range(1990, 2000)) == (64782, 1990)


def test_diploma_stacks_use_all_57_annual_totals_and_document_rate_changes() -> None:
    rows = records(SITE / "annual.csv")
    assert rows[-1]["year"] == "2026"
    assert not rows[-1]["implied_class_size"] and not rows[-1]["implied_class_gap"]
    page = (SITE / "report.html").read_text()
    chart = page.split('data-chart="diploma-history"', 1)[1].split("</figure>")[0]
    [drawing] = re.findall(r"(?s)<svg .*?</svg>", chart)
    svg = ET.fromstring(drawing)
    bars = svg.findall("g[@data-year]")
    assert [int(bar.attrib["data-year"]) for bar in bars] == list(range(1969, 2026))
    splits = svg.findall("line[@class='method-boundary']")
    for line, first in zip(splits, (1991, 2006), strict=True):
        assert float(line.attrib["x1"]) == pytest.approx(
            60 + (first - 1969.5) * 520 / 56, abs=0.006
        )
    sheets = re.findall(r'(?s)<svg class="sheet".*?</svg>', page)
    paper = next(
        s for s in map(ET.fromstring, sheets) if s.get("aria-label") == "The full diploma record"
    )
    printed = paper.findall("{*}rect[@width='6.8']")
    assert len(printed) == 2 * len(bars)
    for index, (row, bar) in enumerate(zip(rows[:-1], bars, strict=True)):
        year = int(row["year"])
        assert int(bar.attrib["data-year"]) == year
        count = int(row["graduates"])
        if year < 1991:
            rate = 100 * count / int(row["grade9"])
            method = "HS diplomas per earlier ninth grader"
        elif year < 2006:
            rate = float(row["afgr"])
            method = "NCES estimate"
        else:
            rate = float(row["rate"])
            method = "DPI four-year rate"
        size = count * 100 / rate
        assert row["class_basis_method"] == method
        assert float(row["class_basis_rate"]) == pytest.approx(rate, abs=1e-8)
        assert float(row["implied_class_size"]) == pytest.approx(size, abs=1e-7)
        assert float(row["implied_class_gap"]) == pytest.approx(size - count, abs=1e-7)
        assert f"{count:,} HS diplomas" in bar.findtext("title", "")
        assert f"{size:,.0f} estimated class size" in bar.findtext("title", "")
        for pair, base, height in (
            (bar.findall("rect"), 212, 180),
            (printed[2 * index : 2 * index + 2], 428, 282),
        ):
            bottom, top = pair
            assert bottom.get("x") == top.get("x")
            for part, level, amount in ((bottom, count, count), (top, size, size - count)):
                assert float(part.attrib["y"]) == pytest.approx(
                    base - height * level / 150000, abs=0.006
                )
                assert float(part.attrib["height"]) == pytest.approx(
                    height * amount / 150000, abs=0.011
                )


def test_historic_norm_and_extra_seats_from_original_counts() -> None:
    annual = {int(row["year"]): row for row in records(SITE / "annual.csv")}
    metrics = json.loads((SITE / "summary.json").read_text())
    results = {
        y: 100 * int(r["residents"]) / int(r["graduates"])
        for y, r in annual.items()
        if r["graduates"] and r["residents"]
    }
    # In 1995 the displayed 4.50% would incorrectly round up on a second pass.
    assert results[1995] < 4.5 and f"{results[1995]:.2f}" == "4.50"
    assert set(results) == set(range(1969, 2026))
    assert max(results, key=results.__getitem__) == 1997
    assert metrics["years_reaching_five"] == sum(v >= 5 for v in results.values()) == 0
    years = [y for y, value in results.items() if 4.5 <= value < 5]
    assert years == [1994, 1996, 1997, 1998, 2000, 2001]
    assert (metrics["first_rounding_to_five"], metrics["last_rounding_to_five"]) == (
        years[0],
        years[-1],
    )
    assert (metrics["rounds_to_five"], metrics["diploma_years"]) == (len(years), 57)
    assert metrics["diploma_average"] == pytest.approx(fmean(results.values()))
    assert metrics["added_residents_1997_2025"] == 4177 - 2853
    assert metrics["board_with_home_pct"] == pytest.approx(100 * 4299 / (125000 + 10000))
    assert metrics["board_base_pct"] == pytest.approx(100 * 4299 / 125000)
    for field, key, count in [
        ("grade9", "historical_extra", 142),
        ("graduates", "diploma_extra", 1476),
    ]:
        target = (
            int(annual[1997]["residents"]) * int(annual[2025][field]) / int(annual[1997][field])
        )
        assert round(target - int(annual[2025]["residents"])) == metrics[key] == count


def test_2026_against_every_prior_ten_year_average() -> None:
    annual = records(SITE / "annual.csv")
    metrics = json.loads((SITE / "summary.json").read_text())
    assert [int(row["year"]) for row in annual] == list(range(1969, 2027))
    rates = [100 * int(row["residents"]) / int(row["grade9"]) for row in annual]
    prior = rates[:-1]
    averages = [fmean(prior[i : i + 10]) for i in range(len(prior) - 9)]
    assert len(averages) == metrics["grade9_prior_decades"] == 48
    assert 1969 + averages.index(max(averages)) == metrics["grade9_best_decade_start"] == 1990
    assert metrics["grade9_best_decade_mean"] == pytest.approx(max(averages))
    assert max(averages) < rates[-1]
    assert [i + 1969 for i, rate in enumerate(prior) if rate > rates[-1]] == [1994]
    assert metrics["grade9_rank_2026"] == 2
    assert [round(x, 2) for x in (rates[-1], max(averages), max(prior))] == [3.08, 2.91, 3.16]


def test_1997_pace_tracks_each_earlier_ninth_grade() -> None:
    annual = {int(row["year"]): row for row in records(SITE / "annual.csv")}
    metrics = json.loads((SITE / "summary.json").read_text())
    grade9 = {y: int(annual[y]["grade9"]) for y in (1997, 2025, 2026)}
    actual = {y: int(annual[y]["residents"]) for y in grade9}
    target = {y: round(grade9[y] * actual[1997] / grade9[1997]) for y in grade9}
    assert metrics["at_1997_pace_2025"] == target[2025] == 4319
    assert metrics["at_1997_pace_2026"] == target[2026] == 4223
    assert metrics["fewer_ninth_graders_2021_2022"] == grade9[2025] - grade9[2026] == 3186
    assert metrics["pace_decrease_2025_2026"] == target[2025] - target[2026] == 96
    assert metrics["needed_from_2025_to_match_2026"] == target[2026] - actual[2025] == 46
    assert metrics["added_residents_2025_2026"] == actual[2026] - actual[2025] == 122
    assert metrics["above_1997_pace_2026"] == actual[2026] - target[2026] == 76
    assert target[2026] < actual[2026] < target[2025]
    assert not annual[2026]["graduates"]
    [outlook] = [r for r in records(SITE / "outlook.csv") if r["year"] == "2026"]
    assert outlook["grade9_status"] == "observed"
    assert int(outlook["at_1997_ratio"]) == target[2026]


def test_readiness_and_enrollment_have_different_denominators() -> None:
    metrics = json.loads((SITE / "summary.json").read_text())
    assert metrics["readiness_total"] == 53000 + 16000 + 23000
    assert metrics["readiness_gpa"] == 53000 + 16000
    page = (SITE / "report.html").read_text()
    start = page.index('id="readiness"')
    assert page.index('data-chart="rate"') < start < page.index('id="scenarios"')
    section = page.split('id="readiness"')[1].split("</section>")[0]
    assert section.count('<th scope="row">') == 2
    assert "Below the GPA or ACT minimum" in section
    assert "Why should UNC’s 5% target include graduates" in section
    for key, count in (("both", 53000), ("below", 16000 + 23000)):
        share = 100 * count / 92000
        assert metrics[f"readiness_{key}_pct"] == pytest.approx(share)
        assert f"{count:,}" in section and f"{share:.0f}%" in section
    assert "only part of the graduating class" in section and "SAT" in section
    all_public = 100 * 3666 / 102946
    both = 100 * 3666 / 53000
    assert metrics["readiness_per_both"] == pytest.approx(both)
    assert metrics["readiness_gap_points"] == pytest.approx(both - all_public)
    assert metrics["readiness_relative_pct"] == pytest.approx(100 * (both / all_public - 1))
    pair = section.split('id="denominators"')[1].split('class="wide ninth-start"')[0]
    for expected in ("3,666", "102,946", "53,000", "3.56%", "6.92%", "3.36", "94%", "partial"):
        assert expected in pair
    assert "139,678" in section and "4,299" in section
    assert f"{100 * 4299 / 139678:.2f}" in section and 'href="#aligned"' in section


def test_conclusion_matches_summary() -> None:
    full = (SITE / "report.html").read_text()
    close = full.split('id="conclusion"')[1].split("</section>")[0]
    summary = (
        (SITE / "index.html").read_text().split('class="conclusion"')[1].split("</section>")[0]
    )
    assert re.findall(r'data-copy="(\w+)"', close) == ["goal", "pride"]
    assert re.findall(r"<h[23] [^>]*>(.*?)</h[23]>", close) == re.findall(
        r"<h[12]>(.*?)</h[12]>", summary
    )
    assert "<p" not in close and "<table" not in close
    assert "first-year offers ÷" not in full and "rank-CLEM25" not in full


def test_scenario_data() -> None:
    [plan] = [r for r in records(SITE / "outlook.csv") if r["year"] == "2028"]
    assert plan["grade9_status"] == "observed" and plan["grade9_fall"] == "2024"
    models = [int(plan[f"model_{k}_residents"]) for k in ("1A", "2A", "3A", "1B", "2B", "3B")]
    assert min(models) == 4444 and int(plan["low"]) == 5250
    for count, expected in ((min(models), 3.32), (int(plan["low"]), 3.92)):
        assert round(100 * count / int(plan["grade9"]), 2) == expected


def test_primary_page_and_pdf_story() -> None:
    page = (SITE / "report.html").read_text()
    content = page.split('<div class="print">')[0]
    for key in (
        "RES",
        "RES2",
        "JANBOT",
        "FC1026",
        "BLAINE",
        "HOMEGRADS",
        "HOMECOUNT",
        "HOMESCHOOL",
        "POP",
        "AF06",
        "AF17",
        "AF25",
        "N98",
        "W08",
        "U1970",
        "U2025",
        "DPI12",
    ):
        assert catalog()[key].url in html.unescape(content)
    nav = ["history", "population", "pace", "graduates", "scenarios", "seats", "sources"]
    order = ["claims", *nav[:-1], "same-fall", "aligned", "sources", "rounding", "diploma-history"]
    locations = [content.index(f'id="{name}"') for name in order]
    assert locations == sorted(locations)
    claims = html.unescape(content.split('id="claims"')[1].split("</section>")[0])
    assert re.findall(r'<blockquote data-copy="(\w+)">', claims) == ["roberts", "eger", "trustees"]
    assert catalog()["RES"].url in claims.split('id="trustees-claim"')[1]
    quotes = {q["key"]: q for q in records(RECORDS / "quotes.csv")}
    preamble, norm = quotes["preamble"], quotes["return_to_norm"]
    assert preamble["source_id"] == norm["source_id"] == "RES"
    quotation = f"“{preamble['quote']} [...] {norm['quote'].split(', the University')[0]}”"
    assert quotation in re.sub(r"<[^>]+>", "", claims)
    assert "Since the mid-’90s that number fell" not in content
    assert content.count('data-copy="blaine"') == content.count('data-chart="growth-trend"') == 1
    growth = content.split('id="same-fall"')[1].split("</section>")[0]
    assert growth.index('data-copy="blaine"') < growth.index('data-chart="growth-trend"')
    assert "<b>But how fast did the high school population grow?</b>" in growth
    assert catalog()["BLAINE"].url in html.unescape(growth)
    assert (
        growth.index('data-chart="growth-trend"')
        < growth.index('data-copy="lineup"')
        < growth.index('data-chart="aligned"')
        < growth.index('class="wide pace-result"')
        < growth.index('data-copy="baseline"')
    )
    assert growth.rstrip().endswith("In 2026, UNC passed its 1997 pace.</h3>\n </div>")
    assert re.findall(r'href="#([\w-]+)"', content.split("<nav ")[1].split("</nav>")[0]) == nav
    assert content.index('class="scenario-table"') < content.index('data-chart="fixed"')
    assert "65.5%" in content.split('id="graduates"')[1].split('id="scenarios"')[0]
    assert 'id="admission"' not in content
    assert content.index('id="sources"') < content.index("Who counts?")
    for removed in (
        "last fall before",
        "The shaded years",
        "The table combines",
        "1,324 more",
        "Did UNC’s percentage fall every year?",
        "It drops every year.",
        "No year has ever hit 5%.",
        "UNC already clears 5%",
        "Most of the gap disappears.",
        "From 1990 to 1997, UNC enrolled",
        "From 1989 to 1999, North Carolina added",
        "It did get harder",
        "NC public ninth graders each fall",
        "Share admitted",
        "Print six-page brief",
        "Why 5%?",
    ):
        assert removed not in page

    # Require the published PDF to carry each passage from the standalone web edition,
    # allowing a line to wrap differently on a letter-size sheet.
    pages = PdfReader(SITE / "brief.pdf").pages
    printed = [" ".join(p.extract_text().split()) for p in pages]
    assert all("DECEMBER 2026" in sheet and "17 DEC 2026" not in sheet for sheet in printed)
    assert (
        printed[0].index("MAGNUS EGERSTEDT")
        < printed[0].index(quotation)
        < printed[0].index("Was 5% ever")
    )
    page_links = [{ref.get_object()["/A"]["/URI"] for ref in pg.get("/Annots", [])} for pg in pages]
    assert {catalog()["RES"].url, catalog()["RES2"].url} <= page_links[0]
    assert "No attribution is required" in content.split('id="license"')[1]
    # The source index replaces strips of tiny links at the bottom of each page.
    assert all("Source register" not in sheet and "CC0 1.0" not in sheet for sheet in printed[:-1])
    sheets = re.findall(r'(?s)<svg class="sheet".*?</svg>', page)
    for svg in map(ET.fromstring, sheets):
        labels = svg.findall(".//{*}text")
        assert all(float(t.attrib["y"]) <= 752 for t in labels)
        if svg.get("aria-label") == "Sources and credits":
            assert all(float(t.attrib["font-size"]) >= 10 for t in labels[2:])
    for removed in (
        "By 2028",
        "Why not slow further expansion",
        "irreversibly damages",
        "What does a waitlist tell us?",
        "What would responsible growth require?",
        "Measured against public HS diplomas",
        "If a Carolina student used a peak",
        "The 2030 deadline needs a case of its own.",
        "Chancellor Lee Roberts deserves credit",
        "Which talented North Carolinians might we be overlooking?",
        "Dartmouth restored testing",
        "The state’s flagship university deserves flagship-level analysis",
        "In-state first-year offer rates",
        "Clemson",
    ):
        assert removed not in content and all(removed not in sheet for sheet in printed)
    closing_links = page_links[8] | page_links[-1]
    for sid in (
        "FIN0426",
        "DELIVERY",
        "RES2",
        "I2023",
        "D87",
        "AF06",
        "MODEL",
        "TESTBOG",
        "TESTUNC",
        "DPIACT",
        "DART",
        "TESTSTUDY",
        "U2026",
        "I1994",
    ):
        assert catalog()[sid].url in closing_links
    grad_links = page_links[4] | page_links[5] | page_links[-1]
    assert {catalog()[sid].url for sid in ("BOG2019", "BOGCOHORT", "I2017", "W24")} <= grad_links
    assert REPORT_URL + "#conclusion" in closing_links
    assert REPORT_URL + "#offer-label" not in closing_links
    assert all("In-state first-year offer rates" not in sheet for sheet in printed)
    assert REPORT_URL + "#graduation-standards" in grad_links
    assert "Public HS diplomas" not in printed[6].split("In terms of NC College-ready graduates")[0]
    assert "The 2026 public diploma total is still unavailable." not in printed[6]
    assert "scenario-key" not in content
    assert "Early estimate" not in printed[4]
    assert "Fall 2017" not in printed[6]
    assert "Who counts?" not in printed[1]
    assert all("Did UNC’s percentage fall every year?" not in sheet for sheet in printed)
    paragraphs = re.findall(r'data-copy="\w+">(.*?)</(?:p|h[1-3]|blockquote)>', content, re.S)
    assert len(paragraphs) == content.count("data-copy=") > 50
    for paragraph in paragraphs:
        line = " ".join(html.unescape(re.sub(r"<[^>]+>", "", paragraph)).split())
        assert any(line in sheet for sheet in printed), line
    assert (
        printed[7].index("Jim Blaine")
        < printed[7].index("Growth since fall 1970")
        < printed[7].index(
            "Of ninth-grade students in NC, how many wind up enrolling at UNC-Chapel Hill four years later?"
        )
    )
    assert (
        printed[8].index("3.02 in-state first-years in 1997")
        < printed[8].index("In 2026, UNC passed its 1997 pace.")
        < printed[8].index("By this measure, Carolina has kept pace with the 1990s.")
    )
    removed_question = "How many seats would it take to match 1997?"
    assert removed_question not in page and all(removed_question not in sheet for sheet in printed)
    assert "#seat-comparison" not in page and "#seat-math" not in page
    markers = [
        (
            "Has Carolina fallen behind? Was enrolling 5% of high school graduates the “historic norm”? Or is there more to the story?",
            "Was 5% ever a historical norm? Not in the last 57 years.",
            "The board’s 2030 target counts students who enroll.",
            "UNC–Chapel Hill Board of Trustees",
            "historic norm",
            "No year reached 5%. Only 6 of 57 years round up to 5%.",
            "3.90%",
            "4.50%",
            "4.93%",
            "3.47%",
            "3.64%",
            "4,177",
            "114,694",
        ),
        (
            "Which years round up to 5%?",
            "1994, 1996, 1997, 1998, 2000 and 2001",
            "4.4978%",
            "Trustees’ 5% “historical norm”",
            "1997 · 4.93%",
            "3.66%",
            "3.98%",
            "4.50%",
            "2.5%",
            "5.5%",
            "What explains the rapid percentage increase in the 90s? A falling denominator.",
        ),
        (
            "12.1%",
            "82,648 fewer",
            "Even the biggest",
            "600,742",
            "27,173",
            "27,001",
            "3.98",
            "4.49",
            "Nine of the ten lowest",
            "UNC got closer to 5% in the ’90s while enrolling fewer North Carolinians than in the ’80s.",
        ),
        (
            "Since 1997, Carolina’s in-state class has grown by nearly half.",
            "How did the number of HS diplomas nearly double",
            "So has NC’s ninth grade high school population. Yet, public HS diplomas nearly doubled.",
            "46.4%",
            "51.4%",
            "98.1%",
            "61 HS diplomas in 1997",
            "80 in 2025",
            "94,369",
            "142,864",
        ),
        (
            "NC high school standards changed to produce more HS diplomas.",
            "68.3%",
            "89.0%",
            "112,781",
            "126,720",
            "65.5%",
            "61 per 100",
            "NCES estimates start in 1991",
        ),
        (
            "Awarding more HS diplomas does not mean preparing more college-ready graduates.",
            "To benchmark how Carolina serves the NC high school population historically, we must "
            "measure against a consistent population metric.",
            "53,000",
            "39,000",
            "Why should UNC’s 5% target include graduates",
            "3,666",
            "102,946",
            "3.56%",
            "6.92%",
            "3.36 percentage points",
            "94% increase",
            "3.08 per 100",
        ),
        (
            "Let's hold the population denominator constant at various graduation or college readiness rates.",
            "4,299 in-state first-years",
            "1997 rate",
            "61.3%",
            "2017 rate",
            "86.5%",
            "109,628",
            "2026 rate",
            "89.0%",
            "2017 college ready rate",
            "58,412",
            "41.8%",
            "In terms of NC College-ready graduates, UNC was already above 5% in 2026.",
            "7.36%",
            "5% reference",
            "UNC would clear 5% without adding a seat.",
            "The trustees’ target covers all graduates.",
            "139,678",
            "57,886",
            "4.93%",
            "85,679",
            "5.02%",
            "83,988",
            "3.40%",
            "124,313",
            "3.46%",
        ),
        (
            "We just have not kept pace with the state’s growth.",
            "Jim Blaine",
            "120.2%",
            "Since 1970, that’s 67.3% growth at Carolina and 24.9% in ninth grade over those 55 years.",
            "46.4%",
            "Growth since fall 1970",
            "Of ninth-grade students in NC, how many wind up enrolling at UNC-Chapel Hill four years later?",
            "a much more consistent measure of class size over time.",
            "per 100 NC public ninth graders four years earlier",
            "2.0",
            "4.0",
            "2.91",
            "2.95",
            "2020–26",
            "2.71",
        ),
        (
            "In 2026, UNC passed its 1997 pace.",
            "3.08 in 2026",
            "50.7%",
            "48.0%",
            "By this measure, Carolina has kept pace with the 1990s.",
            "From 2020 through 2026, Carolina averaged 2.95 in-state first-years "
            "per 100 NC public ninth graders four years earlier. The 1990s averaged 2.91.",
        ),
        (
            "Did the UNC Trustees exercise the diligence required of them?",
            "fiduciary responsibilities",
            "45%",
            "What historical, demographic, financial and educational analyses",
            "the public deserves to see that work.",
        ),
        (
            "3.44%",
            "3.18%",
            "one possible explanation",
            "61.34",
            "94,369",
            "139,678",
            "Who counts?",
            "3,565",
            "4.64%",
        ),
        ("1969–2025", "Gap to estimated class size", "88,376", "30,490"),
        (
            "Sources and credits",
            "Original work · CC0 1.0",
            "CC BY-NC-SA 4.0",
            "No attribution required",
            "Source register",
        ),
    ]
    for sheet, expected in zip(printed, markers, strict=True):
        for label in expected:
            assert label in sheet, label
    assert "1969–2001" not in content and "1969–2001" not in printed[0]
    assert content.count('data-chart="fixed"') == 1
    assert content.count('data-chart="aligned"') == 1


def test_interactive_chart_geometry() -> None:
    page = (SITE / "report.html").read_text()
    for chart in BENCHMARK_CHARTS:
        block = page.split(f'data-chart="{chart.name}"', 1)[1].split("</figure>")[0]
        [drawing] = re.findall(r"(?s)<svg .*?</svg>", block)
        svg = ET.fromstring(drawing)
        if chart.name == "share":
            [peak] = svg.findall(".//circle[@data-year='1997']")
            [leader] = svg.findall(".//line[@class='peak-leader']")
            [tag] = svg.findall(".//text[@class='peak-label']")
            assert tag.text == "1997 · 4.93%"
            assert leader.get("x1") == peak.get("cx") and leader.get("y1") == peak.get("cy")
            assert (chart.start, chart.end, chart.bottom, chart.top) == (1969, 2025, 2.5, 5.5)
            assert [e.text for e in svg.findall("text")][:7] == [
                f"{i / 2:g}%" for i in range(5, 12)
            ]
            rules = svg.findall("line[@class='rule']")
            labels = svg.findall("text[@class='rule-label']")
            assert len({rule.attrib["stroke"] for rule in rules}) == 4
            expected_rules = [5.0, 3.66118159, 3.97873648, 4.50391167]
            for rule, annotation, level in zip(rules, labels, expected_rules, strict=True):
                assert rule.attrib["x1"] == "60" and rule.attrib["x2"] == "580"
                assert rule.attrib["stroke"] in annotation.attrib["style"]
                assert annotation.attrib["y"] == rule.attrib["y1"]
                assert float(rule.attrib["y1"]) == pytest.approx(
                    244 - 226 * (level - 2.5) / 3, abs=0.006
                )
                assert rule.attrib["y1"] == rule.attrib["y2"]
        if chart.name == "fixed":
            assert (chart.start, chart.end, chart.bottom, chart.top) == (1969, 2026, 2, 8)
            assert [e.text for e in svg.findall("text")][:7] == [f"{i}%" for i in range(2, 9)]
            assert [line.key for line in chart.lines] == [
                "pct_graduates",
                "pct_modeled_grads_1997",
                "pct_modeled_grads_2017",
                "pct_modeled_grads_2026",
                "pct_modeled_gpa_act_2017",
            ]
        if chart.name == "aligned":
            assert (chart.start, chart.end, chart.bottom, chart.top) == (1969, 2026, 2, 4)
            assert [e.text for e in svg.findall("text")][:5] == ["2.0", "2.5", "3.0", "3.5", "4.0"]
            assert [line.key for line in chart.lines] == ["pct_grade9"]
            annual = {int(r["year"]): r for r in records(SITE / "annual.csv")}
            metrics = json.loads((SITE / "summary.json").read_text())
            rules = svg.findall("line[@class='rule']")
            labels = svg.findall("text[@class='rule-label']")
            assert len({r.attrib["stroke"] for r in rules}) == 3
            periods = [
                (2020, 2026, "grade9_mean_2020_2026"),
                (1990, 1999, "grade9_mean_1990_1999"),
                (1969, 2026, "grade9_average"),
            ]
            for rule, annotation, (start, end, metric) in zip(rules, labels, periods, strict=True):
                mean = fmean(
                    100 * int(annual[y]["residents"]) / int(annual[y]["grade9"])
                    for y in range(start, end + 1)
                )
                assert metrics[metric] == pytest.approx(mean, abs=1e-8)
                assert rule.attrib["stroke"] in annotation.attrib["style"]
                assert annotation.text == rule.findtext("title")
                assert f"{mean:.2f}" in (annotation.text or "")
                assert annotation.attrib["y"] == rule.attrib["y1"] == rule.attrib["y2"]
                assert float(rule.attrib["y1"]) == pytest.approx(
                    244 - 226 * (mean - 2) / 2, abs=0.006
                )
        if chart.name == "awards":
            assert "annual_registration" not in block
            assert [line.key for line in chart.lines] == ["graduates", "residents"]
            assert [t.text for t in svg.findall("text[@class='axis-left']")] == [
                f"{n:,}" for n in range(55000, 80001, 5000)
            ]
            assert [t.text for t in svg.findall("text[@class='axis-right']")] == [
                f"{n:,}" for n in range(2200, 3201, 200)
            ]
            [band] = svg.findall("rect")
            assert float(band.attrib["width"]) == pytest.approx(
                520 * 10 / (chart.end - chart.start), abs=0.011
            )
        if chart.name == "rate":
            assert chart.start == 1991
            assert [line.key for line in chart.lines] == ["afgr", "rate"]
        for line in chart.lines:
            circles = svg.findall(f".//g[@data-track='{line.key}']/circle")
            rows = [
                row
                for row in records(SITE / (chart.dataset + ".csv"))
                if chart.start <= int(row["year"]) <= chart.end and row[line.key]
            ]
            for row, point in zip(rows, circles, strict=True):
                assert point.attrib["data-year"] == row["year"]
                lo, hi = chart.bottom, chart.top
                if chart.name == "awards" and line.key == "residents":
                    lo, hi = 2200, 3200
                height = 226 * (float(row[line.key]) - lo) / (hi - lo)
                assert float(point.attrib["cy"]) == pytest.approx(244 - height, abs=0.006)


def test_diploma_and_enrollment_axes_in_print() -> None:
    page = (SITE / "report.html").read_text()
    paper = ET.fromstring(re.findall(r'(?s)<svg class="sheet".*?</svg>', page)[2])
    annual = [r for r in records(SITE / "annual.csv") if 1980 <= int(r["year"]) <= 2005]
    ticks = {t.text: float(t.attrib["y"]) for t in paper.findall("{*}text")}
    assert ticks["55,000"] == ticks["2,200"]
    assert ticks["80,000"] == ticks["3,200"]
    for field, low, high, color in [
        ("graduates", 55000, 80000, "#2c5080"),
        ("residents", 2200, 3200, "#ae4524"),
    ]:
        dots = paper.findall(f"{{*}}circle[@fill='{color}']")
        assert len(dots) == len(annual) == 26
        height = ticks["55,000"] - ticks["80,000"]
        for row, dot in zip(annual, dots, strict=True):
            fraction = (int(row[field]) - low) / (high - low)
            expected = ticks["55,000"] - 2.8 - fraction * height
            assert float(dot.attrib["cy"]) == pytest.approx(expected, abs=0.006)


def test_print_charts_show_the_same_ratios_as_the_screen() -> None:
    html_page = (SITE / "report.html").read_text()
    sheets = re.findall(r'(?s)<svg class="sheet".*?</svg>', html_page)
    by_title = {s.attrib["aria-label"]: s for s in map(ET.fromstring, sheets)}
    for title, chart in [
        ("The record", "share"),
        ("What if?", "fixed"),
        ("Enrollment and population", "aligned"),
        ("Enrollment and population", "growth-trend"),
    ]:
        print_svg = by_title[title]
        fig = html_page.split(f'data-chart="{chart}"', 1)[1].split("</figure>")[0]
        [drawing] = re.findall(r"(?s)<svg .*?</svg>", fig)
        screen_svg = ET.fromstring(drawing)
        points = screen_svg.findall(".//circle")

        # The growth and ninth-grade charts share a page, on either side of the divider.
        def in_plot(y: float, name: str = chart) -> bool:
            if name == "growth-trend":
                return y < 418
            return name != "aligned" or y > 418

        marks = [c for c in print_svg.findall("{*}circle") if in_plot(float(c.attrib["cy"]))]
        grid = [
            float(line.attrib["y1"])
            for line in print_svg.findall("{*}line")
            if float(line.attrib["x1"]) == 72
            and float(line.attrib["x2"]) == 562
            and in_plot(float(line.attrib["y1"]))
        ]
        top, base = min(grid), max(grid)
        if chart in ("share", "aligned", "fixed"):
            guides = screen_svg.findall("line[@class='rule']")
            segments = [
                e
                for e in print_svg.findall("{*}line")
                if e.get("stroke-dasharray") == "5 3" and top <= float(e.attrib["y1"]) <= base
            ]
            for guide, segment in zip(guides, segments, strict=True):
                assert guide.attrib["stroke"] == segment.attrib["stroke"]
                assert any(
                    t.text == guide.findtext("title") and t.get("fill") == guide.get("stroke")
                    for t in print_svg.findall("{*}text")
                )
                for field in ("x1", "x2"):
                    fx = (float(guide.attrib[field]) - 60) / 520
                    assert float(segment.attrib[field]) == pytest.approx(72 + fx * 490, abs=0.011)
                fy = (244 - float(guide.attrib["y1"])) / 226
                assert float(segment.attrib["y1"]) == pytest.approx(
                    base - fy * (base - top), abs=0.011
                )
        if chart == "fixed":
            [highlight] = print_svg.findall("{*}rect[@fill='#bfedcf']")
            left, top_edge, width, height = (
                float(highlight.attrib[k]) for k in ("x", "y", "width", "height")
            )
            emphasized = [
                t.text
                for t in print_svg.findall("{*}text")
                if left < float(t.attrib["x"]) < left + width
                and top_edge < float(t.attrib["y"]) < top_edge + height
            ]
            assert emphasized == ["5.02%"]
            segments = [
                e
                for e in print_svg.findall("{*}line")
                if top <= float(e.attrib["y1"]) <= base
                and e.get("stroke") in ("#2c5080", "#ae4524", "#966000", "#4e3c98", "#9f237e")
            ]
            assert len(segments) == 56 + 4 * 57
            for segment in segments:
                if segment.get("stroke") == "#2c5080":
                    assert (
                        segment.get("stroke-linecap") == "round"
                        and "stroke-dasharray" in segment.attrib
                    )
                elif segment.get("stroke") == "#966000":
                    assert segment.get("stroke-dasharray") == "4 3"
                else:
                    assert "stroke-dasharray" not in segment.attrib
        for point, mark in zip(points, marks, strict=True):
            x = (float(point.attrib["cx"]) - 60) / 520
            y = (244 - float(point.attrib["cy"])) / 226
            assert float(mark.attrib["cx"]) == pytest.approx(72 + x * 490, abs=0.011)
            assert float(mark.attrib["cy"]) == pytest.approx(base - y * (base - top), abs=0.011)


def test_links_between_editions_and_documents() -> None:
    base = PUBLIC_URL
    pages = {
        name: (SITE / name).read_text()
        for name in ("index.html", "report.html", "ninth-grade.html")
    }
    for name, markup in pages.items():
        ids = re.findall(r' id="([^"]+)"', markup)
        assert len(ids) == len(set(ids))
        assert set(re.findall(r'href="#([^"]+)"', markup)) <= set(ids)
        if name != "ninth-grade.html":
            assert "ninth-grade.html" not in markup and "ninth-grade.pdf" not in markup
        other = "index.html" if name == "report.html" else "report.html"
        assert f'href="{other}"' in markup
        for ref in re.findall(r'href="([^"]+)"', markup):
            if ref.startswith(("data:", "#")):
                continue
            if ref.startswith("https://") and not ref.startswith(base):
                continue
            resource, _, anchor = ref.removeprefix(base).partition("#")
            if not resource:
                resource = "index.html"
            assert (SITE / resource).is_file(), ref
            if anchor:
                assert f'id="{anchor}"' in pages[resource], ref
