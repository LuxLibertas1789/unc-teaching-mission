"""Extract the same public records from downloads and versioned snapshots."""

from __future__ import annotations

import csv
import hashlib
import html
import io
import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from zipfile import ZipFile

import xlrd  # type: ignore[import-untyped]
from openpyxl import load_workbook
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
RAW = DATA / "raw"
RECORDS = DATA / "records"
LOCK = DATA / "SHA256SUMS"


@dataclass(frozen=True)
class Source:
    id: str
    title: str
    url: str
    method: str
    snapshot: str
    upstream_sha256: str
    assembled_on: str


def records(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def catalog() -> dict[str, Source]:
    rows = records(DATA / "sources.csv")
    result = {r["id"]: Source(**r) for r in rows}
    if len(result) != len(rows) or any(not r.url.startswith("https://") for r in result.values()):
        raise ValueError("Duplicate source key or invalid URL")
    return result


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def manifest() -> str:
    return "".join(
        f"{digest(p)}  {p.relative_to(DATA).as_posix()}\n"
        for p in sorted(DATA.rglob("*"))
        if p.is_file() and p != LOCK and not p.name.startswith(".")
    )


def verify() -> None:
    if LOCK.read_text() != manifest():
        raise ValueError("Data differs from SHA256SUMS. Review before updating the lock.")
    sources = catalog()
    for path in RECORDS.glob("*.csv"):
        for row in records(path):
            for k in ("source_id", "count_source", "rate_source", "rank_source"):
                if row.get(k) and row[k] not in sources:
                    raise KeyError(f"Unregistered {row[k]} in {path}")
    expected = {s.snapshot for s in sources.values() if s.snapshot}
    if expected != {
        p.relative_to(RAW).as_posix()
        for p in RAW.rglob("*")
        if p.is_file() and not p.name.startswith(".")
    }:
        raise ValueError("Snapshot inventory and source catalog differ")
    for s in sources.values():
        if (
            s.method in {"ipeds", "html", "dashboard", "pdf"}
            and digest(RAW / s.snapshot) != s.upstream_sha256
        ):
            raise ValueError(f"Snapshot does not match original bytes for {s.id}")


def ipeds(path: Path, year: int) -> int:
    response = json.loads(path.read_text())
    rows = [
        r
        for r in response["results"]
        if (r["year"], r["unitid"], r["state_of_residence"], r["type_of_freshman"])
        == (year, 199120, 37, 99)
    ]
    if response["next"] or len(rows) != 1:
        raise ValueError(f"Expected one UNC-CH resident total for {year}")
    return int(rows[0]["enrollment_fall"])


def dashboard(path: Path) -> Iterator[tuple[int, float, int, int]]:
    d = json.loads(path.read_text())
    if (d["state"]["c"], d["subgroup"]) != ("NC-SEA", "ALL"):
        raise ValueError("Expected NC statewide, all students")
    type_index = d["cohortTypes"].index("4yr")
    [row] = [r for r in d["state"]["s"] if r[0] == type_index]
    for offset, rate, count, grads in zip(d["dy"], row[1], row[3], row[4], strict=True):
        yield d["y0"] + offset, rate, count, grads


def pdf_rows(reader: PdfReader, number: int) -> list[str]:
    txt = reader.pages[number - 1].extract_text(extraction_mode="layout")
    return [" ".join(line.split()) for line in txt.splitlines() if line.strip()]


def historical(path: Path) -> Iterator[tuple[int, int]]:
    reader = PdfReader(path)
    for page, start, n in [(66, 1971, 10), (67, 1981, 10), (68, 1991, 6)]:
        [row] = [entry for entry in pdf_rows(reader, page) if entry.startswith("North Carolina ")]
        # Table 19 ends with a preliminary 1997 column. Use the later count instead.
        cells = re.findall(r"\b\d{2},\d{3}\b", row)
        if len(cells) != (7 if page == 68 else n):
            raise ValueError(f"Unexpected Table 19 layout on page {page}")
        for year, cell in enumerate(cells[:n], start):
            yield year, int(cell.replace(",", ""))


def html_counts(path: Path) -> list[int]:
    """Get NC row in the two fixed NCES Digest tables. Ignore superscript notes."""
    text = path.read_bytes().decode("utf-8", errors="replace")
    rows = re.findall(r"<tr\b.*?</tr>", text, re.I | re.S)
    lines = [" ".join(html.unescape(re.sub("<[^>]+>", " ", r)).split()) for r in rows]
    [line] = [entry for entry in lines if entry.startswith("North Carolina ")]
    return [int(x.replace(",", "")) for x in line.split()[2:] if re.fullmatch(r"\d[\d,]{2,}", x)]


def spending(path: Path) -> dict[int, int]:
    values = html_counts(path)
    if len(values) != 30:
        raise ValueError("Table 236.65 layout changed")
    # End year, constant 2022–23 dollars. Select only the contiguous span.
    return dict(zip(range(2011, 2022), values[19:], strict=True))


def digest_grads(path: Path) -> dict[int, int]:
    cells = html_counts(path)
    if len(cells) != 11:
        raise ValueError("Digest 2010 table 111 layout changed")
    return dict(zip(range(2006, 2009), cells[7:10], strict=True))


def wiche_rows(path: Path) -> bytes:
    """Small, stable extract. Use SchoolYear for the fall of enrollment in each grade."""
    workbook = load_workbook(io.BytesIO(path.read_bytes()), read_only=True, data_only=True)
    stream = io.StringIO()
    out = csv.writer(stream, lineterminator="\n")
    it = iter(workbook["Data"].values)
    header = next(it)[:9]
    if header != (
        "Stabbr",
        "StateRegionUS",
        "ClassOf",
        "SchoolYear",
        "SchoolSector",
        "Grade",
        "RaceEthnicity",
        "Students",
        "ActualProjected",
    ):
        raise ValueError("WICHE workbook layout changed")
    out.writerow(header)
    for row in it:
        if row[0] != "NC" or row[6] != "Total/any":
            continue
        start = int(str(row[3])[:4])
        public = row[4] == "Public (total, any)"
        if row[8] == "Reported/Actual" and public:
            if (row[5] == "High school graduates" and 2008 <= start <= 2018) or (
                row[5] == "9th" and 2008 <= start <= 2022
            ):
                out.writerow(row[:9])
        elif row[8] == "Projection" and (
            (
                row[5] == "High school graduates"
                and 2025 <= start <= 2033
                and (public or row[4] in {"Private (total, any)", "Grand Total (public+private)"})
            )
            or (public and row[5] == "9th" and 2023 <= start <= 2030)
        ):
            out.writerow(row[:9])
    workbook.close()
    return stream.getvalue().encode()


def historical_membership(path: Path, source_id: str) -> bytes:
    """NCES historical state enrollment tables, North Carolina × Grade 9 at P45."""
    sheet = xlrd.open_workbook(path).sheet_by_index(0)
    fall = 1900 + int(source_id.removeprefix("ESE"))
    title = sheet.cell_value(0, 0).strip()
    value = sheet.cell_value(44, 15)
    if (
        sheet.name != source_id
        or not title.startswith(f"Table {source_id}. Enrollment in public")
        or not title.endswith(f"Fall {fall}")
        or sheet.cell_value(44, 0).strip(" .") != "North Carolina"
        or sheet.cell_value(2, 15) != "Grade 9"
        or not isinstance(value, float)
        or not value.is_integer()
        or value <= 0
    ):
        raise ValueError(f"Review NCES table {source_id}, grade 9 in fall {fall}")
    return f"fall,grade9\n{fall},{int(value)}\n".encode()


def membership(path: Path, fall: int) -> bytes:
    """NCES state membership, fall ninth-grade subtotal including repeaters."""
    with ZipFile(path) as archive:
        if fall <= 2007:
            [name] = [n for n in archive.namelist() if n.lower().endswith(".xls")]
            workbook = xlrd.open_workbook(file_contents=archive.read(name))
            sheet = workbook.sheet_by_index(0)
            fields = [str(k).strip() for k in sheet.row_values(0)]
            states = [
                dict(zip(fields, sheet.row_values(i), strict=True)) for i in range(1, sheet.nrows)
            ]
            [nc] = [
                r
                for r in states
                if str(r.get("STABR", r.get("STATE"))).strip().upper() in {"NC", "NORTH CAROLINA"}
            ]
            if not name.lower().startswith(f"st{fall % 100:02d}"):
                raise ValueError(f"Unexpected NCES workbook for {fall}")
            column = "Grade 9 Students" if fall < 1992 else "G09"
            ninth = int(float(nc[column]))
        else:
            [name] = [n for n in archive.namelist() if n.lower().endswith(".csv")]
            reader = csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))
            groups = [
                r
                for r in reader
                if r["ST"] == "NC"
                and r["FIPST"] == "37"
                and r["SCHOOL_YEAR"] == f"{fall}-{fall + 1}"
                and r["GRADE"] == "Grade 9"
            ]
            [row] = [r for r in groups if r["TOTAL_INDICATOR"] == "Subtotal 4 - By Grade"]
            ninth = int(row["STUDENT_COUNT"])
            categories = sum(
                int(r["STUDENT_COUNT"])
                for r in groups
                if r["TOTAL_INDICATOR"].startswith("Category Set A ")
            )
            if row["DMS_FLAG"] != "Reported" or ninth != categories:
                raise ValueError(f"Review {fall} state total for grade 9")
    if ninth <= 0:
        raise ValueError(f"Invalid membership for {fall}")
    return f"fall,grade9\n{fall},{ninth}\n".encode()


