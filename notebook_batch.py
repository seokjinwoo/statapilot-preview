"""Parse and validate all commands before an AI notebook revision runs."""
import re
from guard import is_graph,verified_command
from graph_style import restyle

def prepare(source,variables):
    if not isinstance(source,str) or len(source)>8000:
        raise ValueError('수정안은 최대 8,000자입니다.')
    commands=[]
    part=''
    for n,line in enumerate(source.splitlines(),1):
        text=line.strip()
        if not text or text.startswith(('*','//')): continue
        text=re.split(r'\s+//(?!/)',text,1)[0].strip()
        if text.endswith('///'):
            part+=text[:-3].strip()+' '
            continue
        text=(part+text).strip()
        part=''
        if not text: continue
        try:
            cmd=restyle(text,{},variables) if is_graph(text) else verified_command(text,variables)
        except ValueError as e:
            raise ValueError(f'{n}행: {e}') from None
        commands.append(cmd)
    if part: raise ValueError('마지막 줄의 /// 뒤에 이어지는 코드가 없습니다.')
    if not commands: raise ValueError('실행할 분석 명령이 없습니다.')
    return commands
