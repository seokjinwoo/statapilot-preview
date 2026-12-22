"""Explicit, read-only lookups from two known Codex MCP configurations."""
import http.client
import json
import os
from pathlib import Path
import subprocess
import tomllib

HOST = 'korea-stats-mcp.vercel.app'
SAMPLES = ('auto', 'lifeexp', 'nlsw88', 'census')


def configured():
    try:
        servers = tomllib.loads((Path.home()/'.codex/config.toml').read_text(encoding='utf-8-sig'))['mcp_servers']
        found = {}
        kr = servers.get('korea-stats', {})
        if kr.get('enabled', True) and kr.get('url') == 'https://' + HOST + '/mcp':
            found['korea-stats'] = kr
        st = servers.get('stata-local', {})
        exe = Path(st.get('command', ''))
        if (st.get('enabled', True) and st.get('args') == ['-m', 'stata_mcp']
                and exe.is_absolute() and exe.name.lower() == 'python.exe' and exe.is_file()):
            found['stata-local'] = st
        return found
    except (KeyError, ValueError, OSError, AttributeError, TypeError):
        return {}


def available():
    return list(configured())


def korea(tool, args):
    headers = {'Accept':'application/json, text/event-stream', 'Content-Type':'application/json'}
    def rpc(method, params, number=None):
        body = dict(jsonrpc='2.0', method=method, params=params)
        if number is not None:
            body['id'] = number
        conn = http.client.HTTPSConnection(HOST, timeout=20)
        try:
            conn.request('POST', '/mcp', json.dumps(body), headers=headers)
            response = conn.getresponse()
            if response.status not in (200, 202):
                raise RuntimeError()
            if response.getheader('Mcp-Session-Id'):
                headers['Mcp-Session-Id'] = response.getheader('Mcp-Session-Id')
            if number is None:
                return
            data = json.loads(response.read(1000000))
            if data.get('id') != number:
                raise RuntimeError()
            return data['result']
        finally:
            conn.close()
    info = rpc('initialize', dict(protocolVersion='2025-06-18', capabilities={},
                clientInfo=dict(name='StataPilot', version='1')), 1)
    headers['MCP-Protocol-Version'] = info['protocolVersion']
    rpc('notifications/initialized', {})
    result = rpc('tools/call', dict(name=tool, arguments=args), 2)
    if result.get('isError'):
        raise RuntimeError()
    return '\n'.join(c['text'] for c in result['content'] if c['type']=='text')


def stata(cfg, sample):
    env = {k:v for k,v in cfg['env'].items() if k in
           ('STATA_HOME','STATA_EDITION','STATA_WORKDIR','STATA_TIMEOUT','PYTHONUTF8')}
    path = Path(env['STATA_HOME'])/'ado'/'base'/sample[0]/(sample+'.dta')
    if not path.is_absolute() or not path.is_file() or any(c in path.as_posix() for c in '"$`\r\n'):
        raise RuntimeError()
    code = 'use "'+path.as_posix()+'", clear\nsummarize'
    process = subprocess.run([cfg['command'],'-I','-B','-X','utf8',str(Path(__file__).with_name('mcp_worker.py'))],
        input=json.dumps(dict(env=env,code=code)).encode(), capture_output=True, check=True,
        env={k:v for k,v in os.environ.items() if k.upper() in
             ('SYSTEMROOT','WINDIR','TEMP','TMP','USERPROFILE','LOCALAPPDATA','APPDATA','PATH','COMSPEC','SYSTEMDRIVE')},
        timeout=55, creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    output = json.loads(process.stdout)['output']
    if '. summarize' not in output:raise RuntimeError()
    return '. summarize' + output.split('. summarize', 1)[1].split('end of do-file')[0]


def lookup(req, tables=None):
    server, tool = req['server'], req['tool']
    cfg = configured().get(server)
    if cfg is None:
        raise ValueError('Codex MCP 설정에서 서버를 확인하세요.')
    query = req['query'].strip()
    try:
        if server == 'stata-local' and tool == 'summarize' and query in SAMPLES:
            text = stata(cfg, query)
        elif server == 'korea-stats' and tool in ('quick_stats','search_statistics') and 0 < len(query) <= 80:
            text = statistics(tool,query,req,tables)
        else:
            raise ValueError('검색어는 1~80자로 입력하고 지원되는 도구를 선택하세요.')
        if not text.strip():raise RuntimeError()
        return (server+' · '+tool+' · '+query+'\n'+text)[:5950] + ('\n[일부 생략]' if len(text)>5900 else '')
    except json.JSONDecodeError:
        raise ValueError('통계 서버에서 읽을 수 없는 응답을 받았습니다. 다시 조회하세요.') from None
    except ValueError:
        raise
    except (TimeoutError, OSError):
        raise ValueError(server+' 연결에 실패했습니다. 네트워크를 확인하고 다시 시도하세요.') from None
    except Exception:
        raise ValueError(server+' 조회 실패. 검색 조건과 MCP 연결 상태를 확인하세요.') from None

def statistics(tool, query, req, tables=None):
    import re
    year = str(req.get('year') or '').strip()
    region = str(req.get('region') or '').strip()
    dates = re.findall(r'(?<!\d)((?:19|20)\d{2})(?:년|\b)',query)
    keyword = re.sub(r'(?i)^(?:KOSIS|코시스|국가통계포털)(?:에서|로|의)?\s*', '', query)
    keyword = re.sub(r'\s*(?:데이터|통계표|자료)?\s*(?:검색|조회|찾아|알려|보여)(?:해)?\s*(?:줘|주세요|주세요\.)?[?.! ]*$', '',keyword)
    keyword = re.sub(r'(?<!\d)(?:19|20)\d{2}년?\s*','',keyword).strip() or query
    if tool == 'quick_stats':
        if len(dates)>1:
            raise ValueError('수치 조회는 한 번에 한 연도만 지정하세요.')
        year = year or (dates[0] if dates else '')
        if year and not re.fullmatch(r'(19|20)\d{2}',year):
            raise ValueError('조회 연도는 네 자리로 입력하세요.')
        args = dict(query=keyword)
        if region:args['region']=region[:30]
        if year:args['year']=int(year)
        raw = korea(tool,args)
        data = json.loads(raw)
        if data.get('success') and (not year or str(data.get('period','')).startswith(year)):
            source=data.get('source') or {}
            if tables is not None and source.get('orgId') and source.get('tableId'):
                tables.append(source)
            return str(data.get('answer') or raw)+'\n통계표 ID · '+str(source.get('tableId',''))
        reason = ('요청 연도와 응답 시점이 다릅니다.' if data.get('success')
                  else '해당 조건의 수치를 확인하지 못했습니다.')
        heading = reason+' 관련 통계표만 표시합니다.\n'
    else:
        heading = ''
    result = json.loads(korea('search_statistics',dict(query=keyword,limit=10)))
    rows = result.get('results') or []
    if not rows:
        raise ValueError(heading+'일치하는 통계표가 없습니다. 핵심 단어로 다시 검색하세요.')
    if tables is not None:tables.extend(rows)
    lines = [heading+'KOSIS 통계표 검색 · '+keyword+' · '+str(len(rows))+'건 (수치 미조회)']
    for i,row in enumerate(rows,1):
        lines.append(f"{i}. {row['tableName']}\n{row.get('statisticsName','')} · {row.get('period') or '기간 미표시'}\n{row.get('orgName','')} · {row['orgId']} / {row['tableId']}")
    return '\n\n'.join(lines)
