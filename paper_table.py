"""Build side-by-side OLS tables directly from Stata's full-precision r(table)."""
import math
import re
from guard import verified_command

MARKER='* StataPilot regression table'
FACTORS={'region_id':'지역 고정효과','year':'연도 고정효과'}
NOTE='괄호 안은 표준오차입니다. * p<0.10, ** p<0.05, *** p<0.01'


def commands(code,variables):
    lines=[s.strip() for s in code.strip().splitlines() if s.strip()]
    if lines and lines[0]==MARKER:lines.pop(0)
    if not 1<=len(lines)<=8:raise ValueError('모형 1~8개를 한 줄에 하나씩 입력하세요.')
    result=[]
    for line in lines:
        cmd=verified_command(line,variables)
        if not cmd.startswith('regress '):raise ValueError('논문용 회귀표는 regress 명령만 지원합니다.')
        names=cmd.split(',')[0].split()[1:]
        if len(set(x.split('.')[-1] for x in names))!=len(names):
            raise ValueError('같은 모형 안에서 변수가 중복됐습니다.')
        if result and names[0]!=result[0].split()[1]:
            raise ValueError('같은 종속변수를 사용하는 모형끼리 비교하세요.')
        result.append(cmd)
    return result


def capture(cmd):
    from sfi import Matrix,Scalar,Macro,Missing
    def use(x):
        return None if Missing.isMissing(x) or not math.isfinite(x) else x
    names=Matrix.getColNames('r(table)')
    stats=dict(zip(Matrix.getRowNames('r(table)'),Matrix.get('r(table)')))
    terms={}
    factors=[x[2:] for x in cmd.split(',')[0].split() if x.startswith('i.')]
    for i,name in enumerate(names):
        if re.match(r'^\d+b[n]?\.',name):continue
        var=name.split('.')[-1]
        if var in factors and var in FACTORS:continue
        b,se,p=[use(stats[key][i]) for key in ('b','se','pvalue')]
        if name.startswith('o.'):name=var
        if name.startswith('c.'):name=var
        terms[name]=(b,se,p)
    return dict(terms=terms,factors=factors,n=int(Scalar.getValue('e(N)')),
                r2=use(Scalar.getValue('e(r2)')),adj=use(Scalar.getValue('e(r2_a)')),
                robust=Macro.getGlobal('e(vce)')=='robust')


def stars(p):
    if p is None:return ''
    return '***' if p<.01 else '**' if p<.05 else '*' if p<.1 else ''


def fmt(v):
    if v is None:return '—'
    if v and (abs(v)<.0005 or abs(v)>=1e7):return f'{v:.3e}'
    return f'{v:.3f}'


def compare(models,dep,variables):
    labels={v[0]:v[2].split(' (')[0] for v in variables if len(v)>2 and v[2] and re.fullmatch(r'y|x[1-7]',v[0])}
    def title(name):
        if name=='_cons':return '상수항'
        return labels[name]+' ('+name+')' if name in labels else name
    rows=[['종속변수 · '+title(dep)]+['('+str(i+1)+')' for i in range(len(models))]]
    keys=list(dict.fromkeys(k for m in models for k in m['terms'] if k!='_cons'))
    if any('_cons' in m['terms'] for m in models):keys.append('_cons')
    for k in keys:
        coef=[title(k)]
        se=['']
        for m in models:
            if k not in m['terms']:
                coef.append('');se.append('');continue
            b,s,p=m['terms'][k]
            coef.append('제외' if s is None and b==0 else fmt(b)+stars(p))
            se.append('' if s is None else '('+fmt(s)+')')
        rows.extend([coef,se])
    for var,label in FACTORS.items():
        if any(var in m['factors'] for m in models):
            rows.append([label]+['포함' if var in m['factors'] else '없음' for m in models])
    rows.extend([['표준오차']+['강건' if m['robust'] else '일반' for m in models],
                 ['관측치']+[str(m['n']) for m in models],
                 ['R²']+[fmt(m['r2']) for m in models],
                 ['조정 R²']+[fmt(m['adj']) for m in models]])
    return rows


def execute(code,variables,run):
    cmds=commands(code,variables)
    results=[]
    logs=[]
    for i,cmd in enumerate(cmds,1):
        item=run(cmd)
        logs.append('. '+cmd+'\n'+item['text'])
        if item['failed']:raise ValueError(f'모형 {i} 실행 실패 · '+item['text'][-240:])
        results.append(capture(cmd))
    return dict(rows=compare(results,cmds[0].split()[1],variables),note=NOTE,log='\n\n'.join(logs))
