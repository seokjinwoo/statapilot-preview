"""Bounded, notebook-scoped macro validation for reviewed Stata notebook edits."""
import re
from graph_style import restyle
from guard import verified_command, is_graph

NAME=r'[a-zA-Z_][a-zA-Z_0-9]{0,30}'
REF=re.compile(r"`("+NAME+r")'|\$\{("+NAME+r")\}|\$("+NAME+r")(?!\w)")
CONTROL=re.compile(r'(?im)^\s*(?:local|global|foreach|forvalues)\b')
VALUES=re.compile(r'[A-Za-z0-9_ .,+()\-]*')
LOOP=re.compile(r'(foreach|forvalues)\s+('+NAME+r')\s*(.*?)\s*\{')
ASSIGN=re.compile(r'(local|global)\s+('+NAME+r')(?:\s+(.*))?')
LIMIT=150

def sequence(spec):
    m=re.fullmatch(r'(-?\d{1,9})\s*(/|\(\s*-?\d{1,9}\s*\))\s*(-?\d{1,9})',spec)
    if not m: raise ValueError('정수 범위 1/5 또는 1(2)9 형식을 사용하세요.')
    a,step,z=m.groups()
    step=1 if step=='/' else int(step[1:-1])
    if not step: raise ValueError('증가폭은 0이 될 수 없습니다.')
    rng=range(int(a),int(z)+(1 if step>0 else -1),step)
    if not 0<len(rng)<=LIMIT: raise ValueError('반복 횟수는 1~150회입니다.')
    return [str(i) for i in rng]

def parse(source):
    root=[]
    stack=[root]
    join=''
    for i,line in enumerate(source.splitlines(),1):
        text=line.strip()
        if not text or text.startswith(('*','//')):continue
        text=re.split(r'\s+//(?!/)',text,1)[0].strip()
        if text.endswith('///'):
            join+=text[:-3].strip()+' '
            continue
        text=join+text
        join=''
        if text=='}':
            if len(stack)==1: raise ValueError(f'{i}행: 여는 중괄호가 없습니다.')
            stack.pop()
            continue
        body=[] if LOOP.fullmatch(text) else None
        stack[-1].append((i,text,body))
        if body is not None:
            if len(stack)>6: raise ValueError('반복문 중첩은 6단계까지 지원합니다.')
            stack.append(body)
    if len(stack)!=1 or join: raise ValueError('닫는 중괄호 또는 /// 다음 줄이 필요합니다.')
    return root


def protected_global(name):
    return name.startswith(('_','S_')) or re.fullmatch('F[0-9]+',name) or name in ('PATH','HOME','STATATMP')

def checked_scope(scope):
    result={'local':{},'global':{}}
    for kind in result:
        for name,val in (scope or {}).get(kind,{}).items():
            if (not re.fullmatch(NAME,name) or not isinstance(val,str) or len(val)>500
                or not VALUES.fullmatch(val) or (kind=='global' and protected_global(name))):
                raise ValueError('이전 블록의 매크로 이름 또는 값이 올바르지 않습니다.')
            result[kind][name]=val
    return result

