"""Optional source audit. Never replace reviewed inputs in place."""

from __future__ import annotations

import argparse
import csv
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urldefrag

from .sources import (
    LOCK,
    RAW,
    ROOT,
    Source,
    catalog,
    digest,
    digest_grads,
    extract,
    manifest,
    spending,
    verify,
)


def check(s: Source, folder: Path, offline: bool) -> tuple[str, str, str, str]:
    upstream = folder / "downloads" / s.id
    copy = folder / "snapshots" / s.snapshot
    try:
        if not offline:
            # Stream into a temporary file. Never treat an HTTP error as an observation.
            part = upstream.with_suffix(".part")
            subprocess.run(
                [
                    "curl",
                    "--fail",
                    "--silent",
                    "--show-error",
                    "--location",
                    "--proto",
                    "=https",
                    "--max-time",
                    "300",
                    "--retry",
                    "2",
                    "--output",
                    str(part),
                    urldefrag(s.url).url,
                ],
                check=True,
            )
            part.replace(upstream)
        out = extract(s, upstream)
        copy.parent.mkdir(exist_ok=True, parents=True)
        copy.write_bytes(out)
        same = out == (RAW / s.snapshot).read_bytes()
        # NCES can append variable JS and API rows may be reordered.
        # Compare observations separately from upstream byte hashes.
        original = RAW / s.snapshot
        if s.id == "N10":
            same = digest_grads(copy) == digest_grads(original)
        if s.id == "PPE":
            same = spending(copy) == spending(original)
        if s.method == "ipeds":

            def ordered(p: Path) -> list[str]:
                return sorted(
                    json.dumps(v, sort_keys=True) for v in json.loads(p.read_text())["results"]
                )

            same = ordered(copy) == ordered(original)
        sha = digest(upstream)
        status = (
            "match" if sha == s.upstream_sha256 and same else ("same extract" if same else "review")
        )
        return s.id, status, sha, digest(copy)
    except Exception as e:
        return s.id, f"error: {e}", "", ""


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "ids", nargs="*", help="Source IDs, e.g. CGR I2024 U2026. Default is all automatic series."
    )
    parser.add_argument(
        "--from-cache", action="store_true", help="Re-extract files already in .cache/downloads"
    )
    parser.add_argument(
        "--lock",
        action="store_true",
        help="Write local input hashes after manual review, without downloading",
    )
    args = parser.parse_args()
    if args.lock:
        if args.ids or args.from_cache:
            parser.error("Use --lock alone")
        LOCK.write_text(manifest())
        verify()
        return
    auto = {k: v for k, v in catalog().items() if v.snapshot}
    if unknown := set(args.ids) - set(auto):
        parser.error(f"Unknown or manual sources: {sorted(unknown)}")
    selected = [auto[k] for k in (args.ids or sorted(auto))]
    folder = ROOT / ".cache"
    (folder / "downloads").mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda s: check(s, folder, args.from_cache), selected))
    with (folder / "audit.csv").open("w", newline="") as f:
        output = csv.writer(f, lineterminator="\n")
        output.writerow(["id", "result", "upstream_sha256", "snapshot_sha256"])
        for row in results:
            output.writerow(row)
            print(row[0], row[1])
    if any(row[1] not in {"match", "same extract"} for row in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
