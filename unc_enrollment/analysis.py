"""Reconstruct the NC fall class series. All percentages use the 0–100 scale."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from statistics import fmean

import pandas as pd

from .sources import (
    RAW,
    RECORDS,
    catalog,
    dashboard,
    digest_grads,
    historical,
    ipeds,
    records,
    spending,
    verify,
)

type Cell = int | float | str | None
type Row = dict[str, Cell]


def number(value: str) -> int:
    return int(value.replace(",", ""))


def ratio(n: float, d: float) -> float:
    if n < 0 or d <= 0:
        raise ValueError("A ratio needs a non-negative numerator and positive denominator")
    return 100 * n / d


@dataclass(frozen=True)
class Split:
    size: float
    rate: float


def split_growth(c0: int, g0: int, c1: int, g1: int) -> Split:
    """Average the two orders of changing cohort size and completion fraction."""
    if not (0 <= g0 <= c0 and 0 <= g1 <= c1) or min(c0, c1) <= 0:
        raise ValueError("Invalid cohort")
    r0, r1 = g0 / c0, g1 / c1
    return Split((c1 - c0) * (r1 + r0) / 2, (r1 - r0) * (c0 + c1) / 2)


def state_membership() -> dict[int, tuple[int, str]]:
    """Key each reported NCES grade subtotal to the fall in which it was counted."""
    result = {}
    for source in catalog().values():
        if source.method in {"ese-membership", "ccd-membership"}:
            [r] = records(RAW / source.snapshot)
            fall = int(r["fall"])
            expected = f"ESE{fall - 1900}" if source.method == "ese-membership" else f"CCD{fall}"
            if source.id != expected or fall in result:
                raise ValueError(f"Check NCES year for {source.id}")
            result[fall] = (int(r["grade9"]), source.id)
    return result


def crosswalk() -> pd.DataFrame:
    """Key every observation by the spring graduation / UNC fall entry year."""
    verify()
    src = catalog()
    series: dict[str, dict[int, Cell]] = {}

    def add(key: str, year: int, x: Cell, sid: str) -> None:
        if year in series.setdefault(key, {}):
            raise ValueError(f"Duplicate {key} {year}")
        if sid not in src:
            raise ValueError(f"Unknown source {sid}")
        series[key][year] = x
        series.setdefault(f"{key}_src", {})[year] = sid

    for s in src.values():
        if s.method == "ipeds":
            year = int(s.id[1:])
            add("residents", year, ipeds(RAW / s.snapshot, year), s.id)
    for r in records(RECORDS / "entrants.csv") + records(RECORDS / "baseline-1970.csv"):
        add(
            "residents",
            int(r["year"]),
            int(r["enrolled_a"]) + int(r["enrolled_b"] or 0),
            r["source_id"],
        )
    [entry] = records(RECORDS / "admissions-1985.csv")
    applicants = int(entry["resident_applications"])
    admits = int(entry["resident_acceptances"])
    enrolled = series["residents"][1985]
    if (
        entry["year"] != "1985"
        or not isinstance(enrolled, int)
        or not 0 < enrolled <= admits <= applicants
    ):
        raise ValueError("Check the 1985 in-state admissions figures")
    add("resident_applications", 1985, applicants, entry["source_id"])
    add("resident_acceptances", 1985, admits, entry["source_id"])
    campus, _, nc, *rest = (RAW / src["U2026"].snapshot).read_text().split()
    if campus != "UNC-CH" or len(rest) != 7 or number(nc) <= 0:
        raise ValueError("Check the UNC campus and in-state column")
    add("residents", 2026, number(nc), "U2026")

    for entry in records(RECORDS / "admissions-comparison.csv"):
        year = int(entry["year"])
        for key in ("resident_applications", "resident_acceptances", "enrolled_in_table"):
            add(key, year, int(entry[key]), entry["source_id"])
        if not (
            0
            < int(entry["enrolled_in_table"])
            <= int(entry["resident_acceptances"])
            <= int(entry["resident_applications"])
        ):
            raise ValueError(f"Check the application counts in {year}")
    for r in records(RECORDS / "afgr.csv"):
        add("afgr", int(r["year"]), float(r["afgr"]), r["source_id"])

    for year, total_nc in historical(RAW / src["N98"].snapshot):
        add("graduates", year, total_nc, "N98")
    for line in (RAW / src["W08"].snapshot).read_text().splitlines():
        fields = line.split()
        year = int(fields[0][:4]) + 1
        pub, private, total_grad = map(number, fields[-3:])
        if pub + private != total_grad:
            raise ValueError(f"Sector totals disagree in {year}")
        add("graduates", year, pub, "W08")
        add("private", year, private, "W08")
    for year, g in digest_grads(RAW / src["N10"].snapshot).items():
        add("graduates", year, g, "N10")
    for r in records(RECORDS / "diplomas.csv"):
        add("graduates", int(r["year"]), int(r["graduates"]), r["source_id"])
    for r in records(RECORDS / "grade9.csv"):
        add("grade9", int(r["fall"]) + 4, int(r["grade9"]), r["source_id"])
    for r in records(RAW / src["W24"].snapshot):
        if r["ActualProjected"] == "Projection":
            continue
        if (r["Stabbr"], r["SchoolSector"], r["RaceEthnicity"], r["ActualProjected"]) != (
            "NC",
            "Public (total, any)",
            "Total/any",
            "Reported/Actual",
        ):
            raise ValueError("WICHE population mismatch")
        fall = int(r["SchoolYear"][:4])
        if r["Grade"] == "9th":
            add("grade9", fall + 4, int(r["Students"]), "W24")
        elif r["Grade"] == "High school graduates":
            add("graduates", fall + 1, int(r["Students"]), "W24")
        else:
            raise ValueError("Unexpected WICHE category")

    for fall, (ninth, sid) in state_membership().items():
        if fall + 4 not in series["grade9"] and src[sid].method == "ese-membership":
            add("grade9", fall + 4, ninth, sid)
        elif fall + 4 in series["grade9"] and series["grade9"][fall + 4] != ninth:
            raise ValueError(f"Check grade 9 overlap in {fall}")

    for r in records(RECORDS / "cohorts.csv"):
        year = int(r["year"])
        add("rate", year, float(r["rate"]), r["rate_source"])
        if r["cohort"]:
            for k in ("cohort", "on_time"):
                add(k, year, int(r[k]), r["count_source"])
    for year, rate, cohort, grads in dashboard(RAW / src["CGR"].snapshot):
        add("rate", year, rate, "CGR")
        add("cohort", year, cohort, "CGR")
        add("on_time", year, grads, "CGR")
    for year, dollars in spending(RAW / src["PPE"].snapshot).items():
        add("spending", year, dollars, "PPE")
    for r in records(RECORDS / "funding.csv"):
        add("fund_share", int(r["year"]), float(r["general_fund_share_pct"]), r["source_id"])
    for r in records(RECORDS / "benchmarks.csv"):
        add(r["measure"], int(r["year"]), float(r["value"]), r["source_id"])
    for r in records(RECORDS / "act.csv"):
        for k in ("participation", "math", "reading"):
            add("act_" + k, int(r["year"]), int(r[k]), r["source_id"])
    _, _, pct, _, _, math, reading, _ = (RAW / src["A25"].snapshot).read_text().split()
    for k, x in [("participation", pct), ("math", math), ("reading", reading)]:
        add(f"act_{k}", 2025, int(x), "A25")
    for r in records(RECORDS / "sat-graduates.csv"):
        for name, field in [
            ("sat_both", "both_pct"),
            ("sat_participation", "est_participation_pct"),
            ("sat_tested", "tested"),
        ]:
            add(name, int(r["year"]), int(r[field]), r["source_id"])
    [mar] = records(RECORDS / "unc-minimum.csv")
    if sum(int(x) for key, x in mar.items() if key not in ("year", "met_mar", "source_id")) != int(
        mar["met_mar"]
    ):
        raise ValueError("Matched destinations do not sum to the minimum-eligible count")
    add("system_minimum", int(mar["year"]), int(mar["met_mar"]), mar["source_id"])

    df = pd.DataFrame(series).sort_index().rename_axis("year").convert_dtypes()
    for key in ("residents", "graduates", "grade9", "cohort", "on_time"):
        if (df[key].dropna() <= 0).any():
            raise ValueError(f"Invalid {key}")
    for key in ("graduates", "grade9", "cohort"):
        df[f"pct_{key}"] = 100 * df["residents"] / df[key]
    df["pct_both_sectors"] = 100 * df["residents"] / (df["graduates"] + df["private"])
    df["grade9_fall"] = (df.index.to_series() - 4).where(df["grade9"].notna()).astype("Int64")
    # Only the adjusted cohort supplies student outcomes. UNC counts have their
    # own scale and never form a subset of either school population.
    for base, completed in [("grade9", "graduates"), ("cohort", "on_time")]:
        size, diplomas = df[base], df[completed]
        if (diplomas > size).any():
            raise ValueError(f"Review the 100% scale for {base}")
        gap = f"{base}_gap"
        df[gap] = size - diplomas
        for key in (completed, gap):
            df[f"pct_{key}_of_{base}"] = 100 * df[key] / size
    # These are distinct series. Never interpolate across changes of method.
    df["early_proxy"] = df["pct_graduates_of_grade9"].where(df.index < 1991)
    # Work backwards from annual HS diplomas. This implied size is neither a senior
    # census nor the adjusted cohort, whose numerator is on-time graduates only.
    df["class_basis_rate"] = df["rate"].fillna(df["afgr"]).fillna(df["early_proxy"])
    df["class_basis_method"] = (
        pd.Series("DPI four-year rate", index=df.index)
        .where(df["rate"].notna(), "NCES estimate")
        .where(df["rate"].notna() | df["afgr"].notna(), "HS diplomas per earlier ninth grader")
    )
    if not (df["class_basis_rate"].between(0, 100, inclusive="right").fillna(False)).all():
        raise ValueError("Missing or invalid graduation measure for estimated class size")
    df["implied_class_size"] = 100 * df["graduates"] / df["class_basis_rate"]
    df["implied_class_gap"] = df["implied_class_size"] - df["graduates"]
    df["offer_pct"] = 100 * df["resident_acceptances"] / df["resident_applications"]
    # Anchor the 1997 scenario to the same diploma count as the observed line.
    # The NCES estimate uses a three-grade average and cannot be applied to ninth grade alone.
    diplomas_1997, ninth_1993 = series["graduates"][1997], series["grade9"][1997]
    if not isinstance(diplomas_1997, int) or not isinstance(ninth_1993, int):
        raise ValueError("Missing counts for the 1997 diploma ratio")
    df["modeled_grads_1997"] = df["grade9"] * diplomas_1997 / ninth_1993
    for year in (2017, 2026):
        cohort_rate = series["rate"][year]
        if not isinstance(cohort_rate, (int, float)) or not 0 < cohort_rate <= 100:
            raise ValueError(f"Invalid graduation rate for {year}")
        df[f"modeled_grads_{year}"] = df["grade9"] * cohort_rate / 100
    for year in (1997, 2017, 2026):
        df[f"pct_modeled_grads_{year}"] = 100 * df["residents"] / df[f"modeled_grads_{year}"]

    # Pair the partial 2017 exhibit with fall 2013 ninth grade. All four scenarios
    # use the earlier ninth-grade population, independent of annual diploma totals.
    [exhibit] = records(RECORDS / "readiness.csv")
    if int(exhibit["year"]) != 2017:
        raise ValueError("The GPA and ACT comparison requires the 2017 exhibit")
    ninth_2013 = series["grade9"][2017]
    if not isinstance(ninth_2013, int) or not 0 < int(exhibit["both"]) <= ninth_2013:
        raise ValueError("Invalid 2017 college readiness comparison")
    df["modeled_gpa_act_2017"] = df["grade9"] * int(exhibit["both"]) / ninth_2013
    df["pct_modeled_gpa_act_2017"] = 100 * df["residents"] / df["modeled_gpa_act_2017"]
    df["implied_rate"] = df["pct_on_time_of_cohort"]
    if (df["implied_rate"] - df["rate"]).abs().dropna().gt(0.11).any():
        raise ValueError("Review discrepancies between published rates and headcounts")
    return df.reset_index()


def population(data: dict[int, Row]) -> dict[int, Row]:
    """Compare all ages and ninth grade in the same calendar year, without a lag."""
    pops = {int(r["year"]): int(r["residents"]) for r in records(RECORDS / "population.csv")}
    if set(pops) != set(range(1970, 2026)):
        raise ValueError("Check the Census series")
    base = val(data, 1974, "grade9")
    original = int(val(data, 1970, "residents"))
    result: dict[int, Row] = {}
    membership = state_membership()
    for y in range(1970, 2027):
        g = data.get(y + 4, {}).get("grade9")
        src = data.get(y + 4, {}).get("grade9_src")
        if g is None and y in membership:
            g, src = membership[y]
        # The separate series for cumulative annual registrations must remain unconnected.
        reg = (
            int(val(data, 2026, "grade9_lea") + val(data, 2026, "grade9_charter_regional"))
            if y == 2026
            else None
        )
        resident = int(val(data, y, "residents"))
        result[y] = dict(
            year=y,
            residents=resident,
            residents_src=data[y]["residents_src"],
            residents_growth=ratio(resident, original) - 100,
            ninth_growth=ratio(g, base) - 100 if isinstance(g, (int, float)) else None,
            population=pops.get(y),
            population_src="POP" if y in pops else None,
            ninth=g,
            ninth_src=src,
            annual_registration=reg,
            annual_registration_src="LEA26 + CH26" if reg else None,
            population_index=ratio(pops[y], pops[1970]) if y in pops else None,
            ninth_index=ratio(g, base) if isinstance(g, (int, float)) else None,
        )
    return result


def at_1997_pace(data: dict[int, Row], ninth_graders: float) -> int:
    """Scale UNC's in-state class by public ninth grade, rounding only the resulting headcount."""
    return round(ninth_graders * val(data, 1997, "residents") / val(data, 1997, "grade9"))


