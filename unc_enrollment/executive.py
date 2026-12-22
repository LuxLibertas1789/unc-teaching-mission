"""The executive summary shares its copy, charts and source links across web and print."""

import re
from dataclasses import dataclass
from textwrap import wrap

from markupsafe import Markup, escape

from .analysis import val
from .benchmark import AWARDS_RIGHT, draw_governance
from .brief import AMBER, BLUE, INK, MUTED, RUST, TEAL, Series, Sheet
from .publication import CC0
from .sources import Source

# The plain text is also used for print. Add links only when rendering the web copy.
SECTIONS = {
    "growth": "same-fall",
    "population_growth:2025": "same-fall",
    "residents_growth:2025": "same-fall",
    "ninth_growth:2025": "same-fall",
    "norm": "rounding",
    "pct_graduates:1997": "history",
    "class_1984": "population",
    "graduates": "population",
    "rates": "graduates",
    "afgr:1997": "graduates",
    "rate:2006": "graduates",
    "rate:2017": "graduates",
    "standards": "graduation-standards",
    "readiness": "readiness",
    "ratio": "aligned",
    "periods": "aligned",
}


def linked_copy(copy: dict[str, str]) -> dict[str, str]:
    """Mark measured values in reading order. Fail the build if the copy drifts."""
    linked = copy.copy()

    def cite(key: str, pattern: str, *notes: str) -> None:
        text = copy[key]
        matches = list(re.finditer(pattern, text))
        parts = []
        end = 0
        for match, note in zip(matches, notes, strict=True):
            parts.append(escape(text[end : match.start()]))
            parts.append(
                Markup('<a class="stat" href="report.html#{}" data-evidence="{}">{}</a>').format(
                    SECTIONS[note], note, match.group()
                )
            )
            end = match.end()
        linked[key] = Markup("").join([*parts, escape(text[end:])])

    pct = r"[0-9.]+%"
    cite("growth_detail", pct, "population_growth:2025")
    cite("growth_result", pct, "residents_growth:2025", "ninth_growth:2025")
    cite("answer", r"5%(?=[.] Only)|[0-9]+ of [0-9]+ years", "norm", "norm")
    cite("basis", r"[0-9]+[.][0-9]+%?", "norm", "pct_graduates:1997")
    cite("dip_lead", "1984", "class_1984")
    cite("dip_peak_share", pct, "class_1984")
    cite("dip_detail", r"\d+\.\d+%|[0-9,]+(?= more)", *(["class_1984"] * 3))
    cite("dip_result", r"\d+,\d{3}|\d+(?= fewer)", *(["graduates"] * 4))
    cite("rates", r"have changed|fewer than 60%", "standards", "readiness")
    cite("rate_detail", pct, "afgr:1997", "rate:2006", "rate:2017")
    cite("ready", r"[0-9]+,[0-9]+", "readiness")
    cite("ready_result", pct, "readiness")
    cite("ready_benchmark", "large proportion", "readiness")
    cite(
        "ratio",
        r"[0-9]+[.][0-9]+|second-highest|Graduation rules change",
        "ratio",
        "ratio",
        "standards",
    )
    cite("decades", r"[0-9]+[.][0-9]+", "periods")
    return linked


# One explicit reference to a past 5% share per distinct appearance.
RECORD = {
    "lee_aug": "Aug. 9, 2024",
    "lee_oct": "Oct. 6, 2024",
    "lee": "Oct. 24, 2024",
    "reply25": "Jan. 22, 2025",
    "lee_jan": "Jan. 24, 2025",
    "lee_board": "Jan. 21, 2026",
}

