"""Build the self-contained report and its audit downloads with no network access."""

from __future__ import annotations

import base64
import csv
import io
import json
import re
from dataclasses import dataclass
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from .analysis import (
    Row,
    benchmark_stats,
    crosswalk,
    ninth_ratios,
    opening_rows,
    outlook,
    population,
    rows,
    summary,
    years_rounding_to_five,
)
from .benchmark import (
    AWARDS_RIGHT,
    AWARDS_TITLE,
    READINESS_LABEL,
    SCENARIO_GUIDE,
    SCENARIO_YEARS,
    aligned_rules,
    article_copy,
    diploma_history,
    render_benchmark,
    scenario_rows,
    share_rules,
)
from .brief import RightAxis, render
from .evidence import evidence
from .executive import GROUPS, RECORD, SECTIONS, executive, linked_copy
from .publication import CC0, PUBLIC_URL, REPOSITORY_URL, SOURCE_URL, STUDY_LINKS
from .sources import DATA, RECORDS, ROOT, Source, catalog, records

WEB = ROOT / "web"
SITE = ROOT / "docs"


@dataclass(frozen=True)
class Line:
    key: str
    title: str
    color: str


@dataclass(frozen=True)
class Chart:
    name: str
    title: str
    start: int
    end: int
    top: float
    ticks: int
    default: int
    lines: tuple[Line, ...]
    unit: str = "count"
    bottom: float = 0
    dataset: str = "annual"
    nineties: bool = False
    right_axis: RightAxis | None = None


BLUE = "blue"
TEAL = "teal"
AMBER = "amber"
RUST = "rust"
CHARTS = [
    Chart(
        "diplomas",
        "Annual NC public high school diplomas",
        1969,
        2025,
        120000,
        4,
        1996,
        (Line("graduates", "Annual public HS diplomas", BLUE),),
        bottom=40000,
    ),
    Chart(
        "entrants",
        "In-state first-years at UNC–Chapel Hill",
        1969,
        2026,
        5000,
        4,
        1996,
        (Line("residents", "Resident first-years", TEAL),),
        bottom=1000,
    ),
    Chart(
        "headcount",
        "NC public ninth graders",
        1970,
        2026,
        160000,
        4,
        2025,
        (
            Line("ninth", "Fall enrollment", RUST),
            Line("annual_registration", "Full-year registrations", BLUE),
        ),
        bottom=80000,
        dataset="population",
    ),
    Chart(
        "pace",
        "Growth in the same year  /  1970 = 100",
        1970,
        2025,
        225,
        6,
        2025,
        (
            Line("population_index", "All NC residents", BLUE),
            Line("ninth_index", "Public ninth graders", RUST),
        ),
        "index",
        75,
        "population",
    ),
    Chart(
        "classes",
        "NC cohorts and on-time graduates",
        2006,
        2026,
        140000,
        4,
        2026,
        (Line("cohort", "Adjusted cohort", AMBER), Line("on_time", "Four-year graduates", BLUE)),
        bottom=60000,
    ),
    Chart(
        "rate",
        "NC graduation rates and earlier estimates",
        1969,
        2026,
        90,
        4,
        1997,
        (
            Line("early_proxy", "Early estimate", RUST),
            Line("afgr", "NCES estimate", AMBER),
            Line("rate", "DPI four-year rate", BLUE),
        ),
        "rate",
        50,
    ),
    Chart(
        "resources",
        "Public school spending per pupil",
        2011,
        2021,
        12500,
        5,
        2014,
        (Line("spending", "Constant 2022–23 dollars", TEAL),),
        "dollars",
        10000,
    ),
    Chart(
        "ratios",
        "UNC resident first-years per 100 people in each group",
        1985,
        2026,
        5,
        3,
        1997,
        (
            Line("pct_graduates", "Annual public graduates", BLUE),
            Line("pct_grade9", "Earlier ninth grade", RUST),
            Line("pct_cohort", "Adjusted cohort", AMBER),
        ),
        "percent",
        2,
    ),
    Chart(
        "targets",
        "NC first-years per 100 public ninth graders four years earlier",
        2026,
        2034,
        5,
        5,
        2030,
        (
            Line("low_grade9_pct", "Trustees’ low end", RUST),
            Line("high_grade9_pct", "Trustees’ high end", RUST),
            Line("path_grade9_pct", "2034 scenario", BLUE),
        ),
        "percent",
        2.5,
        "outlook",
    ),
]