def outlook(data: dict[int, Row]) -> dict[int, Row]:
    """Trustee ranges against a constant-growth path and each projected school population."""
    board = {int(r["fall"]): r for r in records(RECORDS / "trustees.csv")}
    # Slide 39 compares six scenarios and three resolution cases in two falls.
    models: dict[tuple[int, str], dict[str, str]] = {}
    for entry in records(RECORDS / "campus-model.csv"):
        scenario_key = int(entry["fall"]), entry["scenario"]
        if scenario_key in models or int(entry["residents"]) <= 0:
            raise ValueError(f"Check campus scenario {scenario_key}")
        models[scenario_key] = entry
    cases = ("1A", "2A", "3A", "1B", "2B", "3B", "base", "midpoint", "maximum")
    if set(models) != {(fall, k) for fall in (2027, 2028) for k in cases}:
        raise ValueError("Review coverage against the two years on slide 39")
    for year in (2027, 2028):
        low, high = int(board[year]["lower"]), int(board[year]["upper"])
        if [int(models[year, k]["residents"]) for k in cases[6:]] != [low, (low + high) // 2, high]:
            raise ValueError("The board targets and comparison slide disagree")
    groups = {
        "Public (total, any)": "public",
        "Private (total, any)": "private",
        "Grand Total (public+private)": "combined",
    }
    projected: dict[int, dict[str, int]] = {y: {} for y in range(2026, 2035)}
    for r in records(RAW / catalog()["W24"].snapshot):
        if r["ActualProjected"] != "Projection":
            continue
        if r["Stabbr"] != "NC" or r["RaceEthnicity"] != "Total/any":
            raise ValueError("Unexpected projection population")
        fall = int(r["SchoolYear"][:4])
        if r["Grade"] == "9th" and r["SchoolSector"] == "Public (total, any)":
            year, key = fall + 4, "grade9"
        elif r["Grade"] == "High school graduates":
            year, key = fall + 1, groups[r["SchoolSector"]]
        else:
            raise ValueError("Unexpected projection category")
        if key in projected[year]:
            raise ValueError(f"Duplicate forecast for {year} {key}")
        projected[year][key] = int(r["Students"])
    observed = population(data)
    start = int(val(data, 2026, "residents"))
    goal = math.ceil(projected[2034]["public"] / 20)
    result: dict[int, Row] = {}
    for y, counts in projected.items():
        if counts["public"] + counts["private"] != counts["combined"]:
            raise ValueError(f"Check WICHE school sectors in {y}")
        actual = observed.get(y - 4, {})
        reported = actual.get("ninth")
        if isinstance(reported, int):
            counts["grade9"] = reported
        grade = counts["grade9"]
        seats = round(start * (goal / start) ** ((y - 2026) / 8))
        row: Row = dict(
            year=y,
            grade9_fall=y - 4,
            **counts,
            grade9_status="observed" if reported is not None else "projected",
            grade9_source=actual.get("ninth_src") if reported is not None else "W24",
            school_source="W24",
            path=seats,
            path_status="observed" if y == 2026 else "scenario",
            path_grade9_pct=ratio(seats, grade),
            path_public_pct=ratio(seats, counts["public"]),
            at_1997_ratio=at_1997_pace(data, grade),
            board_source=board[y]["source_id"] if y in board else None,
            campus_model_source=models[y, "3B"]["source_id"] if (y, "3B") in models else None,
        )
        for case in cases:
            row[f"model_{case}_residents"] = (
                int(models[y, case]["residents"]) if (y, case) in models else None
            )
        for key, field in (("low", "lower"), ("high", "upper")):
            target = int(board[y][field]) if y in board else None
            row[key] = target
            row[key + "_extra"] = target - start if target else None
            row[key + "_change"] = ratio(target - start, start) if target else None
            row[key + "_gap"] = target - seats if target else None
            for scenario in ("1B", "3B"):
                row[f"{key}_above_{scenario}"] = (
                    target - int(models[y, scenario]["residents"])
                    if target and (y, scenario) in models
                    else None
                )
            for group in ["grade9", "public", "combined"]:
                row[key + "_" + group + "_pct"] = ratio(target, counts[group]) if target else None
        result[y] = row
    return result


def rows(frame: pd.DataFrame) -> dict[int, Row]:
    # One conversion for HTML and JS. Pandas' nullable values become JSON null.
    data: list[Row] = json.loads(frame.to_json(orient="records", double_precision=10))
    return {int(str(r["year"])): r for r in data}


def val(data: dict[int, Row], year: int, key: str) -> float:
    n = data[year][key]
    if not isinstance(n, (float, int)):
        raise ValueError(f"Missing {year} {key}")
    return n


@dataclass(frozen=True)
class GrowthRow:
    label: str
    first: int
    last: int
    start: int
    end: int
    change: float


def opening_rows(data: dict[int, Row], people: dict[int, Row]) -> list[GrowthRow]:
    """Display actual census years alongside the two graduating classes."""

    def comparison(label: str, series: dict[int, Row], key: str) -> GrowthRow:
        first, last = 1997, 2025
        start, end = (int(val(series, year, key)) for year in (first, last))
        if key == "grade9":
            first, last = (int(val(series, year, "grade9_fall")) for year in (first, last))
        return GrowthRow(label, first, last, start, end, 100 * (end - start) / start)

    return [
        comparison("NC population", people, "population"),
        comparison("NC public ninth graders", data, "grade9"),
        comparison("UNC in-state first-years", data, "residents"),
        comparison("NC public high school graduates", data, "graduates"),
    ]


def ninth_ratios(data: dict[int, Row]) -> dict[int, float]:
    """Resident first-years per 100 earlier public ninth graders, using observed pairs only."""
    return {
        y: ratio(val(data, y, "residents"), val(data, y, "grade9"))
        for y, row in data.items()
        if row["residents"] is not None and row["grade9"] is not None
    }


def summary(data: dict[int, Row]) -> dict[str, float]:
    def at(year: int, key: str) -> float:
        return val(data, year, key)

    def growth(key: str, a: int, b: int) -> float:
        return (
            ratio(at(b, key) - at(a, key), at(a, key))
            if at(b, key) >= at(a, key)
            else -ratio(at(a, key) - at(b, key), at(a, key))
        )

    def total(key: str, a: int, b: int) -> float:
        return sum(at(y, key) for y in range(a, b + 1))

    def pooled(a: int, b: int) -> float:
        return ratio(total("residents", a, b), total("graduates", a, b))

    change = split_growth(
        int(at(2006, "cohort")),
        int(at(2006, "on_time")),
        int(at(2026, "cohort")),
        int(at(2026, "on_time")),
    )
    people = population(data)
    future = outlook(data)
    annual_ratios = ninth_ratios(data)
    # Each UNC entering class has its own earlier ninth-grade count. The headcount
    # needed to match the 1997 ratio changes even though the ratio stays fixed.
    pace_2025 = at_1997_pace(data, at(2025, "grade9"))
    pace_2026 = at_1997_pace(data, at(2026, "grade9"))

    def pop_growth(k: str, a: int, b: int) -> float:
        return 100 * (val(people, b, k) / val(people, a, k) - 1)

    # The spring 2015 class finished before the fall 2015 grading change.
    early = at(2015, "rate") - at(2006, "rate")
    gain = at(2026, "rate") - at(2006, "rate")
    return {
        "rate_gain": round(gain, 1),
        "early_gain": round(early, 1),
        "later_gain": round(gain - early, 1),
        "early_share": ratio(early, gain),
        "population_long": pop_growth("population", 1970, 2025),
        "ninth_long": pop_growth("ninth", 1970, 2025),
        "population_recent": pop_growth("population", 1997, 2025),
        "ninth_recent": pop_growth("ninth", 1997, 2025),
        "population_unc": pop_growth("population", 1997, 2025),
        "grade9_rate_1970": 100 * ((val(people, 2025, "ninth_index") / 100) ** (1 / 55) - 1),
        "population_rate_1970": 100
        * ((val(people, 2025, "population_index") / 100) ** (1 / 55) - 1),
        "grade9_projected_decline": 100 * (1 - val(future, 2030, "grade9") / at(2026, "grade9")),
        "at_1997_pace_2025": pace_2025,
        "at_1997_pace_2026": pace_2026,
        "historical_extra": max(0, pace_2025 - at(2025, "residents")),
        "above_1997_pace_2026": at(2026, "residents") - pace_2026,
        "needed_from_2025_to_match_2026": pace_2026 - at(2025, "residents"),
        "added_residents_2025_2026": at(2026, "residents") - at(2025, "residents"),
        "fewer_ninth_graders_2021_2022": at(2025, "grade9") - at(2026, "grade9"),
        "pace_decrease_2025_2026": pace_2025 - pace_2026,
        "diploma_extra": round(at(2025, "graduates") * at(1997, "pct_graduates") / 100)
        - at(2025, "residents"),
        "pooled_9496": pooled(1994, 1996),
        "pooled_9299": pooled(1992, 1999),
        "pooled_8089": pooled(1980, 1989),
        "pooled_9099": pooled(1990, 1999),
        "entrants_8089": total("residents", 1980, 1989),
        "entrants_9099": total("residents", 1990, 1999),
        "diplomas_9099": total("graduates", 1990, 1999),
        "grade9_average": fmean(annual_ratios.values()),
        "grade9_years": len(annual_ratios),
        "min_1985": math.ceil(at(1985, "graduates") / 20),
        # RES uses 125,000 as an example. HOMEGRADS and HOMECOUNT are estimates
        # from discussion, not an observed graduating class or a documented formula.
        "board_base_pct": ratio(at(2026, "residents"), 125_000),
        "board_with_home_pct": ratio(at(2026, "residents"), 125_000 + 10_000),
        "fall_8996": -growth("graduates", 1989, 1996),
        "fall_8590": -growth("grade9", 1989, 1994),
        "unc_change": growth("residents", 1997, 2025),
        "grad_change": growth("graduates", 1997, 2025),
        "ninth_change": growth("grade9", 1997, 2025),
        "grad_gap": at(1997, "pct_graduates") - at(2025, "pct_graduates"),
        "class_gap": at(1997, "pct_grade9") - at(2025, "pct_grade9"),
        "on_time_growth": growth("on_time", 2006, 2026),
        "class_growth": growth("cohort", 2006, 2026),
        "size_pupils": change.size,
        "rate_pupils": change.rate,
        "rate_share": ratio(change.rate, change.size + change.rate),
        "spending_dip": -growth("spending", 2011, 2014),
        "spending_change": growth("spending", 2011, 2021),
        "grade9_min": min(at(y, "pct_grade9") for y in range(1992, 2027)),
        "grade9_max": max(at(y, "pct_grade9") for y in range(1992, 2027)),
    }


DIPLOMA_PERIODS = ((1970, 1979, "1970s"), (1980, 1989, "1980s"), (1990, 1999, "1990s"))


def years_rounding_to_five(data: dict[int, Row]) -> list[int]:
    """Test 4.5 <= 100 R / D < 5.5 using the counts, before any display rounding."""
    return [
        year
        for year, row in sorted(data.items())
        if isinstance(r := row["residents"], int)
        and isinstance(d := row["graduates"], int)
        and 9 * d <= 200 * r < 11 * d
    ]


@dataclass(frozen=True)
class InStateOffers:
    campus: str
    applicants: int
    offers: int
    source: str
    rank: int
    rank_source: str

    @property
    def rate(self) -> float:
        return ratio(self.offers, self.applicants)


def peer_offers() -> list[InStateOffers]:
    """Compare first-year offers per applicant in the same C1 residency category."""
    peers = []
    for row in records(RECORDS / "in-state-offers.csv"):
        applicants, offers = int(row["applicants"]), int(row["offers"])
        if row["fall"] != "2025" or not 0 < offers <= applicants:
            raise ValueError(f"Check admissions figures for {row['campus']}")
        peers.append(
            InStateOffers(
                row["campus"],
                applicants,
                offers,
                row["source_id"],
                int(row["national_rank_2027"]),
                row["rank_source"],
            )
        )
    return sorted(peers, key=lambda peer: peer.rank)


def readiness_stats(data: dict[int, Row]) -> dict[str, float]:
    """Use only the rounded groups in the exhibit. ACT is unsplit below the GPA cutoff."""
    [row] = records(RECORDS / "readiness.csv")
    groups = {key: int(row[key]) for key in ("both", "gpa_only", "below_gpa")}
    total = sum(groups.values())
    groups["below"] = groups["gpa_only"] + groups["below_gpa"]
    year = int(row["year"])
    # Hold all in-state entrants fixed. Neither denominator identifies who enrolled.
    entrants = val(data, year, "residents")
    per_diploma = ratio(entrants, val(data, year, "graduates"))
    per_both = ratio(entrants, groups["both"])
    return {
        "readiness_per_both": per_both,
        "exhibit_per_100_ninth": ratio(groups["both"], val(data, year, "grade9")),
        "readiness_gap_points": per_both - per_diploma,
        "readiness_relative_pct": ratio(per_both - per_diploma, per_diploma),
        "readiness_gpa_min": float(row["weighted_gpa_min"]),
        "readiness_act_min": int(row["act_min"]),
        "readiness_total": total,
        "readiness_gpa": groups["both"] + groups["gpa_only"],
        **{f"readiness_{key}": count for key, count in groups.items()},
        **{f"readiness_{key}_pct": ratio(count, total) for key, count in groups.items()},
    }


def benchmark_stats(data: dict[int, Row], pop: dict[int, Row]) -> dict[str, float]:
    """Give each year equal weight in the opening chart. Decade totals count HS diplomas."""

    def total(first: int) -> int:
        return sum(int(val(data, y, "graduates")) for y in range(first, first + 10))

    def growth(series: dict[int, Row], field: str, start: int, end: int) -> float:
        return ratio(val(series, end, field), val(series, start, field)) - 100

    averages = {
        f"mean_{first}_{last}": fmean(
            val(data, year, "pct_graduates") for year in range(first, last + 1)
        )
        for first, last, _ in DIPLOMA_PERIODS
    }
    # The annual series ends before the latest adjusted cohort. Only compare complete pairs.
    complete = {
        y: ratio(val(data, y, "residents"), val(data, y, "graduates"))
        for y, row in data.items()
        if row["residents"] is not None and row["graduates"] is not None
    }
    recent = (y for y in complete if y >= 2024)
    near_five = years_rounding_to_five(data)
    # Compare fall 2026 with every complete ten-year period ending before it.
    # Use the same equal weighting as the chart and never bridge a missing year.
    rates = ninth_ratios(data)
    decades = {
        first: fmean(rates[y] for y in range(first, first + 10))
        for first in range(min(rates), 2026 - 9)
        if all(y in rates for y in range(first, first + 10))
    }
    best_start = max(decades, key=decades.__getitem__)
    return dict(
        **averages,
        **readiness_stats(data),
        grade9_prior_decades=len(decades),
        grade9_best_decade_start=best_start,
        grade9_best_decade_mean=decades[best_start],
        grade9_rank_2026=1 + sum(rates[y] > rates[2026] for y in rates if y < 2026),
        diploma_years=len(complete),
        diploma_average=fmean(complete.values()),
        years_reaching_five=sum(value >= 5 for value in complete.values()),
        rounds_to_five=len(near_five),
        first_rounding_to_five=near_five[0],
        last_rounding_to_five=near_five[-1],
        added_residents_1997_2025=val(data, 2025, "residents") - val(data, 1997, "residents"),
        grade9_mean_1990_1999=fmean(val(data, y, "pct_grade9") for y in range(1990, 2000)),
        grade9_mean_2020_2026=fmean(val(data, y, "pct_grade9") for y in range(2020, 2027)),
        best_year_since_roberts=max(recent, key=lambda y: val(data, y, "pct_graduates")),
        public_80s=total(1980),
        public_90s=total(1990),
        fewer_diplomas=total(1980) - total(1990),
        decline_pct=100 - ratio(total(1990), total(1980)),
        population_gain_1989_1999=val(pop, 1999, "population") - val(pop, 1989, "population"),
        population_growth_1989_1999=growth(pop, "population", 1989, 1999),
        state_8590=growth(pop, "population", 1985, 1990),
        ninth_8590=-growth(pop, "ninth", 1985, 1990),
        unc_9726=growth(data, "residents", 1997, 2026),
        ninth_9726=growth(data, "grade9", 1997, 2026),
        applicants_growth=growth(data, "resident_applications", 1997, 2024),
        offers_growth=growth(data, "resident_acceptances", 1997, 2024),
    )
