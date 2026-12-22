from pathlib import Path

import pytest

from unc_enrollment.analysis import Row, crosswalk, ratio, rows, split_growth, summary, val
from unc_enrollment.sources import RAW, RECORDS, catalog, dashboard, ipeds, records, verify


@pytest.fixture(scope="module")
def data() -> dict[int, Row]:
    return rows(crosswalk())


def test_provenance() -> None:
    verify()
    sources = catalog()
    assert len([s for s in sources.values() if s.method == "ipeds"]) == 30
    assert len([s for s in sources.values() if s.snapshot]) == 74
    assert sum(s.method == "ccd-membership" for s in sources.values()) == 26
    assert {s.id for s in sources.values() if s.method == "ese-membership"} == {
        f"ESE{y}" for y in range(67, 77)
    }


def test_historical_ninth_grade_counts_and_sources(data: dict[int, Row]) -> None:
    for fall, count in enumerate(
        (100514, 102409, 101235, 102688, 102540, 101032, 103451, 103957, 107066, 105602),
        start=1967,
    ):
        key = f"ESE{fall - 1900}"
        source = catalog()[key]
        assert len(source.upstream_sha256) == 64
        assert records(RAW / source.snapshot) == [{"fall": str(fall), "grade9": str(count)}]
        row = data[fall + 4]
        assert row["grade9"] == count
        assert row["grade9_src"] == (key if fall < 1970 or fall == 1972 else f"E{fall - 1900}")
        assert row["graduates_src"] == "N98"


def test_graduation_lines_are_independent(data: dict[int, Row]) -> None:
    for y, row in data.items():
        if y < 2006:
            assert row["rate"] is row["rate_src"] is row["cohort"] is row["on_time"] is None
        else:
            assert row["rate"] is not None and row["rate_src"] == ("CR" if y <= 2016 else "CGR")
        if y <= 2025:
            assert row["pct_graduates_of_grade9"] == pytest.approx(
                100 * val(data, y, "graduates") / val(data, y, "grade9")
            )
        else:
            assert row["pct_graduates_of_grade9"] is None
    assert data[1971]["pct_graduates_of_grade9"] == pytest.approx(100 * 68821 / 100514)
    assert round(val(data, 2025, "pct_graduates_of_grade9"), 1) == 80.3
    assert data[2025]["rate"] == 87.8


def test_coverage_and_gaps(data: dict[int, Row]) -> None:
    assert list(data) == list(range(1969, 2027))
    assert sum(r["residents"] is not None for r in data.values()) == 58
    assert sum(r["graduates"] is not None for r in data.values()) == 57
    assert [data[y]["residents"] for y in (1980, 1987, 1990, 1991)] == [2735, 2599, 2647, 2583]
    assert data[2026]["graduates"] is None
    assert data[2026]["pct_graduates"] is None
    assert data[2012]["cohort"] is None and data[2012]["rate"] == 80.4
    assert data[2023]["grade9"] == 130058


def test_residence_filter_and_failure(tmp_path: Path) -> None:
    assert ipeds(RAW / "ipeds/1986.json", 1986) == 2677
    bad = tmp_path / "bad.json"
    bad.write_text('{"next":null,"results":[]}')
    with pytest.raises(ValueError):
        ipeds(bad, 2025)


def test_dashboard_is_not_an_annual_count() -> None:
    assert list(dashboard(RAW / "landing.json"))[-1] == (2026, 89.0, 126720, 112781)


@pytest.mark.parametrize(
    ("year", "entrants", "graduates", "grade9"),
    [(1988, 2729, 67836, 99758), (1997, 2853, 57886, 94369), (2025, 4177, 114694, 142864)],
)
def test_anchor_years(
    data: dict[int, Row], year: int, entrants: int, graduates: int, grade9: int
) -> None:
    r = data[year]
    assert (r["residents"], r["graduates"], r["grade9"]) == (entrants, graduates, grade9)
    assert r["pct_graduates"] == pytest.approx(100 * entrants / graduates)
    assert r["pct_grade9"] == pytest.approx(100 * entrants / grade9)
    assert r["grade9_fall"] == year - 4


def test_every_value_has_lineage(data: dict[int, Row]) -> None:
    sources = catalog()
    for year, row in data.items():
        for key in (k for k in row if k.endswith("_src")):
            src = row[key]
            if row[key[:-4]] is not None:
                assert isinstance(src, str) and src in sources, (year, key)
        for key in ("cohort", "graduates", "grade9"):
            if row[key] is None or row["residents"] is None:
                assert row["pct_" + key] is None
            else:
                expected = ratio(val(data, year, "residents"), val(data, year, key))
                assert row["pct_" + key] == pytest.approx(expected)


def test_peak_and_pooling(data: dict[int, Row]) -> None:
    stats = summary(data)
    available = [y for y in data if data[y]["pct_graduates"] is not None]
    assert max(available, key=lambda y: val(data, y, "pct_graduates")) == 1997
    assert stats["pooled_9496"] == pytest.approx(8100 * 100 / 174292)
    assert stats["grad_gap"] == pytest.approx(1.28679, abs=0.00001)
    assert stats["class_gap"] == pytest.approx(0.09948, abs=0.00001)
    assert data[1997]["pct_both_sectors"] == pytest.approx(285300 / 61451)


