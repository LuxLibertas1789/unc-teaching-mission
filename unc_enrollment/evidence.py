"""Build the reports’ source notes from the same observations as the charts."""

from __future__ import annotations

import ast
from dataclasses import asdict, dataclass

from .analysis import Row, readiness_stats, val, years_rounding_to_five
from .sources import RECORDS, ROOT, Source, records

# Each entry stays with its source in the graduation dialog.
GRADUATION_CHANGES = {
    "P09": (
        "2009 · Competency tests",
        "North Carolina dropped separate graduation tests in reading, math and computer skills.",
    ),
    "PGOAL": (
        "2010 · Graduation goals",
        "Lawmakers set annual improvement goals for districts starting with the class of 2011. "
        "The statewide goal was a 90% four-year graduation rate by 2018.",
    ),
    "P10": (
        "2010–11 · Exit exams",
        "The state stopped requiring students to pass five end-of-course exams separately to "
        "graduate. The exams still counted toward course grades, and students still had to "
        "pass the courses. Districts could keep their own exit requirements.",
    ),
    "P22": (
        "2012–13 · More credits",
        "The Future-Ready Core minimum rose from 21 to 22 credits for incoming ninth graders. "
        "They had to earn an additional social studies credit.",
    ),
    "P15study": (
        "2015–16 · Passing grades",
        "Where schools had used a seven-point scale, the new ten-point scale lowered the "
        "minimum grade for a D from 70 to 60.",
    ),
    "PEFFECT": (
        "What the grading change meant",
        "Bowden, Rodriguez and Weingarten estimated that students who first used the new "
        "scale in ninth grade were 3.3 percentage points more likely to graduate. "
        "The study did not measure how much of the statewide increase the new scale explained.",
    ),
    "PCOV": (
        "Spring 2020 · Temporary pandemic rules",
        "Districts could require no more than 22 credits for graduating seniors. Seniors "
        "who were failing a spring course could still earn credit through remote work, "
        "credit recovery or a local assessment.",
    ),
}


@dataclass(frozen=True)
class Reference:
    title: str
    url: str
    preparation: str
    path: str
    extractor: str = ""


@dataclass(frozen=True)
class Note:
    title: str
    explanation: str
    sources: tuple[str, ...]
    functions: tuple[str, ...] = ("crosswalk",)
    download: str = "annual"
    quote: str = ""


def function_links() -> dict[str, str]:
    """Find GitHub line anchors in the actual checkout, including module entry points."""
    links = {}
    for module in ("analysis", "sources", "build"):
        path = f"unc_enrollment/{module}.py"
        for node in ast.parse((ROOT / path).read_text()).body:
            if isinstance(node, ast.FunctionDef):
                links[node.name] = f"{path}#L{node.lineno}-L{node.end_lineno}"
    return links