GROUPS = {
    "NC high school graduates": {
        "G6970": "1969–70 · US Office of Education, table 9",
        "N98": "1971–96 · NCES, table 19",
        "W08": "1997–2005 · WICHE, NC table",
        "N10": "2006–08 · NCES, table 111",
        "W24": "2009–19 · WICHE, Knocking at the College Door, 11th edition · also ninth grade in fall 2008–22",
        "DPI12": "2020–25 · NC DPI, table 12.2",
    },
    "NC public ninth graders": {
        "ESE65": "1965 · NCES enrollment by grade",
        "G966": "1966 · Manpower Forecasts, table 10",
        "D96": "1990s · NCES, tables 40–41",
        "CCD2025": "2025 · NCES state membership",
    },
    "UNC–Chapel Hill in-state first-year enrollment": {
        "U1969": "1969 · NC Statistical Abstract, table LXI",
        "U1970": "1970 · NC Statistical Abstract, table 62 · add the two in-state enrollment columns",
        "U1984": "1984 · UNC System, table 67",
        "U1997": "1997 · UNC System, table 67",
        "U2026": "2026 · UNC System, table 4",
    },
    "NC college readiness in 2017": {
        "BOG2019": "UNC System, p. 23 · The GPA and ACT figures cover only part of the class and cannot establish admission eligibility.",
    },
    "Changes to NC high school graduation requirements": {
        "PTESTS": "2009 · NC ended the reading, math and computer skills competency tests.",
        "P10": "2010–11 · Five course exams still counted toward grades. Passing each exam separately was no longer required.",
        "P22": "2012 · The Future-Ready Core minimum rose from 21 to 22 credits for incoming ninth graders.",
        "P15": "2015–16 · NC adopted a ten-point grading scale. A D now began at 60.",
    },
    "Graduation rates, births and population": {
        "AF06": "NCES · estimated graduation rates",
        "CWEB": "NC DPI · four-year cohort rates",
        "BIRTH": "NC DPI · births by year",
        "POP": "U.S. Census Bureau · NC residents",
    },
    "Trustees and university leadership": {
        "RES": "Board of Trustees · Sept. 24, 2026 · historical comparison on page 1 and 2030 target on page 2",
        "JANBOT": "Lee Roberts · Jan. 21, 2026",
        "BLAINE": "Jim Blaine · The News & Observer",
    },
}


@dataclass
class Excerpt:
    words: str
    attribution: str
    source: str


@dataclass
class Summary:
    quotes: dict[str, Excerpt]
    copy: dict[str, str]
    charts: dict[str, str]
    sheets: str


def source_page(page: Sheet) -> None:
    page.text(42, 78, 26, "Data sources and public statements", font="s")
    page.text(
        42,
        98,
        10.7,
        "Selected tables and policy records. Each URL opens the source. Speaker credits and dates on page 1 link to remarks.",
    )
    y = 110
    for i, (heading, entries) in enumerate(GROUPS.items(), 1):
        page.line(42, y, 570, y)
        page.text(42, y + 16, 10, f"0{i}", BLUE, "b")
        page.text(65, y + 16, 14, heading, font="s")
        y += 17
        for key, label in entries.items():
            y += 12
            x = 203
            if i == 5:
                page.dot(46, y - 3, 1.9, BLUE)
            page.text(54 if i == 5 else 42, y, 9.9, label, key=key)
            if len(label) > 36 or len(page.sources[key].url) > 86:
                x = 54 if i == 5 else 42
                y += 10
            page.text(x, y, 9.1, page.sources[key].url, BLUE, key=key)
        y += 5
    page.study_links(y + 2)
    y += 30
    page.text(
        42,
        y + 18,
        9.4,
        "The web summary links every year’s data to the full source register.",
        BLUE,
        "b",
    )
    page.text(570, y + 18, 9.4, "Independent analysis · CC0 1.0", BLUE, "b", "end", CC0)
    page.text(
        42,
        y + 32,
        9.1,
        "WICHE data and adaptations © WICHE · Knocking at the College Door (2008 and Lane, Falkenstern & Bransberger, 2024).",
        MUTED,
    )
    page.text(
        42,
        y + 44,
        9.1,
        "NC rows aligned by year and converted to ratios · CC BY-NC-SA 4.0. Other third-party terms apply.",
        BLUE,
        key="https://creativecommons.org/licenses/by-nc-sa/4.0/",
    )