def extract(source: Source, path: Path) -> bytes:
    """Turn a fresh upstream file into the exact form used by the offline build."""
    if source.method == "ese-membership":
        return historical_membership(path, source.id)
    if source.method == "ccd-membership":
        return membership(path, int(source.id[3:]))
    if source.id == "W24":
        return wiche_rows(path)
    if source.id == "W08":
        selected = [
            entry
            for entry in pdf_rows(PdfReader(path), 112)
            if re.match(r"^(?:199[6-9]|200[0-4])-", entry)
        ]
        if len(selected) != 9:
            raise ValueError("WICHE state table layout changed")
        return ("\n".join(selected) + "\n").encode()
    if source.id in {"A25", "U2026"}:
        page, label = (1, "North Carolina ") if source.id == "A25" else (73, "UNC-CH ")
        [line] = [entry for entry in pdf_rows(PdfReader(path), page) if entry.startswith(label)]
        return (line + "\n").encode()
    if source.method == "ipeds":
        ipeds(path, int(source.id[1:]))
    elif source.method == "dashboard":
        list(dashboard(path))
    elif source.id == "N10":
        digest_grads(path)
    elif source.id == "PPE":
        spending(path)
    elif source.id == "N98":
        list(historical(path))
    else:
        raise ValueError(f"{source.id} is manually sourced")
    return path.read_bytes()