BENCHMARK_CHARTS = [
    Chart(
        "rate",
        "NC graduation rates and NCES estimates",
        1991,
        2026,
        90,
        3,
        1997,
        (Line("afgr", "NCES estimate", AMBER), Line("rate", "DPI four-year rate", BLUE)),
        "rate",
        60,
    ),
    Chart(
        "share",
        "In-state first-years at UNC per 100 NC public graduates",
        1969,
        2025,
        5.5,
        6,
        1997,
        (Line("pct_graduates", "Per 100 graduates", BLUE),),
        "percent",
        2.5,
    ),
    Chart(
        "fixed",
        "UNC in-state first-years as a percentage of each comparison group",
        1969,
        2026,
        8,
        6,
        2026,
        (
            Line("pct_graduates", "Public HS diplomas", BLUE),
            Line("pct_modeled_grads_1997", "1997 rate", AMBER),
            Line("pct_modeled_grads_2017", "2017 rate", "slate"),
            Line("pct_modeled_grads_2026", "2026 rate", RUST),
            Line("pct_modeled_gpa_act_2017", READINESS_LABEL, "purple"),
        ),
        "percent",
        2,
    ),
    Chart(
        "official",
        "NC public students graduating within four years",
        2006,
        2026,
        95,
        6,
        2026,
        (Line("rate", "DPI adjusted four-year rate", BLUE),),
        "rate",
        65,
    ),
    Chart(
        "awards",
        AWARDS_TITLE,
        1980,
        2005,
        80000,
        5,
        1996,
        (
            Line("graduates", "Public HS diplomas", BLUE),
            Line("residents", "UNC in-state first-years", RUST),
        ),
        bottom=55000,
        nineties=True,
        right_axis=AWARDS_RIGHT,
    ),
    Chart(
        "growth-trend",
        "Growth since fall 1970",
        1970,
        2025,
        80,
        5,
        2025,
        (
            Line("residents_growth", "UNC in-state first-years", BLUE),
            Line("ninth_growth", "NC public ninth graders", AMBER),
        ),
        "rate",
        -20,
        "population",
    ),
    Chart(
        "aligned",
        "UNC in-state first-years per 100 NC public ninth graders four years earlier",
        1969,
        2026,
        4,
        4,
        2026,
        (Line("pct_grade9", "Per 100 ninth graders", BLUE),),
        "per100",
        2,
    ),
]


def display(v: float | int | str | None, unit: str = "count") -> str:
    if v is None:
        return "—"
    if not isinstance(v, (int, float)):
        raise TypeError(v)
    if unit == "index":
        return f"{v:.1f}"
    if unit == "per100":
        return f"{v:.2f}"
    if unit == "rate":
        return f"{v:.1f}%"
    if unit == "percent":
        return f"{v:.2f}%"
    if unit == "dollars":
        return "$" + f"{v:,.0f}"
    return f"{v:,.0f}"


def axis(value: float, unit: str) -> str:
    if unit == "per100":
        return f"{value:.1f}"
    if unit == "index":
        return f"{value:g}"
    if unit in {"rate", "percent"}:
        return f"{value:g}%"
    return ("$" if unit == "dollars" else "") + (f"{value / 1000:g}k" if value >= 1000 else "0")