def references(sources: dict[str, Source]) -> dict[str, Reference]:
    result: dict[str, Reference] = {}

    def add(key: str, text: str, file: str = "", extractor: str = "") -> None:
        source = sources[key]
        if source.snapshot:
            path = "data/raw/" + source.snapshot
        elif file:
            path = "data/records/" + file + ".csv"
        else:
            path = "data/sources.csv"
        if not (ROOT / path).is_file():
            raise ValueError(f"Missing evidence file for {key}")
        result[key] = Reference(source.title, source.url, text, path, extractor)

    add(
        "BOARDPOL",
        "Read sections I, III.B and III.E for applicability, oversight and the fiduciary standard. The quotation is an excerpt from the provision identified above.",
        "duties",
    )
    add(
        "DECK26",
        "Slide 2 reports 4,294 NC first-years. The report uses the UNC System count of 4,299 throughout. The upper target gives 45.6% growth using the slide and 45.4% using the System table. The sources do not explain the five-student difference.",
    )
    add(
        "DECK",
        "On PDF page 40, compare the Resident columns in row 3B with Resolution Base for each year.",
        "campus-model",
    )
    add(
        "ROOMS26",
        "On slide 11 of the infrastructure presentation, UNC says it was still developing its classroom demand and capacity forecast.",
    )
    add(
        "HOUSING26",
        "The housing chart assumes 5,440 first-years in 2027. Page 40 models 5,701 to 5,951 under the resolution. Both figures include nonresidents. The difference of 261 to 511 students is a difference in class sizes, not a projected shortage of beds.",
    )
    add(
        "COSTS",
        "Pages 55–57 distinguish funding for instruction from the capital investment needed for faster growth.",
    )
    add(
        "MINUTES",
        "The November 12 board packet includes the September 23 Strategic Initiatives Committee minutes on pages 26–33. The discussion of the resolution starts on page 31.",
    )
    for record in records(RECORDS / "entrants.csv") + records(RECORDS / "baseline-1970.csv"):
        first, second = record["enrolled_a"], record["enrolled_b"]
        if second:
            text = (
                "We transcribed both in-state enrollment columns for Chapel Hill and added them. "
                f"{int(first):,} + {int(second):,} = {int(first) + int(second):,}."
            )
        elif record["year"] == "2025":
            text = (
                "We read the UNC-CH row in the fall 2025 block of the scanned census table "
                "and transcribed the in-state count of new freshmen."
            )
        else:
            text = (
                "We transcribed the in-state total under Enrollees for Chapel Hill. "
                "Applications and offers are separate columns."
            )
        add(record["source_id"], text, "baseline-1970" if record["year"] == "1970" else "entrants")
    for source in sources.values():
        if source.method == "ipeds":
            add(
                source.id,
                "We selected Chapel Hill (199120), NC residence (37) and the first-year total "
                "(99) for this fall. We checked for one complete result and read enrollment_fall "
                "once to avoid double-counting subgroups.",
                extractor="ipeds",
            )
        elif source.method == "ese-membership":
            add(
                source.id,
                "We checked the survey year and the North Carolina and Grade 9 labels, then "
                "copied cell P45 from the federal workbook into a one-row fall extract.",
                extractor="historical_membership",
            )
        elif source.method == "ccd-membership":
            add(
                source.id,
                "We selected NC (37), the school year and the reported Grade 9 subtotal. "
                "We checked it against the sum of the Category A groups and saved the fall count.",
                extractor="membership",
            )
    for record in records(RECORDS / "grade9.csv"):
        add(
            record["source_id"],
            {
                "ESE65": "We read cell P45 in the 1965 workbook, the North Carolina row and grade 9 column.",
                "G966": "Read fall 1966 on PDF page 37 across to the grade 9 column on page 38. The 1967 row agrees with NCES.",
            }.get(
                record["source_id"],
                "We transcribed the North Carolina row and Grade 9 column for the fall shown. "
                "The public school census includes students repeating the grade.",
            ),
            "grade9",
        )
    add(
        "U2026",
        "We extracted the UNC-CH row from table 4, checked its column count, and removed "
        "the comma from the second numeric field, the current fall’s in-state enrollment.",
        extractor="extract",
    )
    add(
        "G6970",
        "We added the two regular day-school graduate counts for North Carolina in table 9. "
        "For 1969, 32,879 + 34,385 = 67,264. For 1970, 34,241 + 34,645 = 68,886. "
        "The broader 1970 total includes 4,500 equivalency certificates, which we excluded. "
        "A 1975 UNC study lists 67,287 and 67,564 graduates. Substituting those figures "
        "leaves the average at 3.90% and the same six years rounding to 5%.",
        "diplomas",
    )
    add(
        "ALT6970",
        "Table 2 gives different totals for 1969 and 1970. We kept these for comparison "
        "and used the federal table for its separate counts of regular graduates.",
        "alternatives",
    )
    add(
        "N98",
        "We read the North Carolina row on PDF pages 66–68, stripped commas and kept the "
        "first 10, 10 and 6 counts. The last column was a preliminary estimate for 1997.",
        extractor="historical",
    )
    add(
        "W08",
        "We extracted the NC rows on page 112, used the school year’s ending spring and "
        "checked that the public and private columns add up to the published total.",
        extractor="extract",
    )
    add(
        "N10",
        "We removed HTML tags and footnote markers from the North Carolina row, then "
        "read the columns for school years ending in 2006 through 2008.",
        extractor="digest_grads",
    )
    add(
        "W24",
        "We filtered the Data sheet to NC, public schools, all groups and reported actuals. "
        "We used the start of SchoolYear for ninth grade and its end for graduates. "
        "Projections are excluded from historical counts.",
        extractor="wiche_rows",
    )
    add(
        "DPI12",
        "We transcribed the statewide Total in table 12.2 by school year ending in 2020–25. "
        "Annual HS diplomas include late graduates. This extract ends in 2025.",
        "diplomas",
    )
    for key in ("AF06", "AF17", "AF25"):
        add(
            key,
            "We transcribed the NC row from the indexed Digest table, keyed each rate to "
            "the ending spring and left gaps where the selected tables omit a year.",
            "afgr",
        )
    for record in records(RECORDS / "cohorts.csv"):
        if record["count_source"]:
            add(
                record["count_source"],
                "We transcribed statewide counts from the four-year, all-students row and "
                "matched the adjusted class and on-time graduates by graduation year.",
                "cohorts",
            )
    add(
        "CR",
        "We transcribed DPI’s published statewide four-year percentages for 2006–16. "
        "The build checks available headcounts and flags differences over 0.11 percentage "
        "points. The published rate is retained even when headcounts are missing.",
        "cohorts",
    )
    add(
        "CGR",
        "We selected the state (NC-SEA), all students (ALL) and the four-year series (4yr). "
        "We matched each year offset to its rate, adjusted class and on-time graduate count.",
        extractor="dashboard",
    )
    add(
        "BIRTH",
        "We compared the timing of the birth decline in DPI’s projections report with "
        "the later decline in the size of high school classes.",
    )
    add(
        "POP",
        "We converted annual NCPOP estimates from thousands to people, transcribed them by "
        "calendar year and checked coverage from 1970 to 2025.",
        "population",
    )
    add(
        "RES",
        "We transcribed the board’s wording on page 1. The brackets on the page mark "
        "material omitted between the preamble and the passage about the historical norm.",
        "quotes",
    )
    add(
        "RES2",
        "We recorded the lower and upper enrollment targets on page 2 by entering fall. "
        "The target for 2030 is the fourth row of the schedule.",
        "trustees",
    )
    for key in ("JANBOT", "FC1026", "HOMEGRADS", "HOMECOUNT", "DELIVERY", "FIN0426"):
        add(
            key,
            "We recorded the speaker, excerpt and playback time. Captions helped locate "
            "remarks where available. The report standardizes punctuation and number formatting.",
            "quotes",
        )
    add(
        "BLAINE",
        "We took the quotation as published in the news account and recorded the speaker "
        "and excerpt in the quote register.",
        "quotes",
    )
    add(
        "BOG2019",
        "Appendix 5 divides public graduates into three groups by weighted GPA and ACT "
        "composite. We transcribed the rounded counts and divided each by their sum.",
        "readiness",
    )
    add(
        "BOGCOHORT",
        "A separate UNC System report counts 103,927 NC public graduates in 2017. "
        "The exhibit covers fewer students. We cannot classify the rest.",
    )
    add(
        "MODEL",
        "We transcribed the six campus scenarios and the three resolution cases on slide 39.",
        "campus-model",
    )
    for key in ("SCALE23", "WAITLIST", "QUALIFIED"):
        add(
            key, "We recorded the speaker, topic and playback time in the meeting guide.", "meeting"
        )
    for key, text in {
        "ORRSEP": "The September briefing describes the original 2034 goal.",
        "PCORE": "DPI lists graduation requirements by the year students entered ninth grade.",
        "CFIRST": "DPI’s account dates the first statewide four-year cohort results to 2006.",
        "AFMETHOD": "The NCES methods report defines the three enrollment counts in the estimate.",
        "CWEB": "DPI’s dashboard documents the statewide four-year measure.",
        "HOMESCHOOL": "The state report tabulates estimated enrollment by age.",
    }.items():
        add(key, text + " The source register retains the citation and original link.")
    for key, (_, change) in GRADUATION_CHANGES.items():
        add(key, change)
    return result


