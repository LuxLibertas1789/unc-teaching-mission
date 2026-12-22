#!/usr/bin/env bash
# Use one build path for local previews and GitHub Pages.
set -euo pipefail
cd "$(dirname "$0")/.."

# Each PDF uses the print sheets from its corresponding HTML page.
uv run --locked python -m unc_enrollment.build
uv run --script scripts/export_pdf.py
# Embed each updated PDF in its page for offline downloads.
uv run --locked python -m unc_enrollment.build
