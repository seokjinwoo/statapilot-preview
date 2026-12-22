import re

GRAPH_TYPES={'scatter','line','histogram','twoway','graph','kdensity'}
def is_graph(command):
    return command.split()[0] in GRAPH_TYPES

def graph_command(raw,numeric):
    code=' '.join(raw.split())
    v=r'([A-Za-z_][A-Za-z0-9_]*)'
    patterns=[
        rf'(?:scatter|line) {v} {v}(?:, ?(?:sort|by\({v}\)))?',
        rf'histogram {v}(?:, ?(?:normal|frequency|percent|discrete|discrete normal|bin\([1-9][0-9]?\)|by\({v}\)))?',
        rf'kdensity {v}(?:, ?normal)?',
        rf'graph box {v}(?:, ?over\({v}\))?',
        rf'graph (?:bar|hbar) (?:\((?:mean|sum|median|count)\) )?{v}, ?over\({v}\)',
        rf'twoway \(scatter {v} {v}\) \((?:lfit|qfit|lowess) {v} {v}\)',
        rf'twoway (?:scatter|line) {v} {v}(?:, ?sort)?'
    ]
    for pattern in patterns:
        m=re.fullmatch(pattern,code)
        if m and all(x in numeric and x not in ('if','in','_n','_N','_all') for x in m.groups() if x):
            return code
    raise ValueError('허용된 그래프 구문과 현재 숫자 변수명만 사용하세요.')


TFR_GRAPH=('line value year, sort by(region, cols(4) title("시도별 합계출산율 추세", size(medlarge)) '
           'note("출처: KOSIS 인구동향조사  |  세종은 2012년부터 수록", size(small)) graphregion(color(white))) '
           'ytitle("가임여성 1명당 출생아 수", size(small)) xtitle("연도", size(small)) lcolor(navy) lwidth(medthick) '
           'ylabel(, angle(horizontal)) xsize(12) ysize(10)')


def verified_command(raw, variables):
    if isinstance(raw,str) and (raw==TFR_GRAPH or (raw.startswith(TFR_GRAPH) and
            re.fullmatch(r' xlabel\((?: (?:19|20)[0-9]{2}){2,6}, labsize\(small\)\)',raw[len(TFR_GRAPH):]))):
        types={k:t for k,t,_ in variables}
        if types.get('region','').startswith('str') and all(k in types and not types[k].startswith('str') for k in ('year','value')):
            return raw
    if not isinstance(raw,str) or len(raw)>500 or not re.fullmatch(r'[A-Za-z0-9_ .,()]+',raw):
        raise ValueError('한 줄의 허용된 통계 명령만 실행할 수 있습니다.')
    lhs, sep, option = raw.strip().partition(',')
    words=lhs.split()
    if not words: raise ValueError('빈 명령입니다.')
    cmd={'reg':'regress','sum':'summarize','corr':'correlate'}.get(words[0],words[0])
    args=words[1:]
    numeric={name for name,typ,_ in variables if not typ.startswith('str')}
    if is_graph(raw): return graph_command(raw,numeric)
    if cmd=='count' and not args and not sep: return 'count'
    if cmd=='summarize' and not args and len(numeric)<=20 and not sep and numeric:
        return 'summarize'
    if cmd=='xtset' and args==['region_id','year'] and not sep and set(args)<=numeric:
        return 'xtset region_id year'
    if cmd=='xtreg' and (not sep or not {'region_id','year'}<=numeric):
        raise ValueError('패널 변수 또는 회귀 옵션을 확인하세요.')
    options={'xtreg':{'fe','re','fe vce(cluster region_id)','re vce(cluster region_id)'},'regress':{'robust','vce(robust)'},'summarize':{'detail'},'correlate':set(),'pwcorr':{'sig','obs','sig obs'},'logit':{'robust','vce(robust)'},'probit':{'robust','vce(robust)'}}
    option=option.strip()
    if cmd not in options or (sep and option not in options[cmd]):
        raise ValueError('자동 실행 범위 밖의 명령 또는 옵션입니다.')
    model=cmd in ('xtreg','regress','logit','probit')
    if not (1+int(model)<=len(args)<=20): raise ValueError('변수 개수를 확인하세요.')
    for i,name in enumerate(args):
        base=name[2:] if model and i and name.startswith(('i.','c.')) else name
        if base not in numeric or not re.fullmatch('[A-Za-z_][A-Za-z0-9_]*',base) or base in ('_all','_n','_N','if','in'):
            raise ValueError('현재 데이터의 숫자 변수 전체 이름만 사용할 수 있습니다.')
    return ' '.join([cmd]+args)+(', '+option if sep else '')

# Only the top-level analysis handler can load examples. Keep batch/macro validators read-only.
def example_name(command, prompt):
    if not isinstance(command,str) or len(command)>500:
        return None
    match=re.fullmatch(r' *sysuse +([a-z][a-z0-9_]{0,30})(?:\.dta)? *(?:, *clear *)?',command,re.I|re.ASCII)
    if not match:
        return None
    name=match[1].lower()
    if not isinstance(prompt,str) or not re.search(r'(?<![a-z0-9_])'+name+r'(?![a-z0-9_])',prompt,re.I|re.ASCII):
        raise ValueError('내장 예제 전환은 프롬프트에 데이터 이름을 직접 입력하세요. 예: lifeexp 불러오기')
    return name
