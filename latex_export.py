"""Offline XeLaTeX output. All notebook text, including code, is untrusted."""
import io
import re
import zipfile
from paper_table import NOTE

ESC = {'\\':r'\textbackslash{}','~':r'\textasciitilde{}','^':r'\textasciicircum{}',
       '²':r'\textsuperscript{2}','<':r'\textless{}','>':r'\textgreater{}'}
ESC.update({c:'\\'+c for c in '#$%&_{}'})
PREAMBLE = r"""% !TeX program = xelatex
% Editable source. For a local PDF without TeX, select PDF in StataPilot.
% Compile with XeLaTeX, fontspec, graphicx and a Korean font or kotex.
% If supplied in a ZIP, extract all files together before compiling.
\documentclass[11pt,a4paper]{article}
\usepackage{fontspec}
\usepackage{graphicx}
\IfFontExistsTF{Malgun Gothic}{\setmainfont{Malgun Gothic}}{\IfFontExistsTF{Noto Sans CJK KR}{\setmainfont{Noto Sans CJK KR}}{\usepackage{kotex}}}
\XeTeXlinebreaklocale "ko"
\setlength{\parindent}{0pt}
\setlength{\parskip}{6pt}
\setlength{\emergencystretch}{3em}
\begin{document}
"""


def escape(text):
    return ''.join(ESC.get(c,c) for c in text)


def prose(text):
    # Allow only mathematical identifiers, operators and a small command vocabulary.
    parts=re.split(r'(\$\$[^$]+\$\$|\$[^$\n]+\$)',text)
    for i,part in enumerate(parts):
        if i%2:
            tex=part.strip('$')
            residue=re.sub(r'\\(?:frac|sqrt|sum|prod|int|hat|bar|overline|tilde|log|exp|sin|cos|lim|infty|cdot|times|leq|geq|neq|approx|pm|left|right|alpha|beta|gamma|delta|epsilon|varepsilon|theta|lambda|mu|pi|rho|sigma|tau|phi|omega|Sigma|Delta|Omega)(?![a-zA-Z])','',tex)
            if (len(tex)<1000 and re.fullmatch(r'[a-zA-Z0-9 +*/=.,:;_(){}\[\]|<>!^\n-]+',residue)
                    and '^^' not in tex and tex.count('{')==tex.count('}')
                    and all(tex[:j].count('{')>=tex[:j].count('}') for j in range(len(tex)))):
                parts[i]=r'\['+tex+r'\]' if part.startswith('$$') else r'\('+tex+r'\)'
                continue
        parts[i]=escape(part)
    return ''.join(parts)


def table(rows):
    paper=rows[0][0].startswith('종속변수 · ')
    result=[r'\begin{table}[htbp]' if paper else r'\par\begingroup',r'\centering\small']
    if paper:result.append(r'\caption{회귀분석 결과}')
    result.extend([r'\renewcommand{\arraystretch}{1.12}',r'\setbox0=\hbox{%',
                   r'\begin{tabular}{@{}l'+'r'*(len(rows[0])-1)+r'@{}}\hline'])
    for i,row in enumerate(rows):
        if paper and row[0]=='표준오차':result.append(r'\hline')
        result.append(' & '.join(escape(cell) for cell in row)+r' \\')
        if i==0:result.append(r'\hline')
    result.extend([r'\hline\end{tabular}}',r'\ifdim\wd0>\linewidth\resizebox{\linewidth}{!}{\box0}\else\box0\fi\par'])
    if paper:
        result.extend([r'\footnotesize '+escape(NOTE),r'\end{table}'])
    else:result.append(r'\endgroup')
    return '\n'.join(result)


def export_tex(items,fragment=False):
    output=[]
    images={}
    for k,v in items:
        if k=='image':
            file='figure-'+str(len(images)+1)+'.png'
            images[file]=v[0]
            output.append(r'\begin{center}\includegraphics[width=.95\linewidth,height=.75\textheight,keepaspectratio]{'+file+r'}\end{center}')
        elif k=='table':
            for start in range(1,max(2,len(v)),32):
                output.append(table([v[0]]+v[start:start+32]))
        elif k in ('h1','h2','h3'):
            output.append('\\'+{'h1':'section','h2':'subsection','h3':'subsubsection'}[k]+'*{'+escape(v)+'}')
        elif k=='code':
            output.append(r'{\small\raggedright '+r'\par '.join(escape(line).replace(' ',r'\ ') for line in v.splitlines())+r'\par}')
        elif v!=NOTE:output.append(prose(v))
    body='\n\n'.join(output)
    text=('% XeLaTeX + graphicx\n'+body if fragment else PREAMBLE+body+'\n\\end{document}\n').encode('utf8')
    if not images:return text,'application/x-tex'
    stream=io.BytesIO()
    with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('notebook.tex',text)
        for file,data in images.items():archive.writestr(file,data)
    return stream.getvalue(),'application/zip'
