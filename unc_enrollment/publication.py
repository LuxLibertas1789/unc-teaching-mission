"""Generate portable previews unless a public GitHub Pages destination is specified."""

import os
import re

CC0 = "https://creativecommons.org/publicdomain/zero/1.0/"


def publication_urls(repository: str) -> tuple[str, str]:
    if not repository:
        return "./", ""
    if not re.fullmatch(r"[A-Za-z0-9-]+/[A-Za-z0-9_.-]+", repository):
        raise ValueError("REPORT_REPOSITORY must be owner/repository")
    owner, name = repository.split("/")
    if name in {".", ".."}:
        raise ValueError("Invalid repository name")
    host = owner.lower() + ".github.io"
    path = "" if name.lower() == host else name + "/"
    return f"https://{host}/{path}", f"https://github.com/{repository}/blob/main/"


PUBLIC_URL, SOURCE_URL = publication_urls(os.environ.get("REPORT_REPOSITORY", ""))
REPORT_URL = PUBLIC_URL + "report.html"

# Standalone downloads point to the public study. Hosted builds use their own public repo.
REPOSITORY_URL = (
    SOURCE_URL.removesuffix("/blob/main/")
    or "https://github.com/LuxLibertas1789/unc-teaching-mission"
)
STUDY_LINKS = {
    "Methods": f"{REPOSITORY_URL}/blob/main/METHODS.md",
    "Analysis code": f"{REPOSITORY_URL}/blob/main/unc_enrollment/analysis.py",
    "Source data": f"{REPOSITORY_URL}/tree/main/data",
}