def annual_notes(year: int, row: Row, data: dict[int, Row]) -> dict[str, Note]:
    notes: dict[str, Note] = {}

    def count(field: str, y: int = year) -> str:
        return f"{val(data, y, field):,.0f}"

    def add(key: str, title: str, text: str, *fields: str, extra: tuple[str, ...] = ()) -> None:
        ids = tuple(str(row[field + "_src"]) for field in fields)
        notes[f"{key}:{year}"] = Note(f"{year} · {title}", text, ids + extra)

    fall = row["grade9_fall"]
    residents, ninth = count("residents"), count("grade9")
    add(
        "residents",
        "In-state first-years at UNC",
        f"{residents} North Carolina residents enrolled as first-years at Chapel Hill in "
        f"fall {year}. The numerator excludes transfers.",
        "residents",
    )
    add(
        "grade9",
        "Earlier ninth-grade enrollment",
        f"{ninth} public ninth graders in fall {fall}. We match that census to {year} by "
        "adding four years to the fall date. This pairs class sizes without tracking individuals.",
        "grade9",
    )
    add(
        "pct_grade9",
        "UNC per 100 earlier ninth graders",
        f"{residents} first-years ÷ {ninth} public ninth graders in fall {fall} × 100 "
        f"= {val(data, year, 'pct_grade9'):.2f} per 100.",
        "residents",
        "grade9",
    )
    if row["graduates"] is not None:
        graduates = count("graduates")
        add(
            "graduates",
            "NC public HS diplomas",
            f"{graduates} HS diplomas in the school year ending in {year}. We use the reported "
            "annual count, including students who took more than four years.",
            "graduates",
        )
        add(
            "pct_graduates",
            "UNC per 100 public HS diplomas",
            f"{residents} in-state first-years ÷ {graduates} public HS diplomas × 100 "
            f"≈ {val(data, year, 'pct_graduates'):.4f}%. We round only for display. "
            "The counts compare group sizes. Some entering students graduated elsewhere or earlier.",
            "residents",
            "graduates",
        )
        add(
            "pct_graduates_of_grade9",
            "HS diplomas per 100 earlier ninth graders",
            f"{graduates} public HS diplomas ÷ {ninth} public ninth graders in fall {fall} × 100 "
            f"= {val(data, year, 'pct_graduates_of_grade9'):.2f} per 100. "
            "Repeaters and late graduates can enter these counts.",
            "graduates",
            "grade9",
        )
        if row["private"] is not None:
            private = count("private")
            add(
                "private",
                "NC private HS diplomas",
                f"We use the private column directly. {graduates} public + {private} private "
                f"= {val(data, year, 'graduates') + val(data, year, 'private'):,.0f} HS diplomas.",
                "private",
            )
            add(
                "pct_both_sectors",
                "Including private HS diplomas",
                f"{residents} ÷ ({graduates} public + {private} private HS diplomas) × 100 "
                f"= {val(data, year, 'pct_both_sectors'):.2f}%. Homeschool HS diplomas are excluded.",
                "residents",
                "graduates",
                "private",
            )
        basis = "rate" if row["rate"] is not None else "afgr"
        inputs = ("graduates", basis) if row[basis] is not None else ("graduates", "grade9")
        rate = val(data, year, "class_basis_rate")
        add(
            "implied_class_size",
            "Estimated starting class and gap",
            f"Divide {graduates} public HS diplomas by the {row['class_basis_method']} "
            f"({rate:.2f}%) to estimate {count('implied_class_size')} students. Subtract "
            f"{graduates} HS diplomas to get a gap of {count('implied_class_gap')}. We round "
            "after calculation. The gap cannot identify dropouts.",
            *inputs,
        )
    if row["afgr"] is not None:
        add(
            "afgr",
            "Federal graduation estimate",
            "NCES divided regular HS diplomas by the mean enrollment in grades 8, 9 and 10 "
            f"in falls {year - 5}, {year - 4} and {year - 3}. We use the published "
            f"{val(data, year, 'afgr'):.1f}% estimate directly.",
            "afgr",
            extra=("AFMETHOD",),
        )
    if row["rate"] is not None:
        rate_text = f"DPI reports {val(data, year, 'rate'):.1f}% graduating within four years. "
        fields = ["rate"]
        if row["cohort"] is not None:
            rate_text += (
                f"As a check, {count('on_time')} on-time graduates ÷ {count('cohort')} "
                f"students in the adjusted class × 100 = {val(data, year, 'implied_rate'):.2f}%. "
                "DPI starts with first-time ninth graders and adjusts for transfers."
            )
            fields.extend(["on_time", "cohort"])
            for field, title in (("on_time", "On-time graduates"), ("cohort", "Adjusted class")):
                add(field, title, rate_text, *fields)
        else:
            rate_text += "Only the published rate is available for this year in our records."
        add("rate", "Four-year graduation rate", rate_text, *fields)
    for base in (1997, 2017, 2026):
        field = f"modeled_grads_{base}"
        keys: tuple[str, ...]
        if base == 1997:
            factor = f"({count('graduates', 1997)} ÷ {count('grade9', 1997)})"
            keys = ("graduates", "grade9")
        else:
            factor = f"{val(data, base, 'rate'):.1f}%"
            keys = ("rate",)
        add(
            field,
            f"Using the {base} rate",
            f"{ninth} ninth graders in fall {fall} × {factor} ≈ {count(field)} estimated "
            f"HS diplomas. Divide {residents} in-state first-years by the unrounded estimate "
            f"and multiply by 100 to get {val(data, year, 'pct_' + field):.2f}%. "
            "The 1997 rate uses annual HS diplomas per earlier ninth grader. DPI’s 2017 and "
            "2026 rates use adjusted cohorts. Applying them to an unadjusted ninth-grade "
            "count gives a scenario, even for the year DPI reported the rate.",
            "grade9",
            "residents",
            extra=tuple(str(data[base][key + "_src"]) for key in keys),
        )
    add(
        "modeled_gpa_act_2017",
        "Using the 2017 college ready rate",
        f"The UNC System exhibit shows about {count('modeled_gpa_act_2017', 2017)} graduates "
        "with a weighted GPA of at least 2.5 and an ACT score of at least 17. Divide by "
        f"the {count('grade9', 2017)} public ninth graders in fall 2013. Apply that same "
        f"fraction to {ninth} ninth graders in fall {fall} to estimate a group of "
        f"{count('modeled_gpa_act_2017')} for {year}. Divide {residents} in-state first-years "
        f"by the unrounded estimate to get {val(data, year, 'pct_modeled_gpa_act_2017'):.2f}%. "
        "The exhibit covers only part of the class. This comparison of class sizes cannot "
        "establish a statewide readiness rate or identify which graduates enrolled.",
        "residents",
        "grade9",
        extra=("BOG2019", str(data[2017]["grade9_src"])),
    )
    return notes