def test_growth_split() -> None:
    split = split_growth(104606, 71429, 126720, 112781)
    assert split.size + split.rate == pytest.approx(41352)
    assert split.rate == pytest.approx(23961.10769)
    assert split_growth(100, 60, 150, 90).rate == 0
    assert split_growth(100, 60, 100, 80).size == 0
    with pytest.raises(ValueError):
        split_growth(100, 105, 100, 80)
    with pytest.raises(ValueError):
        ratio(1, 0)


def test_readiness_and_funding(data: dict[int, Row]) -> None:
    assert (data[2019]["act_math"], data[2025]["act_math"]) == (31, 25)
    assert (data[2019]["act_reading"], data[2025]["act_reading"]) == (34, 35)
    assert data[2026]["sat_both"] == 70
    assert data[2017]["system_minimum"] == 54243
    assert data[2014]["spending"] == 10569
    assert data[2018]["fund_share"] == 39


def test_conflicting_publications(data: dict[int, Row]) -> None:
    for record in records(RECORDS / "alternatives.csv"):
        year = int(record["year"])
        field = record["measure"]
        assert data[year][field] == int(record["selected"])
        assert data[year][field + "_src"] == record["selected_source"]
        assert record["alternate"] != record["selected"]
        assert record["source_id"] in catalog()


def test_population_years_and_measures(data: dict[int, Row]) -> None:
    from unc_enrollment.analysis import population

    p = population(data)
    assert (p[1970]["population"], p[1970]["ninth"]) == (5084411, 102688)
    assert (p[1972]["ninth"], p[1972]["ninth_src"]) == (101032, "ESE72")
    assert all(p[y]["ninth"] is not None for y in range(1970, 2026))
    assert p[1997]["ninth"] == 106559 and data[1997]["grade9"] == 94369
    assert (p[2022]["population"], p[2022]["ninth"]) == (10705768, 139678)
    assert p[2026]["annual_registration"] == 132824
    assert p[2025]["ninth"] == 128260
    assert p[2026]["ninth"] is None and p[2026]["ninth_index"] is None
    assert p[1970]["population_index"] == p[1970]["ninth_index"] == 100
    stats = summary(data)
    assert stats["population_long"] == pytest.approx(120.24120, abs=0.0001)
    assert stats["ninth_long"] == pytest.approx(24.90262, abs=0.0001)
    assert (stats["historical_extra"], stats["diploma_extra"]) == (142, 1476)


def test_planning_years(data: dict[int, Row]) -> None:
    from unc_enrollment.analysis import outlook

    plan = outlook(data)
    assert [r["path"] for r in plan.values()] == [
        4299,
        4453,
        4613,
        4779,
        4951,
        5128,
        5313,
        5503,
        5701,
    ]
    assert [y for y, r in plan.items() if r["low"]] == [2027, 2028, 2029, 2030]
    assert plan[2026]["grade9_status"] == "observed" and plan[2026]["path_status"] == "observed"
    for y in range(2027, 2035):
        assert plan[y]["grade9_status"] == ("observed" if y <= 2029 else "projected")
        assert plan[y]["grade9_fall"] == y - 4
        assert plan[y]["grade9_source"] == (f"CCD{y - 4}" if y <= 2029 else "W24")
    assert catalog()["RES2"].url == catalog()["RES"].url + "#page=2"
    for y, r in plan.items():
        assert r["board_source"] == ("RES2" if 2027 <= y <= 2030 else None)
    assert [plan[y]["grade9"] for y in (2027, 2028, 2029)] == [137857, 134005, 128260]
    assert plan[2030]["combined"] == 118193 and plan[2030]["grade9"] == 134185
    assert (plan[2030]["low_gap"], plan[2030]["high_gap"]) == (1049, 1299)
    assert plan[2030]["at_1997_ratio"] == 4057
    assert plan[2030]["low_grade9_pct"] == pytest.approx(600000 / 134185)
    assert plan[2030]["high_grade9_pct"] == pytest.approx(625000 / 134185)
    assert plan[2034]["low_grade9_pct"] is None and plan[2034]["public"] == 114018
    assert data[2026]["graduates"] is None


def test_targets_use_the_same_residency_and_year_as_the_slide(data: dict[int, Row]) -> None:
    from unc_enrollment.analysis import outlook

    plan = outlook(data)
    for y, baseline, fast, diff in [
        (2027, 4384, 4719, 31),
        (2028, 4494, 5144, 106),
    ]:
        assert plan[y]["campus_model_source"] == "MODEL"
        assert plan[y]["model_1B_residents"] == baseline
        assert plan[y]["model_3B_residents"] == fast
        assert plan[y]["model_base_residents"] == plan[y]["low"]
        assert all(key.endswith("_residents") for key in plan[y] if key.startswith("model_"))
        assert (plan[y]["low_above_3B"], plan[y]["high_above_3B"]) == (diff, diff + 250)
    for y in set(plan) - {2027, 2028}:
        assert plan[y]["campus_model_source"] is None
        assert plan[y]["model_3B_residents"] is None and plan[y]["low_above_3B"] is None


