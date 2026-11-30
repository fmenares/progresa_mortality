#!/usr/bin/env bash
# Build the Word version of the paper in the repository root:
#   bash docx_export/make_docx.sh          -> main.docx       (from main.tex)
#   bash docx_export/make_docx.sh iadb     -> main_iadb.docx  (from main_iadb.tex, IDB styling)
# Needs: latexmk/pdflatex, pandoc (3.x), pdftoppm (poppler), python3 with python-docx.
# Works on a temporary copy of the repository, so no build files are left behind.
set -euo pipefail
mode="${1:-main}"
case "$mode" in main) stem=main ;; iadb) stem=main_iadb ;; *) echo "usage: $0 [main|iadb]"; exit 1 ;; esac
repo="$(cd "$(dirname "$0")/.." && pwd)"
build="$(mktemp -d)"
trap 'rm -rf "$build"' EXIT
tar -C "$repo" --exclude=.git -cf - . | tar -C "$build" -xf -
cd "$build"
# the .aux file supplies table, figure, equation and appendix numbers
latexmk -pdf -silent "$stem.tex" >/dev/null 2>&1 || true
latexmk -pdf -silent "$stem.tex" >/dev/null 2>&1 || true
[ -f "$stem.aux" ] || { echo "$stem.tex did not build (no $stem.aux)"; exit 1; }
python3 docx_export/flatten.py "$mode"
pandoc "${stem}_flat.tex" -f latex -t docx \
  --lua-filter=docx_export/refs.lua --citeproc --bibliography=bibliography.bib \
  --number-sections -o main_raw.docx
python3 docx_export/post.py main_raw.docx "$repo/$stem.docx" "$mode"
echo "Wrote $repo/$stem.docx"
