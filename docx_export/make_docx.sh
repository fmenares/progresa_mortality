#!/usr/bin/env bash
# Build main.docx (Word version of main.tex) in the repository root.
#   bash docx_export/make_docx.sh
# Needs: latexmk/pdflatex, pandoc (3.x), pdftoppm (poppler), python3 with python-docx.
# Works on a temporary copy of the repository, so no build files are left behind.
set -euo pipefail
repo="$(cd "$(dirname "$0")/.." && pwd)"
build="$(mktemp -d)"
trap 'rm -rf "$build"' EXIT
tar -C "$repo" --exclude=.git -cf - . | tar -C "$build" -xf -
cd "$build"
# main.aux supplies table, figure, equation and appendix numbers
latexmk -pdf -silent main.tex >/dev/null 2>&1 || true
latexmk -pdf -silent main.tex >/dev/null 2>&1 || true
[ -f main.aux ] || { echo "main.tex did not build (no main.aux)"; exit 1; }
python3 docx_export/flatten.py
pandoc main_flat.tex -f latex -t docx \
  --lua-filter=docx_export/refs.lua --citeproc --bibliography=bibliography.bib \
  --number-sections -o main_raw.docx
python3 docx_export/post.py main_raw.docx "$repo/main.docx"
echo "Wrote $repo/main.docx"