def context_notes(
    quotes: dict[str, dict[str, str]], data: dict[int, Row], plan: dict[int, Row]
) -> dict[str, Note]:
    notes: dict[str, Note] = {}
    for key in (
        "lee_board",
        "october",
        "blaine",
        "return_to_norm",
        "homeschool",
        "homecount",
        "financial",
        "match",
    ):
        row = quotes[key]
        sid = row["source_id"]
        meeting = sid in ("HOMEGRADS", "HOMECOUNT", "DELIVERY")
        notes[sid] = Note(
            row["speaker"],
            {
                "RES": "The 5% benchmark appears on page 1. The enrollment targets are on page 2.",
                "BLAINE": "The population comparison below the quote is the report’s analysis.",
                "HOMEGRADS": "The speaker gave an approximate annual count during the discussion.",
                "HOMECOUNT": "The speaker estimated the number of homeschool graduates.",
                "FIN0426": (
                    "At 31:04 Egerstedt discussed UNC’s duty to serve North Carolinians. "
                    "At 31:32 he named the financial reason. He then discussed how to maintain "
                    "the quality of the student experience. The link starts with the first reason."
                ),
                "DELIVERY": (
                    "Responding to student body president Devin Duncan, Roberts asked for "
                    "flexibility to vary the pace of growth as beds and other facilities open."
                ),
            }.get(sid, "The percentages are the speaker’s own comparison."),
            (sid,),
            ("meeting_guide",) if meeting else ("build",),
            "meeting" if meeting else "sources",
            row["quote"],
        )
    notes["BOG2019"] = Note(
        "What the 2017 GPA and ACT figures measure",
        "About 53,000 met both cutoffs. Another 16,000 met the GPA cutoff and scored below "
        "17 on the ACT. Together that makes 69,000 with a weighted GPA of at least 2.5. "
        "Those 16,000 plus the 23,000 below a 2.5 GPA give about 39,000 who missed "
        "at least one cutoff. The two groups do not overlap. "
        "The chart groups all 23,000 below 2.5 together, so it cannot give an ACT total "
        "across all GPAs. The percentages use the roughly 92,000 graduates shown. "
        "A qualifying SAT score could satisfy the testing requirement. These two measures "
        "alone cannot determine who qualified for admission or who would thrive at Carolina.",
        ("BOG2019", "BOGCOHORT"),
        ("readiness_stats",),
        "sources",
    )
    comparison = readiness_stats(data)
    entrants = val(data, 2017, "residents")
    notes["readiness-comparison"] = Note(
        "Fall 2017 · Same UNC class, two denominators",
        f"Divide {entrants:,.0f} in-state first-years by {val(data, 2017, 'graduates'):,.0f} "
        f"NC public HS diplomas in our annual series to get {val(data, 2017, 'pct_graduates'):.2f}%. "
        f"Divide the same class by the roughly {comparison['readiness_both']:,.0f} graduates "
        f"shown meeting both cutoffs to get about {comparison['readiness_per_both']:.2f}%. "
        f"That is a difference of {comparison['readiness_gap_points']:.2f} percentage points, "
        f"or {comparison['readiness_relative_pct']:.0f}% of the first ratio. "
        "The trustees refer to all graduates. Our historical series uses public HS diplomas only. "
        f"A separate UNC System count of 103,927 public graduates gives {100 * entrants / 103927:.2f}%. "
        "The exhibit covers only part of the class. We don’t know how many of those graduates "
        "applied or enrolled. UNC’s total includes residents from other schools and years.",
        ("I2017", "W24", "BOG2019", "BOGCOHORT", "RES2"),
        ("readiness_stats", "crosswalk"),
    )
    grade = val(plan, 2028, "grade9")
    smallest = val(plan, 2028, "model_1A_residents")
    notes["plans"] = Note(
        "Two proposals, the same ninth-grade class",
        "The chancellor’s original 2034 goal covers total undergraduate growth across "
        "all four years. The board’s targets count entering residents each fall. "
        "Compare the fall 2028 in-state first-years in each plan with the same "
        f"{grade:,.0f} NC public ninth graders already counted in fall 2024. "
        f"Scenario 1A, the smallest campus model, gives {smallest:,.0f} ÷ {grade:,.0f} "
        f"× 100 = {100 * smallest / grade:.2f}. The board’s low end gives "
        f"{val(plan, 2028, 'low'):,.0f} ÷ {grade:,.0f} × 100 = "
        f"{val(plan, 2028, 'low_grade9_pct'):.2f}. Both exceed the 1994 high. "
        "These are scenarios. Enrollment for 2028 is still unknown.",
        ("DECK", "MODEL", "RES2", "CCD2024", "ORRSEP", "SCALE23"),
        ("outlook",),
        "outlook",
    )
    notes["WAITLIST"] = Note(
        "Jim Blaine on the waitlist",
        "Blaine asked trustees to distinguish roughly 2,000 waitlisted North Carolinians "
        "from 4,000 who enrolled. The recording starts with his comparison.",
        ("WAITLIST",),
        ("meeting_guide",),
        "meeting",
        quotes["hairs"]["quote"],
    )
    notes["wait-count"] = Note(
        "What the board counted",
        "Page 1 reports a two-year average of about 2,000 in-state students per year "
        "who were waitlisted and ultimately denied admission. We don’t know how many "
        "would have enrolled if offered a place or how the next pool would change.",
        ("RES",),
        (),
        "sources",
    )
    notes["QUALIFIED"] = Note(
        "Ralph Meekins on readiness",
        "Meekins supported expansion on two conditions. Incoming students should be "
        "qualified and the university should be ready for them.",
        ("QUALIFIED",),
        ("meeting_guide",),
        "meeting",
        quotes["ready"]["quote"],
    )
    notes["guardrails"] = Note(
        "What would trigger a pause?",
        "Item 1 of the September resolution calls for protecting admissions standards, "
        "education and the student experience. The following items set enrollment "
        "targets by year. The board gives no comparable thresholds for class size, "
        "access to required courses or housing that would slow the schedule.",
        ("RES2",),
        (),
        "sources",
    )
    notes["decades"] = Note(
        "How 2026 compares with every earlier decade",
        "For each year, divide UNC in-state first-years by NC public ninth graders four "
        "falls earlier and multiply by 100. Average ten consecutive annual ratios, giving "
        "each year equal weight. Move forward one year at a time from 1969–78 to 2016–25. "
        "The highest of the 48 averages was 2.91 in 1990–99. Only 1994 exceeded 2026 as "
        "an individual year. These counts compare class sizes and cannot identify which "
        "ninth graders enrolled at UNC. The annual file gives the sources for all 58 years.",
        ("U2026", "W24", "I1994", "D92", "U1969", "ESE65"),
        ("benchmark_stats", "ninth_ratios", "crosswalk"),
    )
    start = val(data, 2026, "residents")
    notes["RES2"] = Note(
        "The trustees’ 2030 enrollment target",
        f"The range is {val(plan, 2030, 'low'):,.0f} to {val(plan, 2030, 'high'):,.0f}. "
        f"Subtracting {start:,.0f} enrolled in 2026 from each end gives "
        f"{val(plan, 2030, 'low_extra'):,.0f} to {val(plan, 2030, 'high_extra'):,.0f} "
        "additional in-state first-years.",
        ("RES2", "U2026"),
        ("outlook", "crosswalk"),
        "outlook",
        quotes["target"]["quote"],
    )
    notes["board"] = Note(
        "One possible calculation of 3.2%",
        f"{start:,.0f} ÷ 125,000 × 100 ≈ 3.44%. Including the additional 10,000 discussed "
        f"in committee gives {start:,.0f} ÷ 135,000 × 100 ≈ 3.18%, or 3.2% to one decimal. "
        "The resolution does not specify the calculation.",
        ("RES", "U2026", "HOMEGRADS", "HOMECOUNT"),
        ("summary", "crosswalk"),
        "meeting",
    )
    notes["DPI12"] = Note(
        "Annual diploma count for 2026",
        "The annual series stops in 2025. The 2026 cohort report counts on-time graduates "
        "only, so the annual count and ratios that require it stay blank.",
        ("DPI12", "CGR"),
    )
    notes["HOMESCHOOL"] = Note(
        "Homeschool enrollment",
        "Enrollment by age cannot establish an annual diploma count. The 10,000 figure "
        "comes from the September discussion and enters only the illustrative calculation.",
        ("HOMESCHOOL", "HOMECOUNT"),
        ("summary",),
        "meeting",
    )
    for sid in ("AF06", "AF17", "AF25", "AFMETHOD"):
        notes[sid] = Note(
            "The federal graduation estimate",
            "NCES divides regular HS diplomas by average enrollment in grades 8, 9 and 10 in "
            "successive years. We use the published percentages and retain gaps between years.",
            (sid, "AFMETHOD") if sid != "AFMETHOD" else (sid, "AF06", "AF17", "AF25"),
        )
    notes["standards"] = Note(
        "NC graduation standards, 2000–2020",
        "North Carolina set a goal of graduating more students in four years. Some changes "
        "removed barriers to a diploma. Others raised requirements. The statewide rate had "
        f"already risen from {val(data, 2006, 'rate'):.1f}% in 2006 to "
        f"{val(data, 2015, 'rate'):.1f}% by spring 2015, before the grading scale changed. "
        "These records cannot tell us how much of the overall increase each policy caused.",
        (*GRADUATION_CHANGES, "CR"),
        download="sources",
    )
    notes["PCORE"] = Note(
        "NC graduation requirements",
        "DPI groups requirements by the year a student first entered ninth grade.",
        ("PCORE",),
    )
    for sid in ("CFIRST", "CWEB"):
        notes[sid] = Note(
            "DPI’s four-year rate",
            "DPI divides on-time graduates by an adjusted class of first-time ninth graders. "
            "We align each published statewide rate to its graduation year, starting in 2006.",
            (sid, "CR", "CGR"),
        )
    notes["N98"] = Note(
        "Annual public HS diplomas, 1969–2025",
        "We joined six releases by ending spring. The chart uses one reported public "
        "total per year. Its upper segment estimates the gap to the starting class.",
        ("G6970", "N98", "W08", "N10", "W24", "DPI12"),
    )
    return notes


