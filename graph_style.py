"""Build graph options from constrained fields. Never execute the supplied source verbatim."""
import re
from guard import verified_command, is_graph

COLORS='blue red green orange navy maroon teal purple black white yellow pink brown cyan magenta gold lime olive forest_green emerald cranberry midblue eltblue lavender sand dkorange gs0 gs1 gs2 gs3 gs4 gs5 gs6 gs7 gs8 gs9 gs10 gs11 gs12 gs13 gs14 gs15 gs16'.split()
LABELS=('title','subtitle','xtitle','ytitle','note')
FIELDS=LABELS+('color','linecolor','background')
TEXT=re.compile(r'[\w .,:!?%+()&/–—·°℃₩=\-]{0,100}')
OPTIONS=re.compile(r'\b(title|subtitle|xtitle|ytitle|b1title|note)\("([^"]*)"\)|\b(graphregion|bar|box)\((?:1, )?color\((\w+)\)\)|\b(mcolor|lcolor|color)\((\w+)\)')

def restyle(source,changes,variables):
    if not isinstance(source,str) or len(source)>1500 or not isinstance(changes,dict) or set(changes)-set(FIELDS):
        raise ValueError('허용된 그래프 수정 형식이 아닙니다.')
    opts={}
    def take(m):
        name,text,outer,paint,inner,hue=m.groups()
        if name: opts['xtitle' if name=='b1title' else name]=text
        elif outer: opts['background' if outer=='graphregion' else 'color']=paint
        elif inner=='lcolor' and source.startswith('twoway (scatter'): opts['linecolor']=hue
        else: opts['color']=hue
        return ''
    stripped=re.sub(r',\s*\)',')',OPTIONS.sub(take,source)).rstrip(' ,')
    base=verified_command(stripped,variables)
    if not is_graph(base): raise ValueError('그래프 명령만 수정할 수 있습니다.')
    for key,value in changes.items():
        if value is None: continue
        if value=='': opts.pop(key,None)
        else: opts[key]=value
    for k,v in opts.items():
        if not isinstance(v,str) or (not TEXT.fullmatch(v) if k in LABELS else v not in COLORS):
            raise ValueError('허용된 색상이나 일반 텍스트 제목만 사용하세요.')
    additions=[]
    for k in LABELS:
        if k in opts:
            name='b1title' if k=='xtitle' and base.startswith('graph ') else k
            additions.append(f'{name}("{opts[k]}")')
    color=opts.get('color')
    line=opts.get('linecolor')
    if base.startswith('twoway (scatter'):
        if color: base=base.replace(') (',f', mcolor({color})) (',1)
        if line: base=base[:-1]+f', lcolor({line}))'
    else:
        if line and base.startswith(('line ','twoway line ','kdensity ')): color=line
        elif line: raise ValueError('회귀선이 없는 그래프입니다. 기본 색상을 사용하세요.')
        if color:
            if base.startswith('graph '):
                obj='box' if base.startswith('graph box') else 'bar'
                additions.append(f'{obj}(1, color({color}))')
            else:
                paint='mcolor' if 'scatter ' in base else 'color' if base.startswith('histogram ') else 'lcolor'
                additions.append(f'{paint}({color})')
    if 'background' in opts: additions.append('graphregion(color('+opts['background']+'))')
    if not additions: return base
    return base+(' ' if ',' in stripped else ', ')+' '.join(additions)