def plot(c: Chart, table: dict[int, Row], metrics: dict[str, float]) -> dict[str, object]:
    """Compute SVG geometry once. A missing year always starts a new path."""
    height = 226 if c.name in ("ratios", "targets", "rate") or c in BENCHMARK_CHARTS else 178
    left, top, width = 60, 18, 520

    def x(y: float) -> float:
        return round(left + width * (y - c.start) / (c.end - c.start), 2)

    def y(v: float) -> float:
        return round(top + ((c.top - v) / (c.top - c.bottom)) * height, 2)

    year_ticks = (
        [c.start]
        + [
            i
            for i in range(c.start + 1, c.end)
            if i % (5 if c.start > 2000 else 10) == 0
            and min(i - c.start, c.end - i) >= (2 if c.start > 2000 else 5)
        ]
        + [c.end]
    )
    if c.start == 1969:
        year_ticks = [1969, 1985, 1996, 2010, c.end]
    if c.name in {"share", "fixed", "aligned"}:
        year_ticks = [1969, 1985, 1997, 2010, c.end]
    if c.name == "fixed":
        year_ticks = [1969, 1985, 1997, 2007, 2017, 2026]
    if c.name == "growth-trend":
        year_ticks = [1970, 1980, 1990, 2000, 2010, 2025]
    if c.name == "awards":
        year_ticks = list(range(1980, 2006, 5))
    if c.name == "rate":
        year_ticks = ([1969, 1985] if c.start == 1969 else [1991]) + [1997, 2006, 2016, 2026]
    if c.name == "ratios":
        year_ticks = [1985, 1997, 2006, 2016, 2026]
    if c.name in {"headcount", "pace"}:
        year_ticks = [1970, 1985, 2000, 2010, c.end]
    if c.name == "targets":
        year_ticks = list(range(2026, 2035, 2))
    tracks = []
    for line in c.lines:
        points = []
        parts = []
        complete = False
        scale = c.right_axis.ratio if c.right_axis and line.key == c.right_axis.key else 1
        for year in range(c.start, c.end + 1):
            v = table[year].get(line.key)
            if not isinstance(v, (int, float)):
                complete = False
                continue
            if not c.bottom <= v / scale <= c.top:
                raise ValueError(f"{line.key} outside chart scale")
            level = y(v / scale)
            points.append((year, x(year), level, display(v, c.unit)))
            parts.append(f"{'L' if complete else 'M'}{x(year)},{level}")
            complete = True
        tracks.append(
            dict(
                line=line,
                points=points,
                path=" ".join(parts),
                default=display(table[c.default][line.key], c.unit),
            )
        )
    grid = [c.bottom + i * (c.top - c.bottom) / c.ticks for i in range(c.ticks + 1)]
    band = ""
    if c.name == "targets":
        for key, years_range in (
            ("low_grade9_pct", range(2027, 2031)),
            ("high_grade9_pct", range(2030, 2026, -1)),
        ):
            for t in years_range:
                band += f"{x(t)},{y(float(str(table[t][key])))} "
    rules = share_rules(metrics) if c.name == "share" else []
    if c.name == "aligned":
        rules = aligned_rules(metrics)
    if c.name == "fixed":
        rules = [SCENARIO_GUIDE]
    return dict(
        band=band,
        highlight=(x(1989.5), x(1999.5) - x(1989.5)) if c.nineties else None,
        rules=[(rule, y(rule.level)) for rule in rules],
        c=c,
        tracks=tracks,
        base=top + height,
        h=top + height + 34,
        left=left,
        w=width,
        initial=x(c.default),
        xticks=[(d, x(d)) for d in year_ticks],
        yticks=[(display(t) if c.right_axis else axis(t, c.unit), y(t)) for t in grid],
        right_ticks=[(display(t * c.right_axis.ratio), y(t)) for t in grid] if c.right_axis else [],
    )


