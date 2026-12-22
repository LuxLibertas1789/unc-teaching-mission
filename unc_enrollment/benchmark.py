"""Print edition of the historical benchmark analysis. Geometry is in US Letter points."""

from __future__ import annotations

import re
from base64 import b64encode
from dataclasses import dataclass
from textwrap import wrap

from markupsafe import Markup

from .analysis import DIPLOMA_PERIODS, val
from .brief import (
    AMBER,
    BLUE,
    INK,
    LIGHT,
    MUTED,
    RIGHT,
    RUST,
    TEAL,
    ReferenceLine,
    RightAxis,
    Series,
    Sheet,
)
from .publication import CC0, PUBLIC_URL, REPORT_URL
from .sources import ROOT, Source

CAROLINA = "#4b9cd3"
SCENARIO_GREEN, SCENARIO_FILL = "#075333", "#bfedcf"
SCENARIO_GUIDE = ReferenceLine(5, "#50677a", "5% reference")
SLATE, PURPLE = "#4e3c98", "#9f237e"
SCENARIO_YEARS = (1997, 2026)
READINESS_LABEL = "2017 college ready rate"
AWARDS_TITLE = "NC public high school diplomas and UNC in-state first-years"
# Matching heights mean four UNC entrants per 100 public HS diplomas in every year.
AWARDS_RIGHT = RightAxis("residents", 0.04)


@dataclass(frozen=True)
class DiplomaBar:
    year: int
    x: float
    diplomas: float
    total: float


@dataclass(frozen=True)
class DiplomaHistory:
    """Shared bar boundaries as fractions of plot width and height, measured from zero."""

    bars: list[DiplomaBar]
    ticks: list[tuple[int, float]]
    levels: list[tuple[int, float]]
    methods: list[tuple[str, float, float]]


def diploma_history(d: Series) -> DiplomaHistory:
    complete = [y for y, row in d.items() if row["graduates"] is not None]
    start, end, ceiling = min(complete), max(complete), 150_000

    def position(year: float) -> float:
        return (year - start) / (end - start)

    bars = []
    for year in range(start, end + 1):
        count = val(d, year, "graduates")
        size = val(d, year, "implied_class_size")
        if not 0 < count <= size <= ceiling:
            raise ValueError(f"Review diploma stack for {year}")
        bars.append(DiplomaBar(year, position(year), count / ceiling, size / ceiling))
    return DiplomaHistory(
        bars,
        [(y, position(y)) for y in (start, 1980, 1990, 2000, 2010, end)],
        [(n, n / ceiling) for n in range(0, ceiling + 1, 30_000)],
        [
            (label, position(first - 0.5), position((first + last) / 2))
            for label, first, last in (
                ("Ninth-grade ratio", start, 1990),
                ("NCES estimate", 1991, 2005),
                ("DPI four-year rate", 2006, end),
            )
        ],
    )


def draw_diploma_history(sheet: Sheet, series: DiplomaHistory) -> None:
    """Draw both segments using the same proportions and method breaks as the web chart."""
    left, right, top, base = 75, 557, 146, 428
    gap_color = "#91c6bc"

    def px(fraction: float) -> float:
        return round(left + (right - left) * fraction, 2)

    def py(fraction: float) -> float:
        return round(base - (base - top) * fraction, 2)

    sheet.text(42, 108, 11.3, "NC public HS diplomas and estimated class size, 1969–2025", INK, "b")
    sheet.box(353, 101, 8, 8, BLUE)
    sheet.text(365, 108, 8.6, "HS Diplomas", BLUE, "b")
    sheet.box(416, 101, 8, 8, gap_color)
    sheet.text(428, 108, 8.6, "Gap to estimated class size", "#25695f", "b")
    for level, frac in series.levels:
        label = f"{level // 1000}k" if level else "0"
        sheet.line(left - 4, py(frac), right + 4, py(frac))
        sheet.text(left - 9, py(frac) + 3, 8.4, label, MUTED, "r", "end")
    for year, position in series.ticks:
        sheet.text(px(position), base + 13, 8.4, str(year), MUTED, "r", "middle")
    for label, split, center in series.methods:
        sheet.text(px(center), top - 9, 8.7, label, MUTED, "b", "middle")
        if split > 0:
            sheet.line(px(split), top - 19, px(split), base, MUTED, 0.7, dash="3 2")
    for bar in series.bars:
        x, middle, peak = px(bar.x) - 3.4, py(bar.diplomas), py(bar.total)
        sheet.box(x, middle, 6.8, base - middle, BLUE)
        sheet.box(x, peak, 6.8, middle - peak, gap_color)


