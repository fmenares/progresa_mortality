# Post-process the pandoc .docx: US Letter, 1" margins, fixed-width tables in
# 9 pt, and schema fixes for the equation markup pandoc writes.
import sys
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
src, dst = sys.argv[1], sys.argv[2]
IADB = len(sys.argv) > 3 and sys.argv[3] == 'iadb'
d = Document(src)
for s in d.sections:
    s.page_width, s.page_height = Inches(8.5), Inches(11)
    s.left_margin = s.right_margin = s.top_margin = s.bottom_margin = Inches(1)
    s.header_distance = s.footer_distance = Inches(0.5)
TOTAL = 6.5
for t in d.tables:
    ncol = len(t.columns)
    first = 2.3 if ncol > 2 else 3.0
    rest = (TOTAL - first) / max(ncol - 1, 1)
    widths = [first] + [rest] * (ncol - 1)
    t.autofit = False
    tblPr = t._tbl.tblPr
    lay = tblPr.find(qn('w:tblLayout'))
    if lay is None:
        lay = OxmlElement('w:tblLayout'); tblPr.append(lay)
    lay.set(qn('w:type'), 'fixed')
    tw = tblPr.find(qn('w:tblW'))
    if tw is None:
        tw = OxmlElement('w:tblW'); tblPr.append(tw)
    tw.set(qn('w:w'), str(int(TOTAL * 1440))); tw.set(qn('w:type'), 'dxa')
    grid = t._tbl.tblGrid
    for gc, w in zip(grid.findall(qn('w:gridCol')), widths):
        gc.set(qn('w:w'), str(int(w * 1440)))
    for row in t.rows:
        for i, cell in enumerate(row.cells):
            if i < len(widths):
                cell.width = Inches(widths[i])
            for p in cell.paragraphs:
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                for r in p.runs:
                    r.font.size = Pt(9)
if IADB:
    # IDB formatting instructions (Sept. 2026), including the Aptos font
    for st in d.styles:
        try:
            st.font.name = 'Aptos'
            rpr = st.element.get_or_add_rPr()
            rfonts = rpr.find(qn('w:rFonts'))
            for a in ('w:asciiTheme', 'w:hAnsiTheme', 'w:eastAsiaTheme', 'w:cstheme'):
                if rfonts is not None and rfonts.get(qn(a)) is not None:
                    del rfonts.attrib[qn(a)]
        except (AttributeError, ValueError):
            pass   # numbering and table styles have no font
    for st in d.styles:
        if st.style_id in ('Normal', 'BodyText', 'FirstParagraph', 'Compact'):
            st.font.size = Pt(11)
    by_id = {st.style_id: st for st in d.styles}
    for sid, size, color in (('Heading1', 20, '004E72'), ('Heading2', 16, '009ADE')):
        if sid in by_id:
            by_id[sid].font.size = Pt(size); by_id[sid].font.color.rgb = RGBColor.from_string(color)
    if 'FootnoteText' in by_id:
        by_id['FootnoteText'].font.size = Pt(9)
    for p in d.paragraphs:   # table titles: 11 pt, all caps, IDB medium blue
        if p.text.startswith('Table ') and p.runs and p.runs[0].bold:
            for r in p.runs:
                r.font.size = Pt(11); r.font.all_caps = True
                r.font.color.rgb = RGBColor.from_string('1591BC')
# pandoc writes <m:nor/> together with <m:sty>, which the schema forbids; keep the style
for rpr in d.element.body.iter(qn('m:rPr')):
    nor = rpr.find(qn('m:nor')); sty = rpr.find(qn('m:sty'))
    if nor is not None and sty is not None:
        rpr.remove(nor)
for part in [p for p in d.part.package.parts if p.partname.endswith('footnotes.xml')]:
    pass
d.save(dst)
print('tables:', len(d.tables))
# also fix math run properties in footnotes, and add the gutter attribute
import zipfile, shutil, os
tmp = dst + '.tmp'
with zipfile.ZipFile(dst) as zin, zipfile.ZipFile(tmp, 'w', zipfile.ZIP_DEFLATED) as zout:
    for item in zin.infolist():
        data = zin.read(item.filename)
        if item.filename in ('word/document.xml', 'word/footnotes.xml'):
            x = data.decode('utf-8').replace('<m:nor /><m:sty', '<m:sty').replace('<m:nor/><m:sty', '<m:sty')
            x = x.replace('w:footer="720"/>', 'w:footer="720" w:gutter="0"/>')
            data = x.encode('utf-8')
        if not item.filename.endswith('/'):
            zout.writestr(item, data)
shutil.move(tmp, dst)