def summary_notes(
    data: dict[int, Row], pop: dict[int, Row], m: dict[str, float]
) -> dict[str, Note]:
    """Explain the summary’s comparisons in addition to the individual annual values."""
    rounded = ", ".join(map(str, years_rounding_to_five(data)))
    peak = max(range(1990, 2000), key=lambda year: val(data, year, "residents"))
    earlier, later = (val(data, y, "residents") for y in (1984, 1997))
    diplomas_84, diplomas_97 = (val(data, y, "graduates") for y in (1984, 1997))
    if peak != 1997 or earlier <= later:
        raise ValueError(
            "Review the 1984 comparison against the largest in-state class of the 1990s"
        )
    return {
        "growth": Note(
            "How much did the two groups grow?",
            "Each line starts at zero in 1970. Divide each fall’s enrollment by its 1970 "
            "count, subtract one and multiply by 100. By 2025, UNC in-state first-years "
            f"rose from {val(pop, 1970, 'residents'):,.0f} to {val(pop, 2025, 'residents'):,.0f}. "
            f"Public ninth grade rose from {val(pop, 1970, 'ninth'):,.0f} to "
            f"{val(pop, 2025, 'ninth'):,.0f}. This compares growth over the same 55 years. "
            "The four-year shift applies only to the later class-size comparison.",
            ("U1970", "U2025", "E70", "CCD2025"),
            ("population", "crosswalk"),
            "population",
        ),
        "norm": Note(
            "How often did UNC reach 5%?",
            "Divide in-state first-years each fall by NC public HS diplomas that spring "
            "and multiply by 100. Including private and homeschool graduates would increase "
            f"the denominator and lower the percentage. The {m['diploma_years']:.0f} annual percentages average "
            f"{m['diploma_average']:.2f}%, with each year weighted equally. The highest was "
            f"{val(data, 1997, 'pct_graduates'):.2f}% in 1997. Only values at or above 4.5% "
            f"round up to 5% in this series. Rounding once gives {rounded}. "
            "The annual data identify each year’s two sources.",
            ("RES", "U1969", "G6970", "ALT6970", "U1997", "W08", "N98", "N10", "W24", "DPI12"),
            ("years_rounding_to_five", "benchmark_stats", "crosswalk"),
        ),
        "class_1984": Note(
            "How did 1984 compare with every year of the 1990s?",
            f"UNC enrolled {earlier:,.0f} in-state first-years in 1984. The largest in-state "
            f"class from 1990 through 1999 was {later:,.0f} in {peak}, or {earlier - later:,.0f} fewer. "
            f"NC public schools awarded {diplomas_84:,.0f} diplomas in 1984 and {diplomas_97:,.0f} "
            f"in 1997, a drop of {diplomas_84 - diplomas_97:,.0f}. That smaller diploma count "
            f"raised the ratio from {val(data, 1984, 'pct_graduates'):.2f}% to "
            f"{val(data, 1997, 'pct_graduates'):.2f}%. The annual data list every year and its sources.",
            ("U1984", "U1997", "N98", "W08"),
            ("crosswalk",),
        ),
        "graduates": Note(
            "Why did the enrollment share rise?",
            "The shaded years are 1990–99. Read HS diplomas on the left scale and UNC "
            "first-years on the right. For each decade, divide total enrollment by total "
            f"public HS diplomas. In the 1980s, {m['entrants_8089']:,.0f} ÷ "
            f"{m['public_80s']:,.0f} = {m['pooled_8089']:.2f}%. In the 1990s, "
            f"{m['entrants_9099']:,.0f} ÷ {m['public_90s']:,.0f} = {m['pooled_9099']:.2f}%. "
            f"That’s {m['public_80s'] - m['public_90s']:,.0f} fewer HS diplomas and "
            f"{m['entrants_8089'] - m['entrants_9099']:,.0f} fewer first-years. The smaller "
            "number of graduates raised the share. The timing of the birth decline helps "
            "explain smaller classes, but these counts cannot measure its precise effect. "
            "See the annual file for each year’s sources.",
            ("BIRTH", "N98", "W08", "U1980", "U1989", "U1990", "U1999", "I2005"),
            ("summary", "benchmark_stats", "crosswalk"),
        ),
        "rates": Note(
            "Two ways to measure high school graduation",
            "NCES estimated the starting class by averaging enrollment in grades 8, 9 and 10 "
            "in successive years. It divided regular HS diplomas by that estimate. Starting "
            "in 2006, NC DPI tracked first-time ninth graders, adjusted for transfers and "
            "counted graduates within four years. The lines overlap because they use different "
            "methods. Compare changes within each series. Missing estimates are left blank.",
            ("AFMETHOD", "AF06", "AF17", "AF25", "CFIRST", "CR", "CGR", "CWEB"),
        ),
        "readiness": Note(
            "Which graduates does the benchmark count?",
            "The trustees’ denominator includes high school graduates regardless of GPA or "
            "test scores. The UNC System’s 2017 exhibit shows about 53,000 graduates at or "
            "above both a weighted 2.5 GPA and an ACT score of 17, 16,000 at or above the "
            "GPA cutoff but below 17, and 23,000 below the GPA cutoff. That gives "
            "53,000 ÷ 92,000 ≈ 58% and 39,000 ÷ 92,000 ≈ 42%. The chart covers only part "
            "of the class. An SAT score could also satisfy the test requirement. These "
            "two cutoffs alone cannot establish who was eligible or ready for college.",
            ("BOG2019", "BOGCOHORT", "RES", "RES2"),
            ("readiness_stats",),
            "sources",
        ),
        "ratio": Note(
            "Why count ninth graders four years earlier?",
            "Most students who start ninth grade reach college age about four years later. "
            "A change in graduation rules can change how many receive HS diplomas without "
            "changing the size of that starting class. For fall 2026, divide "
            f"{val(data, 2026, 'residents'):,.0f} in-state first-years by "
            f"{val(data, 2026, 'grade9'):,.0f} NC public ninth graders in fall 2022 and multiply "
            f"by 100. The result is {val(data, 2026, 'pct_grade9'):.2f}. Only 1994 was higher. "
            "The public count includes repeaters and omits private and home schools. "
            "These totals compare class sizes and cannot tell us which individuals enrolled.",
            ("U2026", "W24", "I1994", "D92", "U1969", "ESE65"),
            ("crosswalk", "benchmark_stats"),
        ),
        "periods": Note(
            "How do the 2020s compare with the 1990s?",
            "For each fall, divide UNC’s in-state first-year enrollment by NC public ninth "
            "graders four falls earlier and multiply by 100. Average these yearly ratios "
            f"before rounding. The seven years from 2020 through 2026 average "
            f"{m['grade9_mean_2020_2026']:.2f} per 100. The strongest earlier full calendar "
            f"decade was 1990–99 at {m['grade9_mean_1990_1999']:.2f}. We compare with the "
            "1970s, 1980s, 1990s, 2000s and 2010s. The records begin in 1969, and the current "
            "decade is incomplete. The annual file lists the sources for each year.",
            ("U1990", "D90", "U1999", "D98", "U2026", "W24"),
            ("benchmark_stats", "crosswalk"),
        ),
    }