def scenario_rows(d: Series, m: dict[str, float]) -> list[tuple[str, str, str]]:
    """Share the labeled denominators and unrounded data keys across both editions."""
    return [
        ("1997 rate", f"{val(d, 1997, 'pct_graduates_of_grade9'):.1f}%", "modeled_grads_1997"),
        ("2017 rate", f"{val(d, 2017, 'rate'):.1f}%", "modeled_grads_2017"),
        ("2026 rate", f"{val(d, 2026, 'rate'):.1f}%", "modeled_grads_2026"),
        (READINESS_LABEL, f"{m['exhibit_per_100_ninth']:.1f}%", "modeled_gpa_act_2017"),
    ]


def share_rules(metrics: dict[str, float]) -> list[ReferenceLine]:
    """Use the same full-width benchmarks, labels and colors on screen and in print."""
    guides = [ReferenceLine(5, RUST, "Trustees’ 5% “historical norm”")]
    styles = [("#4e3c98", "middle"), ("#906000", "end"), (PURPLE, "start")]
    for (first, last, label), (color, anchor) in zip(DIPLOMA_PERIODS, styles, strict=True):
        mean = metrics[f"mean_{first}_{last}"]
        guides.append(ReferenceLine(mean, color, f"{label} avg. {mean:.2f}%", anchor))
    return guides


def aligned_rules(metrics: dict[str, float]) -> list[ReferenceLine]:
    """Separate the decade labels and keep the overall label below the 1994 peak."""
    all_years = metrics["grade9_average"]
    nineties = metrics["grade9_mean_1990_1999"]
    twenties = metrics["grade9_mean_2020_2026"]
    return [
        ReferenceLine(twenties, AMBER, f"2020s avg. {twenties:.2f}"),
        ReferenceLine(
            nineties, "#4e3c98", f"1990s avg. {nineties:.2f}", "middle", 0.69, print_above=True
        ),
        ReferenceLine(all_years, RUST, f"Overall {all_years:.2f}", "middle", 0.44),
    ]