def test_investment_series(data: dict[int, Row]) -> None:
    assert [data[y]["effort_pct"] for y in (2006, 2023)] == [2.83, 2.05]
    assert [data[y]["teacher_rank"] for y in (2006, 2012, 2025)] == [27, 46, 43]
    assert [data[y]["education_rank"] for y in (2012, 2026)] == [25, 24]
    assert [data[y]["textbooks"] for y in (2009, 2015, 2026)] == [67.15, 14.86, 37.15]


def test_1985_and_historical_peak(data: dict[int, Row]) -> None:
    y = data[1985]
    assert [
        y[k]
        for k in (
            "resident_applications",
            "resident_acceptances",
            "residents",
            "graduates",
        )
    ] == [5523, 4049, 2709, 67245]
    stats = summary(data)
    assert round(val(data, 1985, "pct_graduates"), 2) == 4.03
    assert "all_1985_pct" not in stats
    assert "all_enrolled" not in y and "nonresidents" not in y
    assert stats["min_1985"] == 3363
    assert stats["pooled_9099"] == pytest.approx(27001 / 600742 * 100)
    assert max((val(data, y, "pct_graduates"), y) for y in range(1969, 2026))[1] == 1997


def test_policy_timing(data: dict[int, Row]) -> None:
    stats = summary(data)
    assert [data[y]["rate"] for y in [2006, 2015, 2026]] == [68.3, 85.6, 89.0]
    assert [stats[k] for k in ["early_gain", "later_gain", "rate_gain"]] == [17.3, 3.4, 20.7]
    assert stats["early_share"] == pytest.approx(100 * 17.3 / 20.7)
    assert round(stats["early_share"], 1) == 83.6


def test_entry_fall_and_outcomes_are_distinct(data: dict[int, Row]) -> None:
    from unc_enrollment.analysis import population

    pop = population(data)
    for y, r in data.items():
        assert r["grade9_fall"] == y - 4
        if y - 4 in pop:
            assert r["grade9"] == pop[y - 4]["ninth"]
            assert r["grade9_src"] == pop[y - 4]["ninth_src"]
    current = data[2026]
    assert (current["grade9_fall"], current["grade9"]) == (2022, 139678)
    assert (current["cohort"], current["on_time"]) == (126720, 112781)
    assert current["pct_grade9"] == pytest.approx(100 * 4299 / 139678)
    assert current["grade9_gap"] is None
    assert round(val(data, 2009, "implied_rate"), 2) == 71.74
    assert data[2009]["rate"] == 71.8


@pytest.mark.parametrize(
    ("base", "completed", "valid"),
    [
        ("grade9", "graduates", set(range(1969, 2026))),
        ("cohort", "on_time", set(range(2006, 2027)) - {2010, 2011, 2012}),
    ],
)
def test_stacks_exhaust_the_reference_count(
    data: dict[int, Row], base: str, completed: str, valid: set[int]
) -> None:
    gap = base + "_gap"
    keys = [f"pct_{completed}_of_{base}", f"pct_{gap}_of_{base}"]
    for y, row in data.items():
        if y not in valid:
            assert all(row[k] is None for k in (gap, *keys))
            continue
        counts = [val(data, y, k) for k in [completed, gap]]
        assert min(counts) >= 0
        assert sum(counts) == row[base]
        parts = [val(data, y, k) for k in keys]
        assert sum(parts) == pytest.approx(100)
        assert parts == pytest.approx([100 * n / val(data, y, base) for n in counts])
    assert data[2026]["cohort_gap"] == 13939
    assert data[2025]["grade9_gap"] == 28170
    assert data[2025]["cohort_gap"] == 15489


def test_opening_uses_observed_entry_classes_and_an_equal_year_mean(data: dict[int, Row]) -> None:
    from unc_enrollment.analysis import ninth_ratios, opening_rows, population

    table = opening_rows(data, population(data))
    assert [(r.first, r.last, r.start, r.end, round(r.change, 1)) for r in table] == [
        (1997, 2025, 7428672, 11197968, 50.7),
        (1993, 2021, 94369, 142864, 51.4),
        (1997, 2025, 2853, 4177, 46.4),
        (1997, 2025, 57886, 114694, 98.1),
    ]
    ratios = ninth_ratios(data)
    assert set(ratios) == set(range(1969, 2027))
    expected = [100 * val(data, y, "residents") / val(data, y, "grade9") for y in ratios]
    metrics = summary(data)
    assert metrics["grade9_years"] == len(expected) == 58
    assert metrics["grade9_average"] == pytest.approx(sum(expected) / len(expected), abs=1e-12)
    assert round(metrics["grade9_average"], 2) == 2.71
    for y in (1997, 2025):
        assert ratios[y] > metrics["grade9_average"] and round(ratios[y]) == 3
    assert round(metrics["ninth_recent"], 1) == 20.4