def meeting_guide(
    sources: dict[str, Source], quotes: dict[str, dict[str, str]]
) -> tuple[dict[str, list[dict[str, str]]], bytes]:
    """Keep each excerpt, speaker and playback link together in both editions."""
    passages = records(RECORDS / "meeting.csv")
    topics: dict[str, list[dict[str, str]]] = {}
    for row in passages:
        sid = row["source_id"]
        row["recording"] = sources[sid].url
        row["quote"] = ""
        if row["quote_key"]:
            q = quotes[row["quote_key"]]
            if (q["speaker"], q["source_id"]) != (row["speaker"], sid):
                raise ValueError(f"Wrong speaker or time for {sid}")
            row["quote"] = q["quote"]
        row["reference_urls"] = " | ".join(
            sources[k].url for k in row["references"].split(",") if k
        )
        topics.setdefault(row["topic"], []).append(row)
    buf = io.StringIO()
    fields = [
        "date",
        "timestamp",
        "speaker",
        "role",
        "topic",
        "subject",
        "quote",
        "summary",
        "analysis",
        "recording",
        "reference_urls",
        "source_id",
        "references",
        "quote_key",
    ]
    writer = csv.DictWriter(buf, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(sorted(passages, key=lambda row: (row["date"], row["timestamp"])))
    return topics, buf.getvalue().encode()


def build(out: Path = SITE) -> None:
    frame = crosswalk()
    data = rows(frame)
    metrics = summary(data)
    pop = population(data)
    plan = outlook(data)
    metrics.update(benchmark_stats(data, pop))
    sources = catalog()
    out.mkdir(exist_ok=True, parents=True)

    def decimal(v: float) -> str:
        return f"{v:.1f}"

    env = Environment(
        loader=FileSystemLoader(WEB),
        undefined=StrictUndefined,
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.filters.update(num=display, one=decimal)

    def to_csv(series: dict[int, Row]) -> bytes:
        buf = io.StringIO()
        writer = csv.DictWriter(
            buf, fieldnames=list(next(iter(series.values()))), lineterminator="\n"
        )
        writer.writeheader()
        for r in series.values():
            writer.writerow({k: round(x, 8) if isinstance(x, float) else x for k, x in r.items()})
        return buf.getvalue().encode()

    quotes = {r["key"]: r for r in records(RECORDS / "quotes.csv")}
    topics, meeting = meeting_guide(sources, quotes)
    passages = [row for group in topics.values() for row in group]
    files = {
        "meeting.csv": meeting,
        "population.csv": to_csv(pop),
        "outlook.csv": to_csv(plan),
        "annual.csv": frame.to_csv(index=False, lineterminator="\n", float_format="%.8f").encode(),
        "sources.csv": (DATA / "sources.csv").read_bytes(),
        "summary.json": (json.dumps(metrics, sort_keys=True, indent=2) + "\n").encode(),
    }
    for filename, b in files.items():
        (out / filename).write_bytes(b)
    datasets = {"annual": data, "population": pop, "outlook": plan}
    stacks = {
        "grade9": dict(
            first=min(data),
            last=max(data),
            complete="graduates",
            ticks=(min(data), 1985, 1997, 2006, 2015, max(data)),
        ),
        "cohort": dict(
            first=2006, last=2026, complete="on_time", ticks=(2006, 2010, 2014, 2018, 2022, 2026)
        ),
    }
    common = dict(
        growth=opening_rows(data, pop),
        ratios=ninth_ratios(data),
        near_five=years_rounding_to_five(data),
        scenario_rows=scenario_rows(data, metrics),
        scenario_years=SCENARIO_YEARS,
        stacks=stacks,
        d=data,
        datasets=datasets,
        m=metrics,
        pop=pop,
        plan=plan,
        sources=sources,
        diploma_history=diploma_history(data),
        quotes=quotes,
        topics=topics,
        speakers=sorted({row["speaker"] for row in passages}),
        passage_count=len(passages),
        excerpt_count=sum(bool(row["quote"]) for row in passages),
        css=(WEB / "style.css").read_text(),
        js=(WEB / "interact.js").read_text(),
        downloads={k: base64.b64encode(v).decode("ascii") for k, v in files.items()},
        years=[
            year
            for year, r in data.items()
            if r["pct_grade9"] is not None and r["pct_graduates"] is not None
        ],
    )

    def print_benchmark(article: str) -> str:
        return render_benchmark(data, pop, metrics, sources, article)

    governance = env.get_template("governance.html")
    closing = governance.render(sources=sources, plan=plan, full=False)
    overview = executive(data, pop, metrics, sources, quotes, article_copy(closing))
    report_ids: list[str] = []
    for home, filename, paper, artwork in (
        (False, "ninth-grade.html", "ninth-grade.pdf", render(data, pop, plan, metrics, sources)),
        (True, "report.html", "brief.pdf", ""),
        (True, "index.html", "summary.pdf", overview.sheets),
    ):
        charts = BENCHMARK_CHARTS if home else CHARTS
        pdf_file = SITE / paper
        result = env.get_template(
            "summary.html" if filename == "index.html" else "report.html"
        ).render(
            report_ids=report_ids,
            governance=governance.render(sources=sources, plan=plan, full=True)
            if filename == "report.html"
            else closing,
            evidence=evidence(
                sources, quotes, data, pop, plan, metrics if filename == "index.html" else None
            )
            if home
            else {},
            summary_text=linked_copy(overview.copy) if filename == "index.html" else {},
            sections=SECTIONS,
            summary=overview,
            record=RECORD,
            groups=GROUPS,
            **common,
            charts={c.name: plot(c, datasets[c.dataset], metrics) for c in charts},
            font_license="\n".join(
                (WEB / "fonts" / name).read_text() for name in ("OFL.txt", "SourceSerif4-OFL.txt")
            )
            if home
            else "",
            serif_fonts={
                style: base64.b64encode(
                    (WEB / "fonts" / f"SourceSerif4-{name}.woff2").read_bytes()
                ).decode("ascii")
                for style, name in (("normal", "regular"), ("italic", "italic"))
            }
            if home
            else {},
            fonts={
                w: base64.b64encode((WEB / "fonts" / f"OpenSans-{w}.ttf").read_bytes()).decode(
                    "ascii"
                )
                for w in (400, 700)
            }
            if home
            else {},
            home=home,
            filename=filename,
            paper=paper,
            print_benchmark=print_benchmark,
            brief=artwork,
            public_url=PUBLIC_URL if filename == "index.html" else PUBLIC_URL + filename,
            source_url=SOURCE_URL,
            repository_url=REPOSITORY_URL,
            study_links=STUDY_LINKS,
            cc0=CC0,
            pdf=base64.b64encode(pdf_file.read_bytes()).decode("ascii")
            if pdf_file.exists()
            else "",
        )
        (out / filename).write_text(result.rstrip() + "\n", encoding="utf-8")
        if filename == "report.html":
            report_ids = re.findall(r' id="([a-zA-Z0-9_-]+)"', result)
    # Keep shared summary links working, including for readers without JavaScript.
    (out / "summary.html").write_bytes((out / "index.html").read_bytes())
    (out / ".nojekyll").write_text("")


if __name__ == "__main__":
    build()