def executive(
    d: Series,
    pop: Series,
    m: dict[str, float],
    sources: dict[str, Source],
    quotes: dict[str, dict[str, str]],
    governance: dict[str, str],
) -> Summary:
    def sheet(title: str, number: int) -> Sheet:
        return Sheet(title, number, sources, edition="DECEMBER 2026", pages=4, branded=True)

    a, b = sheet("Executive summary", 1), sheet("Measuring access", 2)
    c, index = sheet("Trustee responsibilities", 3), sheet("Sources", 4)
    excerpts: dict[str, Excerpt] = {}
    copy: dict[str, str] = {}
    charts: dict[str, str] = {}

    def quote(page: Sheet, y: int, key: str, attr: str, width: int = 88) -> None:
        row = quotes[key]
        words = row["quote"]
        if key == "return_to_norm":
            words = words.split(", the University")[0] + " …"
        item = Excerpt(f"“{words}”", attr, row["source_id"])
        excerpts[key] = item
        lines = wrap(item.words, width)
        for j, line in enumerate(lines):
            page.text(54, y + j * 15, 12.6, line, INK, "i", key=item.source)
        end = y + len(lines) * 15
        page.text(54, end, 9.8, attr, BLUE, "b", key=item.source)
        page.line(43, y - 9, 43, end + 1, "#4b9cd3", 2.2)

    def paragraph(
        page: Sheet,
        key: str,
        y: int,
        *lines: str,
        x: int = 42,
        size: float = 11.6,
        leading: float = 15,
        font: str = "r",
        color: str = INK,
    ) -> None:
        copy[key] = " ".join(lines)
        page.lines(y, *lines, x=x, size=size, leading=leading, font=font, color=color)

    def figure(
        page: Sheet,
        key: str,
        y: int,
        title: str,
        table: Series,
        years: list[int],
        ticks: list[float],
        series: list[tuple[str, str]],
        legend: tuple[tuple[str, str, float], ...] = (),
        suffix: str = "",
        height: int = 128,
    ) -> None:
        start = len(page.items)
        page.chart(
            315,
            y,
            251,
            height,
            title,
            table,
            years,
            ticks,
            series,
            suffix,
            legend,
            nineties=key == "graduates",
            right_axis=AWARDS_RIGHT if key == "graduates" else None,
        )
        charts[key] = (
            f'<svg role="img" aria-label="{title}" viewBox="311 {y - 12} 261 {height + 15}">'
            + "".join(page.items[start:])
            + "</svg>"
        )

    paragraph(a, "title", 78, "Is UNC falling behind on its teaching mission?", font="s", size=23)
    paragraph(
        a,
        "growth",
        112,
        "Has UNC kept pace with NC population growth?",
        font="s",
        size=19,
        color=BLUE,
    )
    quote(a, 137, "blaine", "Trustee Jim Blaine · The News & Observer, Sept. 24, 2026")
    paragraph(
        a,
        "growth_detail",
        184,
        f"North Carolina’s total population grew {m['population_long']:.1f}%",
        "from 1970 to 2025. By that measure, Blaine is",
        "right. But the claim falls apart for the high",
        "school population.",
    )
    paragraph(
        a,
        "growth_result",
        249,
        "Over the same 55 years, UNC’s in-state",
        f"first-year class grew {val(pop, 2025, 'residents_growth'):.1f}%, while public",
        f"ninth grade grew just {m['ninth_long']:.1f}%.",
        font="b",
    )
    figure(
        a,
        "growth",
        177,
        "Growth since fall 1970 · same fall each year",
        pop,
        [1970, 1980, 1990, 2000, 2010, 2025],
        [-20, 0, 20, 40, 60, 80],
        [("residents_growth", BLUE), ("ninth_growth", AMBER)],
        (("UNC in-state first-years", BLUE, 0), ("NC public ninth graders", AMBER, 124)),
        "%",
        height=118,
    )
    a.line(42, 306, 570, 306)
    paragraph(
        a, "norm", 332, "Was 5% of graduates ever a “Historic Norm”?", font="s", size=19, color=BLUE
    )
    quote(a, 354, "lee_oct", "Chancellor Lee Roberts · Chapelboro interview, Oct. 6, 2024")
    quote(
        a, 391, "return_to_norm", "UNC–Chapel Hill Board of Trustees · Resolution, Sept. 24, 2026"
    )
    paragraph(
        a,
        "distinction",
        441,
        "Roberts repeatedly cites a historical anomaly. The trustees call it a “historic norm.”",
        font="b",
        size=13,
    )
    paragraph(
        a,
        "basis",
        460,
        f"“About 5%” fairly describes 1997. Across 1969–2025, Carolina averaged {m['diploma_average']:.2f} in-state first-years",
        f"per 100 North Carolina public high school graduates. The 1997 figure of {val(d, 1997, 'pct_graduates'):.2f} was the high point in that record.",
        size=10.8,
        leading=14,
    )
    paragraph(
        a,
        "answer",
        491,
        f"No year reached 5%. Only {m['rounds_to_five']:.0f} of {m['diploma_years']:.0f} years round up to 5%.",
        size=12,
        font="b",
    )
    paragraph(
        a,
        "coverage",
        505,
        "Including private and home school graduates would lower the ratio further.",
        size=10.8,
    )
    paragraph(
        a,
        "count",
        523,
        "Roberts cited a past share of about 5% at least six times. Click a date to read or hear his remarks.",
        size=10.8,
        font="b",
    )
    for j, (key, date) in enumerate(RECORD.items()):
        x = 42 + 89 * j
        a.text(x, 538, 10.6, date, BLUE, key=quotes[key]["source_id"])
        a.line(x, 540, x + 59, 540, BLUE, 0.45)
    a.line(42, 550, 570, 550)
    paragraph(
        a,
        "peak",
        576,
        "Why did UNC’s enrollment as a percentage",
        "of high school graduates peak in the 1990s?",
        leading=21,
        size=19,
        font="s",
        color=BLUE,
    )
    quote(
        a,
        621,
        "three_decades",
        "UNC–Chapel Hill Board of Trustees · Resolution, Sept. 24, 2026",
        89,
    )
    quote(
        a,
        708,
        "lee_board",
        "Chancellor Lee Roberts · Board of Trustees committee, Jan. 21, 2026",
        70,
    )
    paragraph(
        a,
        "share",
        765,
        "UNC’s share rose from the 1980s to the 1990s even as it enrolled fewer in-state first-years.",
        font="b",
        size=12.6,
    )
    paragraph(b, "dip", 74, "1. Fewer high school graduates", font="s", size=17)
    paragraph(
        b,
        "dip_lead",
        92,
        "Carolina enrolled more North Carolinians as",
        "first-years in 1984 than in any year of the 1990s.",
        leading=12.5,
        font="b",
    )
    paragraph(b, "dip_peak", 120, "UNC came closest to 5% in 1997, at")
    paragraph(b, "dip_peak_share", 120, f"{val(d, 1997, 'pct_graduates'):.2f}%.", x=217, font="b")
    more_first_years = val(d, 1984, "residents") - val(d, 1997, "residents")
    more_graduates = val(d, 1984, "graduates") - val(d, 1997, "graduates")
    paragraph(
        b,
        "dip_detail",
        133,
        f"In 1984, UNC enrolled {more_first_years:,.0f} more in-state first-years",
        f"than in 1997, yet its share was only {val(d, 1984, 'pct_graduates'):.2f}% because",
        f"NC public high schools had {more_graduates:,.0f} more graduates.",
        leading=12.5,
    )
    paragraph(
        b,
        "dip_result",
        173,
        "UNC got closer to 5% in the 1990s because",
        f"NC public schools awarded {m['fewer_diplomas']:,.0f} fewer",
        "diplomas than in the 1980s. UNC enrolled",
        f"{m['entrants_9099']:,.0f} in-state first-years, {m['entrants_8089'] - m['entrants_9099']:,.0f} fewer than",
        f"the {m['entrants_8089']:,.0f} it had already served in the 1980s.",
        leading=12,
        font="b",
    )
    figure(
        b,
        "graduates",
        74,
        "NC graduates and UNC enrollment · 1990s shaded",
        d,
        [1980, 1985, 1990, 1995, 2000, 2005],
        [55000, 60000, 65000, 70000, 75000, 80000],
        [("graduates", BLUE), ("residents", RUST)],
        (("Public HS diplomas (left)", BLUE, 0), ("UNC in-state first-years (right)", RUST, 117)),
        height=140,
    )

    paragraph(
        b,
        "rates",
        241,
        "2. Since 2000, NC’s high school graduation standards have changed. More",
        "students graduate, but fewer than 60% are college-ready by NC standards.",
        size=14.8,
        font="s",
        leading=20,
    )
    paragraph(
        b,
        "rate_detail",
        283,
        f"NC’s estimated graduation rate was {val(d, 1997, 'afgr'):.1f}% in",
        "1997. Its official four-year rate rose from",
        f"{val(d, 2006, 'rate'):.1f}% in 2006 to {val(d, 2017, 'rate'):.1f}% in 2017. NC dropped",
        "several testing requirements while raising",
        "the number of credits required to graduate.",
        leading=13.5,
    )
    figure(
        b,
        "rates",
        280,
        "NC public high school graduation rates",
        d,
        [1991, 2000, 2006, 2017, 2026],
        [60, 70, 80, 90],
        [("afgr", AMBER), ("rate", BLUE)],
        (("NCES estimate", AMBER, 0), ("NC DPI four-year rate", BLUE, 108)),
        "%",
        height=92,
    )
    paragraph(
        b,
        "ready",
        354,
        f"Of the roughly {m['readiness_total']:,.0f} public graduates in the",
        "UNC System’s 2017 exhibit,",
        leading=12,
        size=11.3,
    )
    lead = f"only {m['readiness_both_pct']:.0f}% met both"
    b.text(174.5, 366, 11.3, lead, font="b")
    paragraph(
        b,
        "ready_result",
        378,
        "the GPA and ACT cutoffs under the",
        "Minimum Admissions Requirements for",
        "every university in the UNC System.",
        leading=12,
        size=11.3,
        font="b",
    )
    copy["ready_result"] = f"{lead} {copy['ready_result']}"
    paragraph(
        b,
        "ready_benchmark",
        414,
        "The Trustees and Chancellor’s future",
        "enrollment target calculation includes the large",
        "proportion of HS graduates who do not meet",
        "NC’s minimum college admission requirements.",
        font="b",
        leading=12,
        size=11.1,
    )
    start = len(b.items)
    b.text(
        315,
        392,
        10.25,
        f"2017 exhibit · Weighted GPA {m['readiness_gpa_min']} and ACT {m['readiness_act_min']:.0f}",
        INK,
        "b",
        key="BOG2019",
    )
    bar_x = 315.0
    for group, label, color in (
        ("both", "Met both minimums", TEAL),
        ("below", "Below one or both", RUST),
    ):
        share = m[f"readiness_{group}_pct"]
        width = 251 * share / 100
        b.box(bar_x, 401, width, 24, color)
        b.text(bar_x + width / 2, 418, 15, f"{share:.0f}%", "#ffffff", "b", "middle")
        b.text(bar_x + width / 2, 438, 9.5, label, color, "b", "middle")
        bar_x += width
    charts["readiness"] = (
        f'<svg role="img" aria-label="2017 UNC System exhibit. {m["readiness_both_pct"]:.0f}% met both GPA and ACT minimums. {m["readiness_below_pct"]:.0f}% fell below one or both." viewBox="311 380 261 62">'
        + "".join(b.items[start:])
        + "</svg>"
    )
    b.line(42, 459, 570, 459)
    paragraph(
        b,
        "question",
        484,
        "A more consistent benchmark: How does UNC’s in-state first-year",
        "class compare with NC’s ninth-grade class four years earlier?",
        size=16.8,
        leading=22,
        font="s",
        color=BLUE,
    )
    paragraph(
        b,
        "ratio",
        530,
        f"UNC enrolled {val(d, 2026, 'pct_grade9'):.2f} in-state first-years in 2026",
        "per 100 NC public ninth graders four falls",
        "earlier, the second-highest ratio since 1969.",
        "Graduation rules change. Counting ninth",
        "graders in NC public schools gives us a steadier",
        "estimate of how many North Carolinians are",
        "reaching college age four years later.",
        leading=13,
    )
    paragraph(
        b,
        "decades",
        625,
        f"The 2020–26 average of {m['grade9_mean_2020_2026']:.2f} exceeds",
        "the average for each of the five full",
        "decades from 1970 through 2019.",
        font="b",
    )
    figure(
        b,
        "ratio",
        530,
        "In-state first-years per 100 public ninth graders",
        d,
        [1969, 1980, 1990, 2000, 2010, 2026],
        [2.0, 2.2, 2.4, 2.6, 2.8, 3.0, 3.2],
        [("pct_grade9", BLUE)],
        height=127,
    )
    b.line(42, 669, 570, 669)
    paragraph(
        b,
        "mission",
        700,
        "By this measure, Carolina has kept pace with the 1990s.",
        font="s",
        size=19.5,
    )
    paragraph(
        b,
        "pride",
        724,
        f"From 2020 through 2026, Carolina averaged {m['grade9_mean_2020_2026']:.2f} in-state first-years",
        "per 100 NC public ninth graders four years earlier.",
        f"The 1990s averaged {m['grade9_mean_1990_1999']:.2f}.",
        font="s",
        color=BLUE,
        size=15.5,
        leading=18,
    )
    draw_governance(c, governance)
    source_page(index)
    return Summary(excerpts, copy, charts, a.svg() + b.svg() + c.svg() + index.svg())