def governance_notes(
    quotes: dict[str, dict[str, str]], data: dict[int, Row], plan: dict[int, Row]
) -> dict[str, Note]:
    """Distinguish a legal requirement from the questions this report asks about it."""
    notes = {
        row["key"]: Note(
            row["section"], row["explanation"], (row["source_id"],), (), "sources", row["quote"]
        )
        for row in records(RECORDS / "duties.csv")
    }
    start = val(data, 2026, "residents")
    low = val(plan, 2030, "low")
    high = val(plan, 2030, "high")
    notes["expansion"] = Note(
        "The 2030 request compared with fall 2026",
        f"The trustees asked the chancellor to enroll {low:,.0f}–{high:,.0f} in-state first-years in 2030. "
        f"Compared with {start:,.0f} in fall 2026, that is {val(plan, 2030, 'low_change'):.1f}% to "
        f"{val(plan, 2030, 'high_change'):.1f}% growth. At the upper end, ({high:,.0f} − {start:,.0f}) ÷ {start:,.0f} × 100 "
        f"rounds to {val(plan, 2030, 'high_change'):.0f}%. These are targets for one entering class. "
        "Item 1 asks UNC to preserve admissions standards and educational quality.",
        ("RES2", "U2026", "DECK26"),
        ("outlook", "crosswalk"),
        "sources",
        quotes["target"]["quote"],
    )
    observed = [
        val(data, y, "pct_graduates") for y, row in data.items() if row["graduates"] is not None
    ]
    notes["historic_basis"] = Note(
        "A high point or a historic norm?",
        "The resolution refers to all NC high school graduates. The report compares resident first-years with public high school graduates. "
        f"The 1969–2025 average was {sum(observed) / len(observed):.2f} per 100. "
        f"The peak was {val(data, 1997, 'pct_graduates'):.2f} in 1997. Only {len(years_rounding_to_five(data))} of {len(observed)} years round to 5%. "
        "Adding private and home school graduates would lower these ratios. The counts do not track individual students.",
        ("RES", "U1969", "G6970", "ALT6970", "U1997", "W08", "N98", "N10", "W24", "DPI12"),
        ("crosswalk", "benchmark_stats", "years_rounding_to_five"),
        "annual",
        quotes["return_to_norm"]["quote"],
    )
    notes["briefing"] = Note(
        "What did the September slides show?",
        "James Orr compared six scenarios with the proposed resolution. Even its lower targets exceeded the largest modeled in-state entering classes "
        f"by {val(plan, 2027, 'low_above_3B'):.0f} students in 2027 and {val(plan, 2028, 'low_above_3B'):.0f} in 2028. "
        "Nathan Knuffman described how timing affects facilities and funding. The packet contains no historical series for the 5% claim. "
        "It cannot tell us what other analyses trustees received.",
        ("DECK", "COSTS", "ROOMS26", "HOUSING26", "RES2"),
        ("outlook",),
        "sources",
    )
    notes["discussion"] = Note(
        "What did trustees discuss before the vote?",
        "The minutes say trustees received a draft the previous evening. They discussed demographic projections, staffing and housing. "
        "Chancellor Roberts said growth should keep pace with available facilities. The minutes summarize the discussion and do not establish whether anyone breached a duty.",
        ("MINUTES", "DELIVERY", "RES2"),
        (),
        "sources",
    )
    return notes