def compile_block(source,variables,scope=None,exports=None):

    if not isinstance(source,str) or len(source)>8000:raise ValueError('코드 한도는 8,000자입니다.')
    tree=parse(source)
    numeric={n for n,t,_ in variables if not t.startswith('str')}
    env=checked_scope(scope)
    local,glob=env['local'],env['global']
    declared={'local':{},'global':{}}
    if exports is not None:exports.update(declared)
    commands=[]
    cost=0
    def expand(s):
        def sub(m):
            key=next(x for x in m.groups() if x)
            table=local if m[1] else glob
            if key not in table: raise ValueError('앞선 매크로 정의 블록을 먼저 실행하세요: '+key)
            return table[key]
        if s.count('$')+s.count('`')>40: raise ValueError('한 줄의 매크로 참조가 너무 많습니다.')
        out=REF.sub(sub,s)
        if len(out)>1500 or any(x in out for x in ('`','$','\\',';','/*','*/','//')):
            raise ValueError('허용되지 않은 매크로 또는 구분자입니다.')
        return out
    def check_command(line):
        if re.fullmatch(r'(?:di|display)\s+(?:"[\w ,.():+%=/\-]{0,150}"|-?\d+(?:\.\d+)?)',line):return
        if is_graph(line):
            restyle(line,{},variables)
            return
        condition=re.search(r'\s+if\s+('+NAME+r')\s*(?:==|!=|<=|>=|<|>)\s*-?\d+(?:\.\d+)?(?=\s*(?:,|$))',line)
        if condition:
            if condition[1] not in numeric:raise ValueError('조건에 숫자 변수를 사용하세요.')
            line=line[:condition.start()]+line[condition.end():]
        verified_command(line.strip(),variables)
    def walk(nodes):
        nonlocal cost
        for i,text,body in nodes:
            cost+=1
            if cost>1000:raise ValueError('반복문 전체 처리 한도를 초과했습니다.')
            try:
                if body is not None:
                    kind,name,spec=LOOP.fullmatch(text).groups()
                    spec=expand(spec).strip()
                    if not body: raise ValueError('빈 반복문입니다.')
                    if kind=='forvalues':
                        if not spec.startswith('='):raise ValueError('forvalues에는 =이 필요합니다.')
                        values=sequence(spec[1:].strip())
                    else:
                        m=re.fullmatch(r'(in|of\s+(?:local|global|varlist|numlist))\s+(.+)',spec)
                        if not m:raise ValueError('foreach in 또는 foreach of 목록을 확인하세요.')
                        mode=m[1].split()[-1];raw=m[2].strip()
                        if mode in ('local','global'):
                            if raw not in env[mode]:raise ValueError('앞선 매크로 정의 블록을 먼저 실행하세요: '+raw)
                            raw=env[mode][raw]
                        values=sequence(raw) if mode=='numlist' and ('/' in raw or '(' in raw) else raw.split()
                        if not 0<len(values)<=LIMIT or not all(re.fullmatch(r'[A-Za-z0-9_.]+',v) for v in values):
                            raise ValueError('명시적인 변수명·숫자 목록이 필요합니다.')
                        if mode=='varlist' and not set(values)<=numeric:raise ValueError('현재 숫자 변수 이름을 사용하세요.')
                    for val in values:
                        local[name]=val
                        walk(body)
                    local.pop(name,None)
                    continue
                m=ASSIGN.fullmatch(text)
                if m:
                    scope,name,value=m.groups()
                    if scope=='global' and protected_global(name):
                        raise ValueError('예약된 전역 이름은 변경할 수 없습니다.')
                    value=expand(value or '').strip()
                    if value.startswith('='):
                        value=value[1:].strip()
                        if not re.fullmatch(r'-?\d{1,9}|"[^"]*"',value):raise ValueError('단순 정수 또는 문자열 대입만 가능합니다.')
                    if len(value)>=2 and value[0]==value[-1]=='"':value=value[1:-1]
                    if not VALUES.fullmatch(value) or len(value)>500:raise ValueError('매크로 값은 단순 이름·숫자·옵션 목록만 가능합니다.')
                    declared[scope][name]=value
                    (local if scope=='local' else glob)[name]=value
                    continue
                if not re.match(r'^[A-Za-z]+(?:\s|$)',text):raise ValueError('명령어 이름은 직접 입력하세요.')
                line=expand(text)
                check_command(line)
                commands.append(line)
                if len(commands)>LIMIT:raise ValueError('분석 명령이 150개를 초과했습니다.')
            except ValueError as error:
                if re.match(r'^\d+행:',str(error)):raise
                raise ValueError(f'{i}행: {error}') from None
    walk(tree)
    if not commands and not any(declared.values()):raise ValueError('분석할 명령이 없습니다.')
    if sum(map(is_graph,commands))>20:raise ValueError('그래프는 한 번에 20개까지 지원합니다.')
    return tree,commands,sorted(declared['global'])

def native_script(tree,marker,folder):
    # Use real Stata macro scope, capturing each iteration separately.
    counter='sp'+marker[:12]
    script=['local '+counter+' 0']
    def emit(nodes):
        for _,text,body in nodes:
            if body is not None:
                script.append(text)
                emit(body)
                script.append('}')
            elif ASSIGN.fullmatch(text):script.append(text)
            else:
                script.extend(['display "'+marker+'"',text])
                if is_graph(text):
                    script.extend(['local ++'+counter,'quietly graph export "'+folder+"/`"+counter+"'.png\", width(1400)"])
    emit(tree)
    return '\n'.join(script)
