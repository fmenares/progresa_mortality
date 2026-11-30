# Flatten main.tex (or main_iadb.tex) into one LaTeX file that pandoc can turn into Word: resolves
# \input files, replaces \ref with the numbers in main.aux, converts PDF figures to
# PNG, numbers display equations, and lays out the exhibits after the references.
# Used by make_docx.sh; run from a built copy of the repository.
#   python3 flatten.py [main|iadb]
"""Flatten main.tex into a pandoc-friendly LaTeX file (run inside a built copy of the repo)."""
import re, os, subprocess, sys

MODE = sys.argv[1] if len(sys.argv) > 1 else 'main'
STEM = {'main': 'main', 'iadb': 'main_iadb'}[MODE]

def strip_comments(t):
    out=[]
    for line in t.split('\n'):
        if line.lstrip().startswith('%'): continue
        line=re.sub(r'(?<!\\)%.*$','',line)
        out.append(line)
    return '\n'.join(out)

def grab(t, i):
    """Return (content, end) of the brace group starting at t[i]=='{'."""
    assert t[i]=='{', t[i:i+30]
    d=0; j=i
    while True:
        c=t[j]
        if c=='\\': j+=2; continue
        if c=='{': d+=1
        elif c=='}':
            d-=1
            if d==0: return t[i+1:j], j+1
        j+=1

# labels from main.aux
labels={}
for m in re.finditer(r'\\newlabel\{([^}]*)\}\{\{([^}]*)\}', open(STEM + '.aux').read()):
    labels[m.group(1)]=m.group(2)

def fix_refs(t):
    t=re.sub(r'\\eqref\{([^}]*)\}', lambda m:'('+labels.get(m.group(1),'??')+')', t)
    t=re.sub(r'\\ref\{([^}]*)\}', lambda m:labels.get(m.group(1),'??'), t)
    return t

def macros():
    defs=''
    for f in ['tables/F2_pretrend_tests.tex','tables/AF10_pretrend_tests.tex']:
        if os.path.exists(f): defs+=open(f).read()+'\n'
    return defs

def clean_inline(t):
    t=re.sub(r'\$_\{([^}$]*)\}\$', r'\\textsubscript{\1}', t)   # bare math subscripts render as an empty box in Word
    t=t.replace('\\noindent','')
    t=re.sub(r'\\mathds\{1\}|\\mathbbm\{1\}',r'\\mathbf{1}',t)
    t=re.sub(r'(?<![a-z])\\cite\{',r'\\citet{',t)   # natbib author-year: \cite is textual
    t=t.replace('\\enspace',' ')
    return t

def png_for(path):
    if path.endswith('.png'): return path
    out=os.path.join('docx_img', os.path.basename(path)[:-4])
    os.makedirs('docx_img', exist_ok=True)
    if not os.path.exists(out+'.png'):
        subprocess.run(['pdftoppm','-png','-r','170','-singlefile',path,out],check=True)
    return out+'.png'

def table_tabular(path):
    t=strip_comments(open(path if path.endswith('.tex') else path+'.tex').read())
    t=re.sub(r'\$_\{([^}$]*)\}\$', r'\\textsubscript{\1}', t)   # bare math subscripts render as an empty box in Word
    t=t.replace('\\hline \\hline','\\toprule').replace('\\hline\\hline','\\toprule')
    t=re.sub(r'\\cmidrule\([^)]*\)\{[^}]*\}','',t)
    t=re.sub(r'\\cmidrule\{[^}]*\}','',t)
    t=re.sub(r'\\underline\{(.*?)\}\s*\\\\', lambda m: m.group(1)+r' \\', t)
    t=re.sub(r'\\textsuperscript\{([^}]*)\}',r'$^{\1}$',t)
    t=re.sub(r'\\multicolumn\{1\}\{c\}\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}',r'\1',t)
    return t

def parse_floats(path):
    """Yield dicts for each active figure/table environment in a file."""
    t=strip_comments(open(path).read())
    for m in re.finditer(r'\\begin\{(figure|table)\}(\[[^\]]*\])?(.*?)\\end\{\1\}', t, re.S):
        kind, body = m.group(1), m.group(3)
        cap=re.search(r'\\caption(\[[^\]]*\])?\{',body)
        caption,_=grab(body, cap.end()-1) if cap else ('',0)
        lab=re.search(r'\\label\{([^}]*)\}',body); label=lab.group(1) if lab else ''
        note=''
        fm=re.search(r'\\floatfoot\{',body)
        if fm: note,_=grab(body,fm.end()-1)
        panels=[]
        for sm in re.finditer(r'\\subfigure\[([^\]]*)\]\s*\{?\s*\\includegraphics(\[[^\]]*\])?\{([^}]*)\}',body):
            panels.append((sm.group(1),sm.group(3)))
        if not panels:
            for g in re.finditer(r'\\includegraphics(\[[^\]]*\])?\{([^}]*)\}',body):
                panels.append(('',g.group(2)))
        inputs=re.findall(r'\\input\{([^}]*)\}',body)
        if caption.startswith('#'): continue   # macro template, not a real float
        yield dict(kind=kind,caption=caption,label=label,note=note,panels=panels,inputs=inputs)

def render_float(f):
    num=labels.get(f['label'],'')
    name='Figure' if f['kind']=='figure' else 'Table'
    out=['\n\n\\textbf{%s %s: %s}\n\n' % (name, num, f['caption'])]
    if f['kind']=='figure':
        letters='abcdefghij'
        for k,(cap,img) in enumerate(f['panels']):
            out.append('\\includegraphics[width=6in]{%s}\n\n' % png_for(img))
            if cap or len(f['panels'])>1:
                out.append('\\emph{Panel %s: %s}\n\n' % (letters[k], cap))
    else:
        for inp in f['inputs']:
            out.append(table_tabular(inp)+'\n\n')
    if f['note']:
        out.append('{\\footnotesize %s}\n\n' % f['note'])
    return ''.join(out)