def draw_sources(page: Sheet) -> None:
    """Consolidate repeated footer links into one topical, keyboard-selectable index."""
    page.text(42, 91, 32, "Sources and credits", INK, "s")
    page.box(42, 111, 528, 61, LIGHT)
    page.text(55, 135, 12, "Original work · CC0 1.0 · No attribution required", BLUE, "b", key=CC0)
    page.text(
        55,
        155,
        11.8,
        "WICHE adaptations · CC BY-NC-SA 4.0   /   Attribution and exceptions",
        BLUE,
        key=REPORT_URL + "#license",
    )

    def group(col: int, y: int, title: str, entries: list[tuple[str, str]]) -> None:
        x = 42 + col * 182
        page.text(x, y, 15.2, title, INK, "s")
        page.line(x, y + 9, x + 164, y + 9)
        for row, (label, target) in enumerate(entries):
            page.text(x, y + 28 + 18 * row, 11.6, label, BLUE, key=target)

    group(
        0,
        210,
        "UNC leadership",
        [
            ("Trustees’ resolution", "RES"),
            ("2030 enrollment targets", "RES2"),
            ("Board discussion", "NORM"),
            ("Jim Blaine on growth", "BLAINE"),
            ("Egerstedt, 31:04", "FIN0426"),
            ("Roberts, 3:48:35", "DELIVERY"),
            ("UNC enrollment models", "MODEL"),
        ],
    )
    group(
        1,
        210,
        "School enrollment",
        [
            ("Early class counts", "ESE65"),
            ("1970 ninth grade", "E70"),
            ("1985 ninth grade", "D87"),
            ("1990 ninth grade", "D92"),
            ("1993 ninth grade", "D96"),
            ("2013–22 classes and HS diplomas", "W24"),
            ("2024 ninth grade", "CCD2024"),
            ("2025 ninth grade", "CCD2025"),
        ],
    )
    group(
        2,
        210,
        "Interactive report",
        [
            ("Web edition", REPORT_URL),
            ("The 5% comparison", REPORT_URL + "#history"),
            ("Class comparison", REPORT_URL + "#pace"),
            ("All 57 diploma counts", REPORT_URL + "#diploma-history"),
            ("Four scenarios", REPORT_URL + "#scenarios"),
            ("Compare years", REPORT_URL + "#aligned"),
            ("Conclusion", REPORT_URL + "#conclusion"),
            ("Trustee diligence", REPORT_URL + "#diligence"),
        ],
    )
    group(
        0,
        406,
        "UNC enrollment",
        [
            ("1970 enrollment", "U1970"),
            ("1994 enrollment", "I1994"),
            ("1997 enrollment", "U1997"),
            ("2017 enrollment", "I2017"),
            ("2023 enrollment", "I2023"),
            ("2024 enrollment", "I2024"),
            ("2025 enrollment", "U2025"),
            ("2026 enrollment", "U2026"),
        ],
    )
    group(
        1,
        406,
        "Graduation rates",
        [
            ("First DPI rate", "CFIRST"),
            ("DPI four-year rates", "CWEB"),
            ("DPI historical rates", "CR"),
            ("2017 and 2026 rates", "CGR"),
            ("NCES formula", "AFMETHOD"),
            ("NCES 1991–2004", "AF06"),
            ("NCES 2005–13", "AF17"),
            ("Later NCES tables", "AF25"),
        ],
    )
    group(
        2,
        406,
        "Diploma counts",
        [
            ("State population", "POP"),
            ("Early HS diplomas", "G6970"),
            ("Public and private HS diplomas", "W08"),
            ("DPI totals", "DPI12"),
            ("Homeschool data", "HOMESCHOOL"),
            ("Blaine on traditional schools", "HOMEGRADS"),
            ("Blaine on homeschools", "HOMECOUNT"),
        ],
    )
    group(
        0,
        602,
        "Testing sources",
        [
            ("UNC Admissions", "TESTUNC"),
            ("System policy", "TESTBOG"),
            ("NC ACT", "DPIACT"),
            ("Dartmouth", "DART"),
            ("Equity study", "TESTSTUDY"),
        ],
    )
    group(
        1,
        602,
        "College readiness",
        [
            ("Graduation requirements", "PCORE"),
            ("2017 GPA and ACT", "BOG2019"),
            ("2017 graduates", "BOGCOHORT"),
            ("Who counts?", REPORT_URL + "#who-counts"),
            ("Pace calculation", REPORT_URL + "#pace-math"),
        ],
    )
    group(
        2,
        602,
        "Data and methods",
        [
            ("Full source notes", REPORT_URL + "#sources"),
            ("Annual enrollment", REPORT_URL + "#annual"),
            ("Annual data", PUBLIC_URL + "annual.csv"),
            ("Growth data", PUBLIC_URL + "population.csv"),
            ("Source register", PUBLIC_URL + "sources.csv"),
        ],
    )
    page.study_links(728)


def draw_governance(page: Sheet, copy: dict[str, str]) -> None:
    """Use identical passages and direct primary-source links on both governance pages."""
    y = 92
    for line in wrap(copy["diligence"], 36):
        page.text(42, y, 29, line, INK, "s")
        y += 33
    y += 16
    for key, width, size, leading, gap, face in (
        ("duty", 73, 14.5, 20, 22, "r"),
        ("request", 62, 14.5, 20, 6, "b"),
        ("justification", 72, 14.5, 20, 28, "b"),
        ("inquiry", 65, 16, 22, 16, "s"),
        ("sufficiency", 62, 16, 22, 28, "s"),
        ("public_case", 64, 15, 21, 0, "b"),
    ):
        x = 57 if face == "s" else 42
        if key == "inquiry":
            start = y - 13
        for line in wrap(copy[key], width, break_long_words=False, break_on_hyphens=False):
            if key == "duty" and line.endswith("fiduciary responsibilities."):
                # Same baseline, split at the end of the regular Open Sans run.
                page.text(x, y, size, line.removesuffix("fiduciary responsibilities."), INK)
                page.text(256, y, size, "fiduciary responsibilities.", INK, "b", key="BOARDPOL")
            else:
                page.text(x, y, size, line, BLUE if face == "s" else INK, face)
            y += leading
        if key == "sufficiency":
            page.line(43, start, 43, y - leading + 3, CAROLINA, 2.5)
        y += gap
    if y > 630:
        raise ValueError(f"Governance text too long: {y}")
    page.line(42, 626, 570, 626)
    page.text(42, 648, 11, "DUTIES AND PUBLIC RECORDS", BLUE, "b")
    for top, label, key in (
        (671, "Trustees  ·  UNC Policy 200.7, III.B and III.E", "BOARDPOL"),
        (691, "Resolution  ·  Historical claim", "RES"),
        (711, "Resolution  ·  Growth targets", "RES2"),
        (731, "Fall 2026 resident count  ·  Table 4", "U2026"),
    ):
        page.text(42, top, 11.5, label, BLUE, key=key)
    for top, label, key in (
        (671, "Enrollment scenarios  ·  Slide 39, p. 40", "DECK"),
        (691, "Costs and capacity  ·  pp. 55–57", "COSTS"),
        (711, "Committee discussion  ·  pp. 31–33", "MINUTES"),
    ):
        page.text(318, top, 11.5, label, BLUE, key=key)
    page.text(318, 731, 11.5, "Housing  ·  p. 45", BLUE, key="HOUSING26")
    page.text(427, 731, 11.5, "Classrooms  ·  p. 51", BLUE, key="ROOMS26")


