"""Shared vector layout for the print view and the downloadable PDF."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from html import escape

from .analysis import Row, ninth_ratios, val
from .publication import CC0, PUBLIC_URL, REPOSITORY_URL, STUDY_LINKS
from .sources import Source

INK, MUTED, BLUE, TEAL, RUST = "#13294b", "#5b6670", "#2c5080", "#006d6a", "#ae4524"
RULE, LIGHT = "#b7d7ed", "#edf5fb"
LEFT, RIGHT = 42, 570
AMBER = "#966000"
DOTS, DASHES = "0.1 3.5", "5 3"
type Series = dict[int, Row]


@dataclass(frozen=True)
class RightAxis:
    """One series uses the right scale. Both axes share a zero and grid lines."""

    key: str
    ratio: float


@dataclass(frozen=True)
class ReferenceLine:
    level: float
    color: str
    label: str = ""
    anchor: str = "start"
    label_fraction: float = 0.5
    print_above: bool = False


class Sheet:
    """Point coordinates on US Letter. Only simple shapes, selectable text and links."""

    def __init__(
        self,
        section: str,
        number: int,
        sources: dict[str, Source],
        *,
        edition: str = "16 DEC 2026",
        pages: int = 6,
        branded: bool = False,
    ) -> None:
        self.items: list[str] = []
        self.branded = branded
        self.sources = sources
        self.label = section
        title = "UNC–CHAPEL HILL    /    " + section.upper()
        folio = f"{edition}      •      {number} / {pages}"
        if branded:
            self.text(LEFT, 34, 9.6, title, INK, "b")
            self.text(RIGHT, 34, 9.6, folio, BLUE, "b", "end")
            self.line(LEFT, 45, RIGHT, 45, RULE, 0.9)
            self.line(LEFT, 45, 126, 45, "#4b9cd3", 2.6)
        else:
            self.text(42, 37, 8.5, title, BLUE, "b")
            self.text(570, 37, 8.5, folio, BLUE, "b", "end")
            self.line(42, 46, 570, 46, INK, 1.2)

    def text(
        self,
        x: float,
        y: float,
        size: float,
        s: str,
        color: str = INK,
        font: str = "r",
        anchor: str = "start",
        key: str = "",
    ) -> None:
        family = (
            "Georgia, Times New Roman, serif" if font == "s" else "Helvetica, Arial, sans-serif"
        )
        style = ""
        if self.branded and font in ("s", "i"):
            family = "'Source Serif 4', Georgia, serif"
            font = "italic" if font == "i" else "regular"
            if font == "italic":
                style = 'font-style="italic" '
        elif self.branded:
            family = "Open Sans, Arial, sans-serif"
            size = round(size * 0.91, 2)
        weight = 700 if font == "b" else 400
        el = (
            f'<text x="{x}" y="{y}" font-size="{size}" font-family="{family}" '
            f'font-weight="{weight}" text-anchor="{anchor}" fill="{color}" '
            f'{style}data-face="{font}">{escape(s)}</text>'
        )
        if key:
            link = self.sources[key].url if key in self.sources else key
            if not link.startswith(("https://", "./")):
                raise KeyError(key)
            el = f'<a href="{escape(link)}">{el}</a>'
        self.items.append(el)

    def study_links(self, top: float) -> None:
        """Keep the repository address readable on paper as well as clickable."""
        self.box(LEFT, top, RIGHT - LEFT, 26, LIGHT)
        address = REPOSITORY_URL.removeprefix("https://")
        if len(address) > 49:
            address = "View the project on GitHub"
        self.text(52, top + 17, 11.2, address, INK, "b", key=REPOSITORY_URL)
        for x, (label, url) in zip((338, 408, 494), STUDY_LINKS.items(), strict=True):
            self.text(x, top + 17, 11.2, label, BLUE, "b", key=url)

    def lines(
        self,
        y: float,
        *lines: str,
        x: float = LEFT,
        size: float = 11,
        leading: float = 14.7,
        color: str = INK,
        font: str = "r",
    ) -> None:
        for j, s in enumerate(lines):
            self.text(x, y + j * leading, size, s, color, font)

    def line(
        self,
        x: float,
        y: float,
        x1: float,
        y1: float,
        c: str = RULE,
        w: float = 0.65,
        *,
        dash: str = "",
    ) -> None:
        pattern = f' stroke-dasharray="{dash}"' if dash else ""
        if dash == DOTS:
            pattern += ' stroke-linecap="round"'
        self.items.append(
            f'<line x1="{x}" y1="{y}" x2="{x1}" y2="{y1}" stroke="{c}" stroke-width="{w}"{pattern}/>'
        )

    def box(self, x: float, y: float, w: float, h: float, c: str) -> None:
        self.items.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}"/>')

    def dot(self, x: float, y: float, r: float, c: str) -> None:
        self.items.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}"/>')

    def chart(
        self,
        x: float,
        y: float,
        w: float,
        h: float,
        title: str,
        table: Series,
        years: list[int],
        ticks: Sequence[float],
        series: Sequence[tuple[str, str]],
        suffix: str = "",
        legend: Sequence[tuple[str, str, float]] = (),
        *,
        rules: Sequence[ReferenceLine] = (),
        nineties: bool = False,
        dotted: Sequence[str] = (),
        label_year: int | None = None,
        right_axis: RightAxis | None = None,
    ) -> None:
        self.text(x, y, 10.25, title, INK, "b")
        dotted_colors = {color for key, color in series if key in dotted}
        right_color = dict(series)[right_axis.key] if right_axis else None

        def pattern(color: str) -> str:
            if color == right_color:
                return DASHES
            if color == AMBER:
                # Short dashes stay visible even between two adjacent annual markers.
                return "2.4 1.8" if w < 300 else "4 3"
            return DOTS if color in dotted_colors else ""

        for label, c, offset in legend:
            self.line(
                x + offset,
                y + 13,
                x + offset + 12,
                y + 13,
                c,
                2.3,
                dash=pattern(c),
            )
            self.text(x + offset + 16, y + 16, 8.6, label, c, "b")
        left = x + (36 if right_axis else 30)
        right = x + w - (36 if right_axis else 8)
        base = y + h - 15
        top = y + (28 if legend else 16)

        def px(i: float) -> float:
            return round(left + (right - left) * (i - years[0]) / (years[-1] - years[0]), 2)

        def py(v: float) -> float:
            if not ticks[0] <= v <= ticks[-1]:
                raise ValueError((title, v))
            return round(base - (base - top) * (v - ticks[0]) / (ticks[-1] - ticks[0]), 2)

        if nineties:
            start = px(max(years[0], 1989.5))
            end = px(min(years[-1], 1999.5))
            if end > start:
                self.box(start, top, end - start, base - top, "#f9e8d7")
        for v in ticks:
            self.line(left, py(v), right, py(v), RULE if v != ticks[0] else "#91aab6")
            if right_axis and right_color:
                self.text(left - 5, py(v) + 2.8, 8.4, f"{v:,.0f}", series[0][1], "b", "end")
                label = f"{v * right_axis.ratio:,.0f}"
                self.text(right + 5, py(v) + 2.8, 8.4, label, right_color, "b")
                continue
            label = f"{v // 1000}k" if v >= 1000 else f"{v}{suffix}"
            self.text(left - 5, py(v) + 2.8, 8.4, label, MUTED, "r", "end")
        for i in years:
            self.text(px(i), base + 12.5, 8.4, str(i), MUTED, "r", "middle")
        for rule in rules:
            level = py(rule.level)
            self.line(left, level, right, level, rule.color, 1.1, dash=DASHES)
            if rule.label:
                # Keep the text clear of the annual series, including its 1997 peak.
                position = {
                    "start": left + 3,
                    "middle": left + (right - left) * rule.label_fraction,
                    "end": right - 3,
                }
                baseline = level - 4
                if rule.anchor == "middle":
                    baseline = level + (-7 if rule.print_above else 10)
                    self.box(position["middle"] - 54, baseline - 8, 108, 11, "#ffffff")
                self.text(
                    position[rule.anchor], baseline, 9, rule.label, rule.color, "b", rule.anchor
                )
        for key, c in series:
            last: tuple[float, float] | None = None
            secondary = right_axis is not None and right_axis.key == key
            dash = pattern(c)
            for i in range(years[0], years[-1] + 1):
                obs = table[i][key]
                if not isinstance(obs, (float, int)):
                    last = None
                    continue
                a = px(i)
                b = py(obs / right_axis.ratio if right_axis and secondary else obs)
                if last is not None:
                    self.line(*last, a, b, c, 1.55, dash=dash)
                if key == "annual_registration":
                    self.dot(a, b, 3.1, c)
                    self.dot(a, b, 1.6, "#ffffff")
                elif i == label_year:
                    self.line(a, b, a + 12, b - 13, c, 0.95)
                    self.text(a + 15, b - 10, 9.5, f"{i} · {obs:.2f}{suffix}", c, "b")
                    self.dot(a, b, 2.5, c)
                else:
                    self.dot(a, b, 1.95 if i in {years[0], years[-1]} or last is None else 1.22, c)
                last = (a, b)

    def table(
        self,
        y: float,
        cols: list[float],
        rows: list[list[str]],
        focus: tuple[int, ...] = (),
        height: float = 20,
        size: float = 10,
    ) -> None:
        for j, row in enumerate(rows):
            base = y + j * height
            inset = 9 if self.branded else 0
            if j in focus:
                self.box(LEFT, base - height * 0.7, RIGHT - LEFT, height, LIGHT)
                if self.branded:
                    self.box(LEFT, base - height * 0.7, 2.5, height, "#4b9cd3")
            for i, (x, s) in enumerate(zip(cols, row, strict=True)):
                self.text(
                    x + inset if not i else x,
                    base,
                    size if j else size - 0.6,
                    s,
                    (BLUE if j in focus else INK) if j else MUTED,
                    "b" if j == 0 or i == 0 or j in focus else "r",
                    "end" if i else "start",
                )
            self.line(LEFT, base + height * 0.3, RIGHT, base + height * 0.3, INK if not j else RULE)

    def note(self, y: int, items: Sequence[tuple[int, str, str]]) -> None:
        for x, label, key in items:
            self.text(x, y, 8.3, label, BLUE if key else MUTED, "r", "start", key)

    def svg(self) -> str:
        return (
            f'<svg class="sheet" viewBox="0 0 612 792" xmlns="http://www.w3.org/2000/svg" '
            f'role="img" aria-label="{escape(self.label)}">\n' + "\n".join(self.items) + "\n</svg>"
        )


def opening_page(d: Series, m: dict[str, float], sources: dict[str, Source]) -> Sheet:
    """The same comparison, observed years and equal-year average as the web opening."""
    page = Sheet("Resident enrollment", 1, sources)
    page.text(LEFT, 87, 32, "Has Carolina fallen behind?", INK, "s")
    page.text(LEFT, 112, 12.5, "“We just have not kept pace with the state’s growth.”", BLUE, "b")
    page.text(363, 112, 10, "Trustee Jim Blaine", BLUE, key="BLAINE")
    page.lines(
        134,
        "UNC’s trustees want Carolina to enroll 5% of North Carolina’s high school graduates by 2030.",
        "What if we start counting in ninth grade?",
        size=11.5,
        leading=15,
    )
    page.line(LEFT, 164, RIGHT, 164, INK)
    page.text(LEFT, 185, 14, "Start with 100 public ninth graders", INK, "b")
    page.text(
        LEFT,
        201,
        9.5,
        "Public HS diplomas four years later; blue blocks show UNC first-years separately.",
        MUTED,
    )
    for idx, (year, diplomas) in enumerate(((1997, 61.34), (2025, 80.28))):
        y = 212 + idx * 43
        page.text(LEFT, y + 11, 10, str(year), INK, "b")
        page.box(83, y, 470, 14, "#dfe6e9")
        page.box(83, y, 4.7 * diplomas, 14, "#879ead")
        page.text(89, y + 10, 9.5, f"{diplomas:.0f} HS diplomas", INK, "b")
        page.box(83, y + 21, 14.1, 7, "#4b9cd3")
        page.text(
            103,
            y + 28,
            9,
            f"{ninth_ratios(d)[year]:.2f} UNC first-years per 100 earlier ninth graders; {val(d, year, 'pct_graduates'):.2f} per 100 HS diplomas",
            INK,
        )
    page.lines(
        305,
        "Smaller share of HS diplomas, roughly the same share of earlier ninth graders. These are not matched students.",
        "Neither ratio tells us who qualified, applied or was offered admission.",
        size=9.2,
        leading=11,
        color=MUTED,
    )
    page.box(LEFT, 325, RIGHT - LEFT, 60, "#f4f7f9")
    page.text(49, 337, 9.5, "College readiness is a separate question", INK, "b")
    page.lines(
        348,
        "A 2019 UNC System exhibit plots ~92,000 public graduates in 2017: ~53k (58%) met GPA 2.5 and ACT 17,",
        "~16k (17%) met GPA only, and ~23k (25%) fell below GPA. A separate report lists 103,927 graduates.",
        "The ~12k gap is unexplained. The exhibit does not establish full eligibility or UNC–Chapel Hill competitiveness.",
        x=49,
        size=8.6,
        leading=10,
        color=MUTED,
    )
    page.text(
        49,
        379,
        8.3,
        "2019 exhibit",
        BLUE,
        key="https://www.northcarolina.edu/apps/bog/doc.php?code=bog&id=62842#page=23",
    )
    page.text(
        119,
        379,
        8.3,
        "Separate graduate count",
        BLUE,
        key="https://www.northcarolina.edu/apps/bog/doc.php?code=bog&id=68194#page=23",
    )
    page.text(
        237, 379, 8.3, "No historical comparison of readiness is available in the exhibit.", MUTED
    )
    page.text(
        LEFT,
        390,
        12.6,
        "UNC in-state first-years per 100 NC public ninth graders four years earlier",
        INK,
        "b",
    )
    ratios = ninth_ratios(d)
    first, last = min(ratios), max(ratios)
    left, right, bottom = 61, 511, 539
    scale = 134 / 3.5
    step = (right - left) / (last - first + 1)
    for tick in range(4):
        level = bottom - scale * tick
        page.line(left, level, right, level)
        page.text(left - 7, level + 3, 9.5, str(tick), MUTED, "r", "end")
    for year, value in ratios.items():
        if not 0 <= value <= 3.5:
            raise ValueError("Review the opening chart scale")
        mid = left + (year - first + 0.5) * step
        height = value * scale
        page.box(
            mid - step * 0.41, bottom - height, step * 0.82, height, INK if year == last else BLUE
        )
        if year in (first, 1985, 1997, 2005, 2015, last):
            page.text(mid, bottom + 14, 9, str(year), MUTED, "r", "middle")
    avg_y = bottom - scale * m["grade9_average"]
    page.line(left, avg_y, right, avg_y, "#ffffff", 3.5)
    page.line(left, avg_y, right, avg_y, RUST, 2, dash=DASHES)
    page.text(519, avg_y - 3, 9.4, "Average", RUST, "b")
    page.text(519, avg_y + 12, 14, f"{m['grade9_average']:.2f}", RUST, "b")
    page.lines(
        574,
        f"Every year since 2020 is above the average. The line gives each year from {first} through {last} equal weight.",
        "The bars compare class sizes. UNC residents can also come from private schools, home schools and earlier classes.",
        size=9.4,
        leading=12,
        color=MUTED,
    )
    page.box(LEFT, 600, RIGHT - LEFT, 104, INK)
    page.lines(
        620,
        "In both 1997 and 2025, UNC enrolled about three in-state first-years for every 100 students",
        f"in NC public ninth grade four years earlier, above the {m['grade9_years']:.0f}-year average of {m['grade9_average']:.2f}.",
        f"Yet per 100 public high school graduates, that number fell from {val(d, 1997, 'pct_graduates'):.2f} to {val(d, 2025, 'pct_graduates'):.2f}.",
        x=56,
        size=11.3,
        leading=16,
        color="#ffffff",
    )
    page.text(56, 687, 25, "How can both be true?", "#ffffff", "b")
    page.line(LEFT, 716, RIGHT, 716)
    page.note(
        732,
        [
            (42, "Trustees’ target", "RES2"),
            (118, "NC population", "POP"),
            (191, "Ninth grade, 1993", "D96"),
            (278, "2021", "W24"),
            (316, "UNC, 1997", "U1997"),
            (377, "2025", "U2025"),
            (415, "Public graduates, 1997", "W08"),
            (520, "2025", "DPI12"),
        ],
    )
    page.note(
        749,
        [
            (42, "Annual counts", PUBLIC_URL + "annual.csv"),
            (119, "Source notes", PUBLIC_URL + "ninth-grade.html#sources"),
            (192, "Resolution", "RES"),
            (255, "UNC, 2026", "U2026"),
            (322, "Ninth grade, 2022", "CCD2022"),
            (398, "1965", "ESE65"),
            (423, "1966", "G966"),
            (448, "1967", "ESE67"),
            (473, "1972", "ESE72"),
            (500, "Source register", PUBLIC_URL + "sources.csv"),
        ],
    )
    return page


def class_page(d: Series, sources: dict[str, Source]) -> Sheet:
    """Stack diploma counts and the residual. UNC has a separate scale and population."""
    page = Sheet("The size of the high school class", 5, sources)
    orange, sky, sand = "#b63b11", "#79b6d9", "#e0d9cc"
    page.text(LEFT, 82, 25, "About three UNC first-years per 100 ninth graders", INK, "s")
    page.lines(
        105,
        "Use the NC public ninth-grade census four falls before UNC entry. Between 1997 and 2025,",
        f"public HS diplomas rose from {val(d, 1997, 'pct_graduates_of_grade9'):.1f} to {val(d, 2025, 'pct_graduates_of_grade9'):.1f} per 100. UNC enrolled {val(d, 1997, 'pct_grade9'):.2f} and {val(d, 2025, 'pct_grade9'):.2f} NC residents.",
        "The two sets of bars use the same denominator. Neither set tracks individual students into college.",
        size=10.8,
    )
    for x, title, color in [
        (42, "Annual public HS diplomas", sky),
        (185, "Gap to fall ninth-grade count", sand),
        (375, "UNC residents shown separately", orange),
    ]:
        page.box(x, 155, 10, 10, color)
        page.text(x + 14, 163.5, 8.9, title, INK, "b")
    first, last = min(d), max(d)
    left, right = 74, 560
    step = (right - left) / (last - first + 1)
    ticks = (first, 1985, 1997, 2006, 2012, 2019, last)
    for top, bottom, scale in [(183, 381, 100), (435, 501, 4)]:
        height = bottom - top
        for tick in range(0, 101, 20) if scale == 100 else (0, 2, 4):
            py = bottom - height * tick / scale
            page.line(left, py, right, py)
            page.text(left - 6, py + 3, 8.5, f"{tick}%", MUTED, "r", "end")
        for year in range(first, last + 1):
            mid = left + (year - first + 0.5) * step
            if year in ticks:
                page.text(
                    mid,
                    bottom + 13,
                    8.5,
                    str(year),
                    INK if year in (1997, 2025) else MUTED,
                    "b" if year in (1997, 2025) else "r",
                    "middle",
                )
            key = "pct_graduates_of_grade9" if scale == 100 else "pct_grade9"
            if d[year][key] is None:
                continue
            amount = height * val(d, year, key) / scale
            if not 0 <= amount <= height:
                raise ValueError("Review class-size scale")
            bar_left, width = mid - 0.425 * step, 0.85 * step
            if scale == 100:
                page.box(bar_left, top, width, height - amount, sand)
                page.box(bar_left, bottom - amount, width, amount, sky)
            else:
                page.box(bar_left, bottom - amount, width, amount, orange)
    page.text(LEFT, 418, 11, "UNC resident first-years per 100 earlier ninth graders", orange, "b")
    page.text(RIGHT, 418, 9.1, "Separate 0–4% scale", MUTED, "r", "end")
    page.table(
        539,
        [43, 194, 292, 365, 465, 569],
        [
            [
                "UNC fall",
                "Grade 9 (fall)",
                "Public HS diplomas",
                "Gap",
                "NC first-years",
                "UNC per 100",
            ]
        ]
        + [
            [str(y), f"{val(d, y, 'grade9'):,.0f} ({y - 4})"]
            + [
                f"{val(d, y, k):.2f}%" if d[y][k] is not None else "–"
                for k in ("pct_graduates_of_grade9", "pct_grade9_gap_of_grade9")
            ]
            + [f"{val(d, y, 'residents'):,.0f}", f"{val(d, y, 'pct_grade9'):.2f}"]
            for y in (1997, 2025, 2026)
        ],
        (2,),
        17.5,
        9.4,
    )
    page.lines(
        614,
        "The gap compares annual HS diplomas with an earlier census that includes repeaters. Moves and graduation",
        "timing also affect it. Annual HS diplomas run from 1969 through 2025. UNC residents can also come from",
        "private schools, home schools and earlier classes. The records do not identify who enrolled.",
        size=9.75,
        leading=12.4,
        color=MUTED,
    )
    page.box(LEFT, 651, 528, 59, LIGHT)
    page.box(LEFT, 651, 3, 59, BLUE)
    page.lines(
        667,
        f"Fall 2022 entrants would typically graduate in spring 2026. DPI tracked {val(d, 2026, 'cohort'):,.0f} students after adjusting",
        f"the first-time ninth-grade cohort. By the four-year deadline, {val(d, 2026, 'on_time'):,.0f} had graduated ({val(d, 2026, 'rate'):.1f}%). The other",
        f"{val(d, 2026, 'cohort_gap'):,.0f} include students who may finish later. Neither this count nor the census gap measures dropouts.",
        x=52,
        size=9.95,
        leading=14,
    )
    page.line(LEFT, 720, RIGHT, 720)
    page.note(
        735,
        [
            (42, "Annual counts", PUBLIC_URL + "annual.csv"),
            (121, "UNC, 1997", "U1997"),
            (192, "NCES", "N98"),
            (235, "WICHE", "W24"),
            (282, "NC DPI", "DPI12"),
            (337, "NC ninth grade, 1993", "D96"),
            (443, "NC first-years, 2025", "U2025"),
        ],
    )
    page.note(
        751,
        [
            (
                42,
                "Explore the full-screen chart and tracked classes",
                PUBLIC_URL + "ninth-grade.html#class-size",
            ),
            (276, "Cohort rules", "CMAN"),
            (351, "2026 counts", "CGR"),
            (418, "Dropout definition", "CDROP"),
        ],
    )
    return page


def render(d: Series, p: Series, f: Series, m: dict[str, float], sources: dict[str, Source]) -> str:
    """Generate print artwork exclusively from the reviewed extracts."""

    def n(y: int, k: str) -> str:
        return f"{val(d, y, k):,.0f}"

    def pct(y: int, k: str) -> str:
        return f"{val(d, y, k):.2f}%"

    def forecast(y: int, k: str) -> str:
        return f"{val(f, y, k):,.0f}"

    def span(y: int, k: str) -> str:
        return f"{val(f, y, 'low_' + k):.2f}–{val(f, y, 'high_' + k):.2f}%"

    a = Sheet("The 5% benchmark", 2, sources)
    a.text(LEFT, 84, 28, "Five percent was close to a peak.", INK, "s")
    a.text(
        LEFT,
        108,
        12,
        "How often did UNC enroll five NC first-years per 100 public graduates?",
        BLUE,
        "b",
    )
    a.lines(
        131,
        "Chancellor Lee Roberts put the decline from 5% to 3½%. In December he said, “It drops every",
        "year.” Provost Magnus Egerstedt said UNC “historically had served 5% of the high school",
        "graduates.” Trustee Jim Blaine described the goal as “catching up and then keeping up.” The board",
        "called 5% the “historic norm,” cited the mid-1990s and asked UNC to reach 5% by 2030. [1]",
    )
    a.text(LEFT, 202, 20, "Was UNC already at 5% in 1985?", INK, "s")
    a.lines(
        222,
        f"Trustee Richard Allison recalled “5% or more” in 1985. UNC enrolled {n(1985, 'residents')} NC first-years, equal to",
        f"{pct(1985, 'pct_graduates')} of {n(1985, 'graduates')} public graduates. Reaching 5% would have taken {m['min_1985']:,.0f} residents. The ratio",
        f"peaked at {pct(1997, 'pct_graduates')} in 1997. Across the 1990s, it was {m['pooled_9099']:.2f}%. The board counts graduates more broadly. [2]",
        size=10.5,
    )
    a.table(
        281,
        [47, 218, 287, 356, 425, 494, 565],
        [["Fall at UNC", "1985", "1988", "1993", "1996", "1997", "2025"]]
        + [
            [title]
            + [
                (pct(y, k) if k.startswith("pct") else n(y, k))
                for y in [1985, 1988, 1993, 1996, 1997, 2025]
            ]
            for title, k in (
                ("NC first-years enrolled", "residents"),
                ("Public HS diplomas", "graduates"),
                ("Ratio to public HS diplomas", "pct_graduates"),
            )
        ],
        (3,),
        19,
    )
    a.lines(
        363,
        f"UNC enrolled {val(d, 1988, 'residents') - val(d, 1996, 'residents'):.0f} fewer residents in 1996 than in 1988. Its share rose because HS diplomas fell faster.",
        font="b",
        size=10.5,
    )
    a.text(LEFT, 403, 18, "What if we compare the same calendar years?", INK, "s")
    a.lines(
        424,
        f"From 1970 to 2025, NC’s population grew {m['population_long']:.1f}%. Public ninth grade grew {m['ninth_long']:.1f}%. That works out to",
        f"{m['population_rate_1970']:.2f}% a year statewide and {m['grade9_rate_1970']:.2f}% in ninth grade. From 1997 to 2025 it was {m['population_recent']:.1f}% versus {m['ninth_recent']:.1f}%. [3]",
    )
    a.chart(
        42,
        467,
        250,
        134,
        "NC public ninth graders",
        p,
        [1970, 1985, 2000, 2015, 2026],
        [80000, 100000, 120000, 140000, 160000],
        [("ninth", RUST), ("annual_registration", BLUE)],
        legend=[("Fall enrollment", RUST, 0), ("Full year", BLUE, 108)],
    )
    a.chart(
        318,
        467,
        251,
        134,
        "Growth since 1970  /  1970 = 100",
        p,
        [1970, 1985, 2000, 2010, 2025],
        [75, 100, 125, 150, 175, 200, 225],
        [("population_index", BLUE), ("ninth_index", RUST)],
        legend=[("All residents", BLUE, 0), ("Public grade 9", RUST, 96)],
    )
    a.lines(
        620,
        f"The fall count rose from {val(p, 1970, 'ninth'):,.0f} to {val(p, 2025, 'ninth'):,.0f}. The separate open circle counts {val(p, 2026, 'annual_registration'):,.0f} students registered during",
        "2025–26, including later arrivals. We use only fall counts to measure growth.",
        size=9.7,
        leading=12.4,
        color=MUTED,
    )
    a.box(LEFT, 650, 528, 49, LIGHT)
    a.box(LEFT, 650, 3, 49, BLUE)
    a.lines(
        670,
        f"From 1997 to 2025, UNC’s in-state entering class grew {m['unc_change']:.1f}% and NC’s population grew {m['population_unc']:.1f}%.",
        f"Why did public HS diplomas grow {m['grad_change']:.1f}%? Look at how many students finished on time.",
        x=53,
        size=10.1,
        leading=14,
        font="b",
    )
    a.line(LEFT, 715, RIGHT, 715)
    a.note(
        729,
        [
            (42, "1   Public statements", ""),
            (135, "Roberts", "PEW24"),
            (185, "Egerstedt, 47:25", "FC1026"),
            (269, "Blaine, 3:44:13", "CATCH"),
            (347, "Sept. 24 resolution", "RES"),
            (443, "Quotes", PUBLIC_URL + "ninth-grade.html#statements"),
            (485, "Meeting guide", PUBLIC_URL + "ninth-grade.html#meeting"),
        ],
    )
    a.note(
        742,
        [
            (42, "2   Entering classes", ""),
            (135, "1993", "U1993"),
            (166, "1997", "U1997"),
            (201, "IPEDS", "I2024"),
            (242, "2025 census", "U2025"),
            (309, "NCES", "N98"),
            (350, "WICHE 2008", "W08"),
            (420, "DPI", "DPI12"),
            (448, "UNC 1985", "U1985"),
            (503, "Allison, 4:03:44", "ALLISON"),
        ],
    )
    a.note(
        755,
        [
            (42, "3   Population", ""),
            (135, "Census / FRED", "POP"),
            (212, "1970 grade 9", "E70"),
            (280, "2025 NCES", "CCD2025"),
            (347, "DPI districts", "LEA26"),
            (411, "Charter / regional", "CH26"),
            (497, "Definitions", "ACCOUNT"),
        ],
    )

    b = Sheet("Graduation and diploma requirements", 3, sources)
    b.text(
        LEFT,
        83,
        23,
        f"A higher completion rate accounts for {m['rate_share']:.0f}% of the gain",
        INK,
        "s",
    )
    gain = val(d, 2026, "on_time") - val(d, 2006, "on_time")
    b.lines(
        110,
        f"North Carolina public schools produced {gain:,.0f} more on-time graduates in 2026 than in 2006.",
        f"About {m['rate_pupils']:,.0f} of those additional graduates reflect a larger share of students finishing in four years.",
        f"The remaining {m['size_pupils']:,.0f} reflect {m['class_growth']:.1f}% growth in the adjusted cohort, from {n(2006, 'cohort')} to {n(2026, 'cohort')}. [4]",
    )
    b.chart(
        42,
        177,
        250,
        135,
        "NC students in each graduating class",
        d,
        [2006, 2010, 2015, 2020, 2026],
        [60000, 80000, 100000, 120000, 140000],
        [("cohort", AMBER), ("on_time", BLUE)],
        legend=[("Adjusted class", AMBER, 0), ("On-time graduates", BLUE, 104)],
    )
    b.chart(
        318,
        177,
        251,
        135,
        "NC graduation rates and earlier estimates",
        d,
        [1969, 1985, 1997, 2006, 2016, 2026],
        [50, 60, 70, 80, 90],
        [("early_proxy", RUST), ("afgr", AMBER), ("rate", BLUE)],
        "%",
        legend=[
            ("Early proxy", RUST, 0),
            ("NCES", AMBER, 74),
            ("DPI four-year rate", BLUE, 128),
        ],
    )
    b.lines(
        151,
        f"In 2025, NC awarded {val(d, 2025, 'pct_graduates_of_grade9'):.1f} HS diplomas per 100 earlier ninth graders. The official four-year rate was {val(d, 2025, 'rate'):.1f}%.",
        size=10.4,
        font="b",
    )
    b.lines(
        322,
        "Through 1990, divide HS diplomas by ninth grade four falls earlier. From 1991, NCES averages three grades to estimate",
        "the starting class. The blue line tracks on-time graduation (2006–2026). DPI adjusts for transfers,",
        "emigration and deaths. Late graduates stay in the group. For 2010–12 we have rates but lack exact counts.",
        size=9.55,
        leading=11.5,
        color=MUTED,
    )
    b.text(
        LEFT,
        372,
        20,
        f"{m['early_share']:.0f}% of the rise in the four-year rate came before the new scale.",
        INK,
        "s",
    )
    b.lines(
        391,
        f"DPI’s rate rose from {val(d, 2006, 'rate'):.1f}% in 2006 to {val(d, 2015, 'rate'):.1f}% in spring 2015. That is {m['early_gain']:.1f} of the {m['rate_gain']:.1f} percentage points gained",
        f"through 2026 ({val(d, 2026, 'rate'):.1f}%), or {m['early_share']:.1f}%. The rate gained {m['later_gain']:.1f} points after 2015. The dates below link to sources.",
        size=10.35,
        leading=13,
    )
    timeline = [
        (
            "January 2008",
            "PREC",
            "Online recovery",
            "NC Virtual Public School began offering credit recovery after failed courses.",
            "By 2011–12 the program served students in 101 of 115 districts.",
        ),
        (
            "June–July 2009",
            "PTESTS",
            "Testing",
            "Lawmakers paused the state’s project mandate. NC ended separate tests of",
            "reading and math competency and computer skills. Course exams continued.",
        ),
        (
            "Fall 2009",
            "POLD",
            "Future-Ready Core",
            "The minimum rose from 20 to 21 credits. Four math courses became standard,",
            "usually through Algebra II or Integrated Math III plus one more. Some tracks had three.",
        ),
        (
            "July 2010",
            "PPROJ",
            "Graduation project",
            "The state barred a statewide project mandate indefinitely. Districts could still",
            "require a project. District graduation goals began with the class of 2011.",
        ),
        (
            "2010–11",
            "P10",
            "Exit standards",
            "NC ended separate proficiency requirements in English I, Algebra I, biology, U.S.",
            "history, and civics and economics. Required tests still counted in course grades.",
        ),
        (
            "Fall 2012",
            "P22",
            "Social studies",
            "A fourth social studies course raised the core minimum from 21 to 22 credits",
            "for new ninth graders, typically the class of 2016.",
        ),
        (
            "2015–16",
            "P15",
            "Grading and repeats",
            "Where seven-point grading applied, the ten-point scale lowered a D from 70 to 60.",
            "For courses first taken then or later, eligible full repeats replaced grades in the GPA.",
        ),
        (
            "Spring 2020",
            "PCOV",
            "Pandemic rules",
            "NC capped local requirements at 22 credits for the graduating class. Schools used",
            "March 13 grades to assign a pass or withdrawal and let students make up work.",
        ),
        (
            "2023–25",
            "PSEQUENCE",
            "Local credits",
            "The 2023 law barred extra local credits. Students in tenth grade in 2023–24",
            "could finish all 22 credits on a three-year schedule and graduate in 2024–25.",
        ),
        (
            "2025–26",
            "PNUM",
            "Recovery grades",
            "Recovery for required non-electives shifted from pass/fail to numeric grading.",
            "Schools combine the recovery work with the earlier incomplete or failing grade.",
        ),
    ]
    for i, (date, key, topic, line1, line2) in enumerate(timeline):
        y = 429 + i * 30.3
        b.line(LEFT, y - 11, RIGHT, y - 11)
        b.text(LEFT, y, 9.75, date, BLUE, "b", key=key)
        b.text(LEFT, y + 11.3, 8.8, topic, MUTED)
        b.lines(y, line1, line2, x=166, size=9.65, leading=11.3)
    b.line(LEFT, 721, RIGHT, 721)
    b.note(
        735,
        [
            (42, "4   NC DPI", "CMAN"),
            (103, "2006", "C06"),
            (136, "Rates", "CR"),
            (174, "2026", "CFINAL"),
            (208, "Counts", "CWEB"),
            (250, "First rate", "CFIRST"),
            (300, "Earlier method", "SREB88"),
            (375, "We average both orders of size and rate changes.", ""),
        ],
    )
    b.note(
        750,
        [
            (42, "Project pause", "PPAUSE"),
            (108, "Math sequence", "P21"),
            (180, "Goals", "PGOAL"),
            (215, "Repeat rules", "P16"),
            (277, "Local limit", "PSTAT"),
            (336, "Early graduation", "PEARLY"),
            (414, "Full timeline and sources", PUBLIC_URL + "ninth-grade.html#requirements"),
        ],
    )

    b.note(
        765,
        [
            (42, "NCES estimates through 2004", "AF06"),
            (181, "Through 2013", "AF17"),
            (257, "Later years", "AF25"),
        ],
    )

    e = Sheet("Policy evidence and school funding", 4, sources)
    e.text(LEFT, 82, 25, "What did changing the rules do?", INK, "s")
    e.text(LEFT, 108, 11, "Making up a failed course", TEAL, "b", key="PCR")
    e.lines(
        126,
        "Viano and Henry compared NC students who failed courses. Those using online credit recovery were",
        "about 8 percentage points more likely to graduate within four years than similar students repeating",
        "courses conventionally. Some test scores were lower. The groups may differ in unmeasured ways.",
        size=10.6,
        leading=13.5,
    )
    e.text(LEFT, 177, 11, "The ten-point scale", TEAL, "b", key="P15paper")
    e.lines(
        195,
        "Bowden, Rodriguez and Weingarten compared students born just before and after a school-entry",
        "cutoff. For those first exposed in ninth grade, they estimated a 3.3 percentage point gain in",
        "graduation, more absences and a less precise decline in ACT scores. Initial GPA gains faded.",
        size=10.6,
        leading=13.5,
    )
    e.box(LEFT, 238, 528, 46, LIGHT)
    e.box(LEFT, 238, 3, 46, BLUE)
    e.lines(
        256,
        "The studies concern different groups. Neither tells us how much of the statewide rise a rule",
        "caused or how many more students were ready for Carolina. The estimates cannot be added.",
        x=53,
        size=10.3,
        font="b",
        leading=14,
    )
    e.text(LEFT, 319, 21, "NC devoted less of its economy to public schools.", INK, "s")
    e.lines(
        340,
        f"State and local K–12 revenue fell from {val(d, 2006, 'effort_pct'):.2f}% of NC’s economy in 2006 to {val(d, 2023, 'effort_pct'):.2f}% in 2023. That ranked",
        f"NC {n(2023, 'effort_rank')}th of 50 in funding effort. The average state devoted {val(d, 2023, 'effort_us_mean'):.2f}%. By 2026 the state’s textbook allotment",
        "was still well below its 2009 level, even before adjusting for inflation. [5]",
    )
    e.table(
        397,
        [47, 329, 448, 564],
        [
            ["Measure", "Earlier", "Interim", "Latest cited"],
            ["State textbook allotment per pupil"]
            + [f"{y}   ${val(d, y, 'textbooks'):.2f}" for y in (2009, 2015, 2026)],
            ["Average teacher pay, national rank"]
            + [
                f"{y}   {n(y, 'teacher_rank')}{suffix}"
                for y, suffix in [(2006, "th"), (2012, "th"), (2025, "rd")]
            ],
            [
                "KIDS COUNT education rank",
                f"2012   {n(2012, 'education_rank')}th",
                "–",
                f"2026   {n(2026, 'education_rank')}th",
            ],
        ],
        height=19.5,
        size=9.8,
    )
    e.lines(
        474,
        "Allotments are nominal dollars per pupil in average daily membership. KIDS COUNT combines preschool, reading,",
        "math and graduation. Its ranks use publication years. Other rows use school years ending in the year shown. [6]",
        size=9.5,
        leading=12.3,
        color=MUTED,
    )
    e.lines(
        508,
        f"In 2022–23 dollars, operating spending per pupil fell {m['spending_dip']:.1f}% from ${n(2011, 'spending')} in 2011 to ${n(2014, 'spending')} in 2014,",
        f"then reached ${n(2021, 'spending')} in 2021. These figures include federal funds. The trend cannot tell us why",
        "graduation rates rose. [7]",
        size=10.5,
        leading=13.5,
    )
    e.text(LEFT, 563, 19, "Did college readiness rise too?", INK, "s")
    e.lines(
        584,
        f"Among tested NC graduates, the share meeting the ACT math benchmark fell from {n(2019, 'act_math')}% in 2019 to",
        f"{n(2025, 'act_math')}% in 2025, while reading rose from {n(2019, 'act_reading')}% to {n(2025, 'act_reading')}%. Participation changed from {n(2019, 'act_participation')}% to {n(2025, 'act_participation')}%.",
        f"Only {n(2026, 'sat_participation')}% of 2026 graduates took the SAT. Of those, {n(2026, 'sat_both')}% met both benchmarks. Different groups",
        "took the tests, so these results cannot establish how readiness changed for all NC students.",
        size=10.55,
        leading=14,
    )
    e.lines(
        652,
        f"A matched study found {n(2017, 'system_minimum')} public graduates who met UNC System admission minimums in 2017.",
        "A single class gives no trend. Meeting the minimum does not predict success at Chapel Hill on its own.",
        size=10.35,
        leading=14,
    )
    e.line(LEFT, 687, RIGHT, 687)
    e.note(
        701,
        [
            (42, "Evidence", ""),
            (100, "Credit recovery study", "PCR"),
            (209, "Grading study", "P15paper"),
            (283, "Table 4, pp. 21–22", "PEFFECT"),
            (380, "Scale thresholds", "P15study"),
            (465, "NC DPI rules", "PCORE"),
        ],
    )
    e.note(
        717,
        [
            (42, "5   Funding", ""),
            (100, "School Finance Indicators Database", "SFID"),
            (253, "State textbook formulas", ""),
            (356, "2009", "T09"),
            (392, "2015", "T15"),
            (428, "2026", "T26"),
        ],
    )
    e.note(
        733,
        [
            (42, "6   Rankings", ""),
            (100, "NC General Assembly", "PAY06"),
            (204, "NEA table B-6", "PAY25"),
            (278, "KIDS COUNT 2012", "K12"),
            (370, "KIDS COUNT 2026", "K26"),
        ],
    )
    e.note(
        749,
        [
            (42, "7   Measures", ""),
            (100, "NCES spending", "PPE"),
            (180, "ACT 2019", "A19"),
            (233, "ACT 2025", "A25"),
            (289, "SAT 2026", "S26"),
            (345, "UNC System minimums", "MAR"),
            (455, "Sources and methods", PUBLIC_URL + "ninth-grade.html#sources"),
        ],
    )

    c = Sheet("What the trustees propose", 6, sources)
    c.text(
        LEFT,
        83,
        27,
        f"The trustees want {val(f, 2030, 'low_change'):.0f}–{val(f, 2030, 'high_change'):.0f}% more NC first-years",
        INK,
        "s",
    )
    c.lines(
        103,
        "Trustees asked UNC to enroll “approximately 5% of North Carolina high school graduates by 2030.”",
        f"That means {forecast(2030, 'low')}–{forecast(2030, 'high')} NC first-years, up {forecast(2030, 'low_extra')}–{forecast(2030, 'high_extra')} from the {n(2026, 'residents')} who enrolled in 2026.",
        f"Over the same period, the corresponding public ninth grade is projected to shrink {m['grade9_projected_decline']:.1f}%. [8]",
    )
    c.lines(
        146,
        f"For 2028, even UNC’s fastest scenario had {forecast(2028, 'model_3B_residents')} NC first-years. Trustees asked for at least {forecast(2028, 'low')}.",
        font="b",
        size=10.5,
    )
    c.text(LEFT, 175, 19, "Which 1997 ratio should UNC match?", INK, "s")
    c.lines(
        196,
        f"From 1997 to 2025 resident enrollment rose {m['unc_change']:.1f}%. The corresponding ninth grade grew {m['ninth_change']:.1f}%,",
        f"while public HS diplomas rose {m['grad_change']:.1f}%. Matching 1997 would have taken {m['historical_extra']:,.0f} extra residents in 2025",
        f"using ninth graders or {m['diploma_extra']:,.0f} using public HS diplomas. The board refers to all NC graduates. [9]",
    )
    c.chart(
        42,
        254,
        524,
        133,
        "UNC resident first-years per 100 people in each group",
        d,
        [1985, 1997, 2006, 2012, 2020, 2026],
        [2, 3, 4, 5],
        [
            ("pct_graduates", BLUE),
            ("pct_grade9", RUST),
            ("pct_cohort", AMBER),
        ],
        "%",
        [
            ("Public graduates", BLUE, 0),
            ("Ninth grade four falls earlier", RUST, 145),
            ("Adjusted cohort", AMBER, 327),
        ],
    )
    c.lines(
        403,
        f"UNC’s {n(2026, 'residents')} resident entrants in 2026 equaled {pct(2026, 'pct_grade9')} of the fall 2022 ninth-grade count and {pct(2026, 'pct_cohort')} of the adjusted cohort.",
        "These ratios compare group sizes. UNC residents can come from private schools, home schools or earlier classes.",
        size=9.45,
        leading=12.4,
        color=MUTED,
    )
    c.text(LEFT, 448, 19, "What would the targets mean for upcoming classes?", INK, "s")
    c.table(
        473,
        [47, 205, 322, 447, 565],
        [["UNC fall", "Public grade 9 (fall)", "2034 path", "Trustees’ request", "% of grade 9"]]
        + [
            [
                str(y),
                f"{forecast(y, 'grade9')}  ({y - 4})",
                forecast(y, "path"),
                forecast(y, "low") + "–" + forecast(y, "high")
                if y in range(2027, 2031)
                else ("–" if y == 2026 else "No range"),
                span(y, "grade9_pct")
                if y in range(2027, 2031)
                else f"{val(f, y, 'path_grade9_pct'):.2f}%",
            ]
            for y in [2026, 2027, 2028, 2029, 2030, 2034]
        ],
        (5,),
        17.3,
        9.6,
    )
    c.lines(
        604,
        "The last column uses 2026 actuals, 2027–30 board targets and our 2034 scenario. Ninth-grade counts",
        "after fall 2025 are projections. Our path reaches 5% of public graduates. Trustees count all graduates. [10]",
        size=9.6,
        leading=12.5,
        color=MUTED,
    )
    c.box(LEFT, 635, 528, 62, LIGHT)
    c.box(LEFT, 635, 3, 62, BLUE)
    c.lines(
        652,
        f"At the 1997 ninth-grade ratio, UNC would enroll about {forecast(2030, 'at_1997_ratio')} residents in 2030.",
        f"The board wants {forecast(2030, 'low_gap')} to {forecast(2030, 'high_gap')} more seats than our 2034 path would deliver in 2030.",
        "The case for those seats should explain who would gain access and how UNC will fund instruction.",
        x=53,
        size=10,
        leading=15,
        font="b",
    )
    c.line(LEFT, 708, RIGHT, 708)
    c.note(
        721,
        [
            (42, "8   Trustees’ targets", "RES2"),
            (126, "2026 UNC census", "U2026"),
            (206, "UNC model", "MODEL"),
            (266, "Board vote", "VOTE"),
            (322, "9   Grade 9, 1993", "D96"),
            (400, "2021", "W24"),
            (428, "2025", "CCD2025"),
            (458, "UNC residents, 1997", "U1997"),
        ],
    )
    c.note(
        737,
        [
            (
                42,
                "10  The earlier campus plan covered all class years. These targets count NC first-years.",
                "ORRSEP",
            ),
            (
                388,
                "Data, calculations and source register",
                PUBLIC_URL + "ninth-grade.html#sources",
            ),
        ],
    )
    c.note(
        753,
        [
            (
                42,
                "Adapted from WICHE, Knocking at the College Door (2008, 2024).",
                "https://www.wiche.edu/knocking/data/",
            ),
            (307, "CC BY-NC-SA 4.0", "https://creativecommons.org/licenses/by-nc-sa/4.0/"),
            (399, "Original work · CC0 1.0", CC0),
        ],
    )
    return "\n".join(
        page.svg() for page in (opening_page(d, m, sources), a, b, e, class_page(d, sources), c)
    )