src=open(STEM + '.tex').read()
if MODE == 'main':
    body=src[src.index('%<*body>'):src.index('%</body>')]
else:  # main_iadb.tex: the body runs from the last %TC:endignore to the references
    i=src.index('\\pagenumbering{arabic}')
    body=src[src.index('%TC:endignore\n',i)+len('%TC:endignore\n'):src.index('%TC:ignore\n\n\\clearpage')]
body=strip_comments(body)
# pandoc drops equation numbers: write them into the display math
def number_eq(m):
    lab=re.search(r'\\label\{([^}]*)\}',m.group(1))
    num=labels.get(lab.group(1),'') if lab else ''
    inner=re.sub(r'\\label\{[^}]*\}','',m.group(1)).strip()
    return '\\[ '+inner+((r' \qquad ('+num+')') if num else '')+' \\]'
body=re.sub(r'\\begin\{equation\}(.*?)\\end\{equation\}', number_eq, body, flags=re.S)
def front_iadb():
    out=[]
    title=re.search(r'\\newcommand\{\\papertitle\}\{([^}]*)\}',src).group(1)
    date=re.search(r'\\newcommand\{\\paperdate\}\{([^}]*)\}',src).group(1)
    k=src.index('\\papertitle\\footnote{'); ack,_=grab(src,k+len('\\papertitle\\footnote'))
    ack=re.sub(r'\s+',' ',strip_comments(ack)).strip()
    notes=[]; names=[]
    ab=src.index('% Author note 1'); ae=src.index('% Author note 2')
    blk=src[ab:ae]
    for m in re.finditer(r'\\footnote\{',blk):
        txt,_=grab(blk,m.end()-1); notes.append(txt)
        names.append(txt.split(' (')[0])
    abst=src[src.index('\\section*{Abstract}')+len('\\section*{Abstract}'):src.index('\\noindent\\textbf{JEL codes:}')]
    abst=re.sub(r'\\vspace\{[^}]*\}','',strip_comments(abst)).strip()
    jel=re.search(r'\\textbf\{JEL codes:\}([^\n]*?)(\\\\)?\n',src).group(1).strip()
    kw=re.search(r'\\textbf\{Keywords:\}([^\n]*)\n',src).group(1).strip()
    out.append('\\section*{%s}\n\n' % title)
    out.append(', '.join(names[:-1])+', and '+names[-1]+'\\footnote{%s}\n\n' % ack)
    out.append('\\emph{Authors:} '+'; '.join(n.rstrip('.') for n in notes)+'.\n\n')
    out.append(date+'\n\n')
    out.append('\\section*{Abstract}\n\n'+abst+'\n\n')
    out.append('\\textbf{JEL codes:} '+jel+'\n\n')
    out.append('\\textbf{Keywords:} '+kw+'\n\n')
    return out

if MODE == 'main':
    abstract=src[src.index('\\begin{abstract}')+len('\\begin{abstract}'):src.index('\\end{abstract}')]
    abstract=strip_comments(abstract)
    abstract=re.sub(r'\\noindent\s*\\\\','',abstract)
    title=re.search(r'\\title\{\\Large\{([^}]*)\}',src).group(1)
    th=src.index('\\thanks{'); ack,_=grab(src, th+len('\\thanks'))
    authors=[]
    am=re.search(r'\\author\{(.*?)\}\n\n',src,re.S).group(1)
    for part in am.split('\\and'):
        name=re.sub(r'\\footnote(mark)?(\[[^\]]*\])?(\{.*\})?','',part.strip(),flags=re.S).strip()
        fn=re.search(r'\\footnote\{([^}]*)\}',part)
        authors.append((name, fn.group(1) if fn else None))
    aff={}
    last=None
    lines=[]
    for name,a in authors:
        if a: last=a
        lines.append('%s (%s)' % (name, (a or 'University of Southern California').rstrip('.')))

    doc=[r'\documentclass{article}', r'\usepackage{amsmath}', macros(), r'\begin{document}']
    doc.append('\\section*{%s}\n\n' % title)
    doc.append(', '.join(n for n,_ in authors)+'\\footnote{%s}\n\n' % ack)
    for n,a in authors:
        pass
    doc.append('\\emph{Affiliations:} '+'; '.join(lines)+'.\n\n')
    doc.append('\\textbf{Abstract.} '+abstract.strip()+'\n\n')
else:
    doc=[r'\documentclass{article}', r'\usepackage{amsmath}', macros(), r'\begin{document}']+front_iadb()
body_main=clean_inline(fix_refs(body))
doc.append(body_main)
doc.append('\n\nREFSPLACEHOLDER\n\n')
doc.append('\\section*{Figures}\n')
for f in parse_floats('figures.tex'): doc.append(clean_inline(fix_refs(render_float(f))))
doc.append('\\section*{Tables}\n')
for f in parse_floats('tables.tex'): doc.append(clean_inline(fix_refs(render_float(f))))
doc.append('\\section*{Appendix A: Additional Figures and Tables}\n')
for f in parse_floats('figures_app.tex'): doc.append(clean_inline(fix_refs(render_float(f))))
for f in parse_floats('tables_app.tex'): doc.append(clean_inline(fix_refs(render_float(f))))
doc.append(r'\end{document}')
open(STEM + '_flat.tex','w').write('\n'.join(doc))
print('labels',len(labels))