def article_copy(article: str) -> dict[str, str]:
    """Extract named passages for both print editions."""
    copy = {
        key: Markup(body).striptags()
        for _, key, body in re.findall(
            r'<(h[123]|p|blockquote)\b[^>]* data-copy="(\w+)">(.*?)</\1>', article, re.S
        )
    }
    if len(copy) != article.count("data-copy="):
        raise ValueError("Check for a repeated or missing print passage in the web report")
    return copy


def render_benchmark(
    d: Series,
    p: Series,
    m: dict[str, float],
    sources: dict[str, Source],
    article: str,
) -> str:
    """Lay out the web article's prose alongside print versions of its tables and charts."""
    copy = article_copy(article)

    def figure(y: int, k: str) -> float:
        return val(d, y, k)

    def count(y: int, k: str) -> str:
        return f"{figure(y, k):,.0f}"

    def pct(y: int, k: str = "pct_graduates") -> str:
        return f"{figure(y, k):.2f}%"

    labels = (
        "Checking the 5% claim",
        "The record",
        "The 1990s",
        "The classes of 1997 and 2025",
        "Graduation",
        "College readiness",
        "What if?",
        "Enrollment and population",
        "In-state access over time",
        "Trustee responsibilities",
        "Check the numbers",
        "The full diploma record",
        "Sources and credits",
    )
    pages = [
        Sheet(label, number, sources, edition="DECEMBER 2026", pages=len(labels), branded=True)
        for number, label in enumerate(labels, 1)
    ]
    (
        cover,
        record,
        decade,
        growth,
        graduation,
        readiness,
        scenario,
        seats,
        state,
        governance,
        notes,
        charts,
        links,
    ) = pages

    def passage(
        sheet: Sheet,
        key: str,
        y: float,
        width: int = 88,
        *,
        x: float = 42,
        size: float = 11.8,
        leading: float = 16,
        face: str = "r",
        color: str = INK,
    ) -> None:
        lines = wrap(copy[key], width, break_long_words=False, break_on_hyphens=False)
        sheet.lines(y, *lines, x=x, size=size, leading=leading, font=face, color=color)

    def heading(sheet: Sheet, key: str, y: int = 89, size: float = 28) -> None:
        sheet.text(42, y, size, copy[key], INK, "s")

    # Reuse the web engraving, including its original aspect ratio, in both print outputs.
    well = b64encode((ROOT / "web" / "well.svg").read_bytes()).decode("ascii")
    cover.items.append(
        f'<image x="444" y="65" width="119" height="136" href="data:image/svg+xml;base64,{well}"/>'
    )
    question, benchmark, follow_up = copy["title"].split("? ")
    cover.text(42, 93, 29, question + "?", INK, "s")
    cover.lines(129, *wrap(benchmark + "?", 36), size=22, leading=25, font="s")
    cover.text(42, 190, 24, follow_up, BLUE, "i")
    passage(cover, "deck", 225, 86, size=12.5, leading=17)

    for x, key, name, url, width in (
        (42, "roberts", "LEE ROBERTS    /    CHANCELLOR    •    JANUARY 21, 2026", "JANBOT", 34),
        (312, "eger", "MAGNUS EGERSTEDT    /    PROVOST    •    OCTOBER 9, 2026", "FC1026", 35),
    ):
        cover.line(x, 270, x, 347, CAROLINA, 2.5)
        cover.text(x + 12, 279, 8.4, name, BLUE, "b", key=url)
        passage(cover, key, 302, width, x=x + 12, size=13.8, leading=18, face="s")

    cover.box(42, 368, 528, 112, LIGHT)
    cover.text(57, 389, 10.2, copy["trustees_source"], BLUE, "b", key="RES")
    preamble, norm = copy["trustees"].split(" [...] ", 1)
    cover.text(57, 410, 12, preamble + " [...]", BLUE, "i")
    cover.lines(430, *wrap(norm, 60, break_on_hyphens=False), x=57, size=14.3, leading=17, font="s")
    cover.text(57, 467, 10.8, copy["target_note"], MUTED, key="RES2")
    heading(cover, "typical", 517, 19.2)
    passage(cover, "six", 543, 66, size=16.4, face="i", color=BLUE)
    passage(cover, "peak", 568, 76, size=12.1, leading=15)
    passage(cover, "average", 621, 89, size=11.6, face="b")
    examples = (1997, 2023, int(m["best_year_since_roberts"]))
    cover.table(
        652,
        [42, 306, 434, 561],
        [
            ["North Carolina", *map(str, examples)],
            ["UNC in-state first-years", *[count(y, "residents") for y in examples]],
            ["Public HS diplomas", *[count(y, "graduates") for y in examples]],
            ["UNC per 100 graduates", *[pct(y) for y in examples]],
        ],
        (3,),
        height=25,
        size=12.2,
    )
    heading(record, "years", 93, 31)
    passage(record, "rounding", 123, 74, size=13.2, leading=18)
    record.chart(
        42,
        191,
        528,
        285,
        "In-state first-years at UNC per 100 NC public graduates",
        d,
        [1969, 1985, 1997, 2010, 2025],
        [2.5, 3, 3.5, 4, 4.5, 5, 5.5],
        [("pct_graduates", BLUE)],
        "%",
        rules=share_rules(m),
        label_year=1997,
    )
    passage(record, "precision", 514, 87, size=12, leading=17, color=MUTED)
    question, answer = copy["hinge"].split("? ", 1)
    record.line(42, 592, 111, 592, CAROLINA, 2.5)
    record.lines(631, *wrap(question + "?", 37), size=25, leading=29, font="s")
    record.text(42, 704, 33, answer, BLUE, "i")

    passage(decade, "decade", 88, 36, size=29, leading=32, face="s")
    passage(decade, "totals", 153, 75, size=12.8, leading=17)
    passage(decade, "biggest", 199, 78, size=12.8, leading=17)
    decade.chart(
        42,
        247,
        528,
        184,
        AWARDS_TITLE,
        d,
        [1980, 1985, 1990, 1995, 2000, 2005],
        [55000, 60000, 65000, 70000, 75000, 80000],
        [("graduates", BLUE), ("residents", RUST)],
        legend=[
            ("Public HS diplomas (left)", BLUE, 0),
            ("UNC in-state first-years (right)", RUST, 144),
        ],
        nineties=True,
        right_axis=AWARDS_RIGHT,
    )
    passage(decade, "smallest", 461, 92, size=12.6, face="b", color=BLUE)
    passage(decade, "faster", 510, 51, size=22, leading=25, face="s")
    passage(decade, "per100", 565, 82, size=12.4, leading=17)
    decade.table(
        638,
        [42, 388, 561],
        [
            ["Decade totals", "1980s", "1990s"],
            [
                "UNC in-state first-years",
                f"{m['entrants_8089']:,.0f}",
                f"{m['entrants_9099']:,.0f}",
            ],
            ["NC public HS diplomas", f"{m['public_80s']:,.0f}", f"{m['public_90s']:,.0f}"],
            ["UNC per 100 HS diplomas", f"{m['pooled_8089']:.2f}", f"{m['pooled_9099']:.2f}"],
        ],
        (3,),
        height=27,
        size=12.7,
    )

    passage(growth, "growth", 104, 37, size=29, leading=35, face="s")
    growth.table(
        204,
        [42, 343, 454, 561],
        [
            ["Graduating class", "1997", "2025", "Growth"],
            [
                "UNC in-state first-years",
                count(1997, "residents"),
                count(2025, "residents"),
                f"+{m['unc_change']:.1f}%",
            ],
            [
                "NC public ninth graders four years earlier",
                count(1997, "grade9"),
                count(2025, "grade9"),
                f"+{m['ninth_change']:.1f}%",
            ],
            [
                "NC public HS diplomas",
                count(1997, "graduates"),
                count(2025, "graduates"),
                f"+{m['grad_change']:.1f}%",
            ],
        ],
        (3,),
        height=40,
        size=12.6,
    )
    population, diplomas = copy["diplomas"].split(". ", 1)
    growth.text(42, 393, 22, population + ".", INK, "s")
    growth.text(42, 429, 28, diplomas, BLUE, "i")
    passage(growth, "finish", 468, 63, size=13.4, leading=20)
    growth.line(42, 572, 111, 572, CAROLINA, 2.5)
    passage(growth, "growth_question", 621, 38, size=26.5, leading=35, face="s")

    # These two topics used to share one crowded sheet. Keep both small plots
    # at their original scale and let the prose use the same leading as the rest.
    for j, line in enumerate(wrap(copy["graduation"], 34)):
        graduation.text(
            42, 93 + j * 34, 29, line, INK, "s", key=REPORT_URL + "#graduation-standards"
        )
    intro, rates = copy["on_time"].split(". ", 1)
    graduation.lines(162, *wrap(intro + ".", 77), size=13.3, leading=18)
    graduation.text(42, 215, 21.5, rates, BLUE, "i")
    passage(graduation, "dpi", 257, 37, size=12.3, leading=17)
    graduation.chart(
        286,
        257,
        284,
        96,
        "NC public students graduating within four years",
        d,
        [2006, 2010, 2015, 2020, 2026],
        [65, 70, 75, 80, 85, 90, 95],
        [("rate", BLUE)],
        "%",
    )
    graduation.lines(
        382,
        f"In 2026, {count(2026, 'on_time')} of {count(2026, 'cohort')} finished on time.",
        f"The rate rose {m['rate_gain']:.1f} percentage points from 2006.",
        size=12.5,
        leading=17,
        font="b",
        color=BLUE,
    )
    graduation.line(42, 440, RIGHT, 440)
    heading(graduation, "two", 489, 26)
    passage(graduation, "nces", 527, 39, size=12.3, leading=17)
    passage(graduation, "timing", 647, 77, size=13, leading=18)
    graduation.chart(
        286,
        527,
        284,
        91,
        "NC graduation rates and NCES estimates",
        d,
        [1991, 1997, 2006, 2016, 2026],
        [60, 70, 80, 90],
        [("afgr", AMBER), ("rate", BLUE)],
        "%",
        [
            ("NCES estimate", AMBER, 0),
            ("DPI four-year rate", BLUE, 137),
        ],
    )
    graduation.text(
        42,
        704,
        12,
        "The NCES estimates start in 1991. Gaps mark years missing from the federal tables.",
        MUTED,
    )

    passage(readiness, "diploma_share", 88, 40, size=24.5, leading=29, face="s")
    passage(readiness, "good_news", 146, 85, size=12, leading=16)
    passage(readiness, "thresholds", 205, 39, size=11.7, leading=16)
    readiness.text(286, 205, 10.3, "NC public graduates in the 2017 exhibit", INK, "b")
    left = 286.0
    groups = (
        ("both", "Met both standards", BLUE),
        ("below", "Below the GPA or ACT minimum", RUST),
    )
    for i, (group, label, color) in enumerate(groups):
        key = "readiness_" + group
        share = m[key + "_pct"]
        span = (RIGHT - 286) * share / 100
        readiness.box(left, 211, span, 8, color)
        left += span
        y = 234 + 19 * i
        readiness.box(286, y - 7, 7, 7, color)
        readiness.text(300, y, 10, label)
        readiness.text(520, y, 10, f"{m[key]:,.0f}", INK, "b", "end")
        readiness.text(RIGHT, y, 10, f"{share:.0f}%", INK, "b", "end")
        readiness.line(286, y + 5, RIGHT, y + 5)
    passage(readiness, "eligibility", 277, 48, x=286, size=10.5, leading=13, color=MUTED)
    readiness.line(42, 337, RIGHT, 337)
    passage(readiness, "same_class", 367, 51, size=19.8, leading=23, face="s", color=BLUE)
    passage(readiness, "fixed_entrants", 416, 96, size=11.6)
    readiness.text(42, 446, 10.8, "All NC public HS diplomas", BLUE, "b")
    readiness.text(
        286, 446, 10.3, "Graduates shown meeting NC College Readiness standards.", TEAL, "b"
    )
    class_size = count(2017, "residents")
    readiness.text(42, 476, 12.2, f"{class_size} ÷ {count(2017, 'graduates')}")
    readiness.text(257, 478, 24, pct(2017), BLUE, "b", "end")
    readiness.text(286, 476, 12.2, f"{class_size} ÷ about {m['readiness_both']:,.0f}")
    readiness.text(RIGHT, 478, 24, f"{m['readiness_per_both']:.2f}%", TEAL, "b", "end")
    passage(readiness, "ratio_gap", 507, 96, size=11.4, face="b")
    passage(readiness, "ratio_caution", 531, 90, size=11.4, leading=15, color=MUTED)
    readiness.box(42, 576, 528, 173, LIGHT)
    passage(readiness, "start_ninth", 600, 51, x=56, size=15.6, leading=18, face="s")
    passage(readiness, "pair_falls", 658, 87, x=56, size=11.5, leading=14)
    passage(readiness, "population_note", 707, 92, x=56, size=10.9, leading=14, color=MUTED)

    passage(scenario, "scenario", 79, 49, size=20.2, leading=22, face="s")
    passage(scenario, "hold", 122, 96, size=11.2, leading=14)
    scenarios = scenario_rows(d, m)
    scenario.text(42, 193, 10.1, "Scenario", MUTED)
    scenario.line(42, 200, RIGHT, 200, MUTED)
    for i, (label, factor, _) in enumerate(scenarios):
        baseline = 217 + i * 25
        scenario.text(42, baseline, 10.7, label, INK, "b")
        scenario.text(207, baseline, 10.3, factor, MUTED, "r", "end")
        scenario.line(42, baseline + 6, RIGHT, baseline + 6)
    for column, year in enumerate(SCENARIO_YEARS):
        start = 226 + column * 175
        center = start + 82
        scenario.text(center, 161, 13.5, f"Fall {year}", INK, "s", "middle")
        scenario.text(center, 175, 10.1, f"{count(year, 'residents')} at UNC", MUTED, "r", "middle")
        scenario.line(start, 181, start + 166, 181, MUTED)
        scenario.text(start + 73, 193, 10.1, "Group size", MUTED, "r", "end")
        scenario.text(start + 157, 193, 10.1, "UNC ratio", MUTED, "r", "end")
        for i, (_, _, key) in enumerate(scenarios):
            baseline = 217 + i * 25
            color = INK
            if year == 2026 and key == "modeled_grads_1997":
                scenario.box(start + 89, baseline - 13, 77, 18, SCENARIO_FILL)
                color = SCENARIO_GREEN
            elif year == 2026 and key == "modeled_gpa_act_2017":
                scenario.box(start + 89, baseline - 13, 77, 18, "#eee2f5")
                color = PURPLE
            scenario.text(
                start + 73,
                baseline,
                11.2,
                count(year, key),
                MUTED,
                "r",
                "end",
            )
            scenario.text(
                start + 157,
                baseline,
                11.7,
                pct(year, "pct_" + key),
                color,
                "b",
                "end",
            )
    scenario.line(43, 320, 43, 440, PURPLE, 2.5)
    passage(scenario, "green", 336, 76, x=56, size=14, face="b", color=PURPLE)
    passage(scenario, "exhibit_result", 357, 95, x=56, size=11.1, leading=14)
    passage(scenario, "exhibit_limit", 404, 95, x=56, size=11.1, leading=14)
    passage(scenario, "former", 457, 95, size=11.1, leading=14)
    scenario.chart(
        42,
        512,
        528,
        193,
        "UNC in-state first-years as a percentage of each comparison group",
        d,
        [1969, 1985, 1997, 2007, 2017, 2026],
        [2, 3, 4, 5, 6, 7, 8],
        [
            ("pct_graduates", BLUE),
            ("pct_modeled_grads_1997", AMBER),
            ("pct_modeled_grads_2017", SLATE),
            ("pct_modeled_grads_2026", RUST),
            ("pct_modeled_gpa_act_2017", PURPLE),
        ],
        "%",
        [
            ("Public HS diplomas", BLUE, 0),
            ("1997 rate", AMBER, 114),
            ("2017 rate", SLATE, 207),
            ("2026 rate", RUST, 301),
            (READINESS_LABEL, PURPLE, 398),
        ],
        dotted=("pct_graduates",),
        rules=(SCENARIO_GUIDE,),
    )
    passage(scenario, "limit", 731, 89, size=11.3, leading=15, color=MUTED)

    seats.text(42, 81, 21.5, copy["blaine"], BLUE, "i")
    seats.text(42, 101, 10, "Jim Blaine  /  Trustee", MUTED, "b", key="BLAINE")
    seats.chart(
        42,
        125,
        528,
        158,
        "Growth since fall 1970",
        p,
        [1970, 1980, 1990, 2000, 2010, 2025],
        [-20, 0, 20, 40, 60, 80],
        [("residents_growth", BLUE), ("ninth_growth", AMBER)],
        "%",
        [("UNC in-state first-years", BLUE, 0), ("NC public ninth graders", AMBER, 156)],
    )
    assessment, trend, growth_question = copy["state"].split(". ", 2)
    seats.lines(303, assessment + ".", trend + ".", size=11, leading=13)
    seats.text(42, 333, 11.1, growth_question, INK, "b")
    passage(seats, "both", 348, 99, size=11, leading=13)
    passage(seats, "context", 377, 95, size=11.3, face="b")
    passage(seats, "recent", 394, 107, size=10.2, leading=13, color=MUTED)
    seats.line(42, 418, RIGHT, 418)
    passage(seats, "lineup", 439, 53, size=18, leading=20, face="s")
    passage(seats, "seats", 476, 99, size=11, leading=13)
    seats.box(42, 499, 528, 49, LIGHT)
    passage(seats, "denominator_note", 513, 99, x=52, size=10.8, leading=13, color=BLUE)
    seats.chart(
        42,
        565,
        528,
        120,
        "UNC in-state first-years per 100 NC public ninth graders four years earlier",
        d,
        [1969, 1985, 1997, 2010, 2026],
        [2.0, 2.5, 3.0, 3.5, 4.0],
        [("pct_grade9", BLUE)],
        rules=aligned_rules(m),
    )
    seats.text(
        42,
        702,
        10.4,
        f"The figure was {figure(1997, 'pct_grade9'):.2f} in 1997, {figure(2025, 'pct_grade9'):.2f} in 2025 and {figure(2026, 'pct_grade9'):.2f} in 2026. The {m['grade9_years']:.0f}-year average was {m['grade9_average']:.2f}. Each year counts equally.",
        MUTED,
    )
    passage(seats, "means", 727, 68, size=12.4, leading=16, face="b", color=BLUE)

    passage(state, "answer", 75, 52, size=13.2, leading=19)
    passage(state, "pace", 118, 60, size=13.2, leading=19, face="b")
    state.text(42, 172, 28, copy["baseline"], BLUE, "i")
    state.line(42, 214, RIGHT, 214, CAROLINA, 2)
    state.items.append(
        f'<image x="239" y="256" width="134" height="153" href="data:image/svg+xml;base64,{well}"/>'
    )
    passage(state, "goal", 469, 33, size=26, leading=31, face="s")
    passage(state, "pride", 597, 57, size=17.5, leading=23, face="s", color=BLUE)

    draw_governance(governance, copy)
    heading(notes, "methods", 94, 32)
    heading(notes, "board", 139, 20.5)
    passage(notes, "example", 164, 87, size=11.9, leading=16)
    passage(notes, "possible", 205, 87, size=11.9, leading=16)
    notes.line(42, 283, RIGHT, 283)
    heading(notes, "estimate", 315, 20.5)
    passage(notes, "factors", 341, 92, size=11.9, leading=16)
    passage(notes, "math", 388, 79, size=11.9, leading=16)
    notes.line(42, 466, RIGHT, 466)
    heading(notes, "pace_question", 499, 20.5)
    passage(notes, "calculation", 524, 83, size=11.9, leading=16)
    passage(notes, "class_sizes", 579, 86, size=11.9, leading=16)
    passage(notes, "future", 617, 86, size=11.9, leading=16)
    notes.box(42, 651, 528, 101, LIGHT)
    passage(notes, "who", 672, 90, x=56, size=11.2, leading=15)

    heading(charts, "record", y=82, size=23)
    draw_diploma_history(charts, diploma_history(d))
    passage(charts, "bars", 487, 76, size=13, leading=18)
    charts.lines(
        539,
        "Divide annual public HS diplomas by that year’s graduation measure. Through 1990 this gives the",
        "ninth-grade count four years earlier. We use the federal estimate from 1991 to 2005 and the",
        "state’s four-year rate from 2006.",
        size=12,
        leading=17,
    )
    charts.box(42, 602, 528, 70, LIGHT)
    passage(charts, "bar_example", 628, 76, x=57, size=13.0, leading=18)
    passage(charts, "formula", 705, 74, size=12.2, leading=16)
    draw_sources(links)
    return "\n".join(sheet.svg() for sheet in pages)