def evidence(
    sources: dict[str, Source],
    quotes: dict[str, dict[str, str]],
    data: dict[int, Row],
    population: dict[int, Row],
    plan: dict[int, Row],
    summary_metrics: dict[str, float] | None = None,
) -> dict[str, object]:
    notes = context_notes(quotes, data, plan)
    for year, row in data.items():
        notes.update(annual_notes(year, row, data))
    for year, field, title in (
        (1970, "residents", "UNC in-state first-years"),
        (1970, "ninth", "Public ninth graders"),
        (2025, "ninth", "Public ninth graders"),
    ):
        sid = str(population[year][field + "_src"])
        notes[sid] = Note(
            f"Fall {year} · {title}",
            f"We use {val(population, year, field):,.0f} students in the same-fall comparison. "
            "This series uses the year of enrollment without a four-year shift.",
            (sid,),
            ("population", "state_membership") if sid == "CCD2025" else ("population",),
            "population",
        )
    for year, row in population.items():
        if row["ninth"] is None:
            continue
        for field, label in (
            ("ninth", "Public ninth graders"),
            ("residents", "UNC in-state first-years"),
            ("population", "NC resident population"),
        ):
            if field == "population" and year != 2025:
                continue
            first = val(population, 1970, field)
            last = val(population, year, field)
            notes[f"{field}_growth:{year}"] = Note(
                f"{label} · 1970 to {year}",
                f"({last:,.0f} in {year} ÷ {first:,.0f} in 1970 − 1) × 100 "
                f"= {100 * (last / first - 1):.1f}%. The comparison uses calendar years "
                "without shifting ninth grade.",
                (str(population[1970][field + "_src"]), str(row[field + "_src"])),
                ("summary", "population") if field == "population" else ("population", "crosswalk"),
                "population",
            )
    if summary_metrics is not None:
        keys = (
            "population_growth:2025",
            "residents_growth:2025",
            "ninth_growth:2025",
            "pct_graduates:1997",
            "afgr:1997",
            "rate:2006",
            "rate:2017",
            "standards",
        )
        notes = {key: notes[key] for key in keys}
        notes.update(summary_notes(data, population, summary_metrics))
    notes.update(governance_notes(quotes, data, plan))
    refs = references(sources)
    functions = function_links()
    used = {sid for note in notes.values() for sid in note.sources}
    code = {key for note in notes.values() for key in note.functions}
    code.update(refs[sid].extractor for sid in used if refs[sid].extractor)
    return {
        "change_labels": {key: label for key, (label, _) in GRADUATION_CHANGES.items()},
        "references": {sid: asdict(refs[sid]) for sid in sorted(used)},
        "notes": {key: asdict(note) for key, note in notes.items()},
        "functions": {key: functions[key] for key in sorted(code)},
    }
