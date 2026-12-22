"""StataPilot. One local client, one serial PyStata session."""
import contextlib, io, json, os, secrets, sys, tempfile, webbrowser, base64
from pathlib import Path
from notebook_batch import prepare
from notebook_macros import checked_scope, REF, CONTROL, compile_block, native_script
from graph_style import restyle
from guard import TFR_GRAPH, verified_command, is_graph, example_name
from assistant_api import session_keys, saved_key, credential, chat, configure, validate_key, PROVIDERS
import stata_settings as settings
import paper_table
import ai_models, pilot_mcp, kosis_import, kosis_agent
kosis_job = kosis_agent.Workflow()
imports = kosis_import.Importer()
engine=None
active_folder=None
from http.server import HTTPServer, BaseHTTPRequestHandler

ROOT = Path(__file__).resolve().parent
TOKEN = secrets.token_hex(24)
history = []


def connect():
    global stata, Data, Macro, engine
    global active_folder
    for folder,edition in settings.candidates():
        sys.path[:0] = [str(folder/'utilities'),str(folder/'ado/base/py')]
        os.environ['PATH'] = sys.prefix+';'+str(folder)+';'+os.environ['PATH']
        from pystata import config
        config.init(edition, splash=False)
        from pystata import stata
        from sfi import Data, Macro

        engine = 'Stata '+Macro.getGlobal('c(stata_version)')+' '+edition.upper()
        active_folder=str(folder)
        return
    raise RuntimeError('Set STATA_HOME to the local Stata installation folder.')

def state():
    return dict(revision=len(history),engine=engine, file=Path(Macro.getGlobal('c(filename)')).name or (Macro.getGlobal('c(frame)') if Macro.getGlobal('c(frame)').startswith('kosis_') else ''),
                n=Data.getObsTotal(), cwd=Macro.getGlobal('c(pwd)'),
                variables=[[Data.getVarName(i),Data.getVarType(i),Data.getVarLabel(i)]
                           for i in range(Data.getVarCount())])

def run(code):
    out = io.StringIO()
    error = ''
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            stata.run(code,inline=False)
        except Exception as exc:
            error = str(exc).strip() or 'Stata 실행 오류'
    log = out.getvalue().strip()
    if error and error not in log:
        log += '\n'+error
    item = dict(code=code, text=log[:250000]+('\n… 출력 일부 생략' if len(log)>250000 else ''), failed=bool(error))
    history.append(item)
    return item


def run_scoped(script,source,scope,writes):
    # Locals belong to one do-file. Bind globals only for the duration of this run.
    prefix=''.join('local '+k+' "'+v+'"\n' for k,v in scope['local'].items())
    previous={k:Macro.getGlobal(k) for k in scope['global']}
    item=None
    try:
        for k,v in scope['global'].items(): Macro.setGlobal(k,v)
        item=run(prefix+script)
        item['code']=source
        if prefix:
            import re
            item['text']=re.sub(r'(?m)^\. local [A-Za-z_0-9]+ "[^"\n]*"\s*','',item['text'])
        return item
    finally:
        for k,v in previous.items():
            if not item or item['failed'] or k not in writes: Macro.setGlobal(k,v)

def macro_action(req):
    import re
    if req.get('revision')!=len(history):
        raise ValueError('Stata 세션이 변경됐습니다. 새로고침 후 다시 요청하세요.')
    source=req['code']
    scope=checked_scope(req.get('scope'))
    exports={}
    tree,commands,names=compile_block(source,state()['variables'],scope,exports)
    if req['op']=='review_block':
        return dict(commands=commands,macros=True,globals=names)
    marker=secrets.token_hex(12)
    with tempfile.TemporaryDirectory() as folder:
        script=native_script(tree,marker,Path(folder).as_posix())
        item=run_scoped(script,source,scope,names)
        item['text']=item['text'].replace(Path(folder).as_posix(),'[임시 폴더]')
        if item['failed']:
            item['text']=item['text'].replace(marker,'').strip()
            return dict(item=item,state=state())
        if not commands:
            item['text']='매크로 정의 완료 · '+', '.join(kind+' '+k for kind in exports for k in exports[kind])
            return dict(item=item,state=state(),exports=exports)
        segments=re.split(r'(?m)^'+marker+r'\s*$',item['text'])[1:]
        parts=[]
        if len(segments)!=len(commands):
            item.update(failed=True,text='반복 횟수가 미리보기와 일치하지 않아 문서 수정을 중단했습니다.')
            return dict(item=item,state=state())
        for line,chunk in zip(commands,segments):
            output=re.split(r'(?m)^\s*(?:\. |\d+\. )?(?:display "'+marker+r'"|local \+\+sp|quietly graph export)',chunk)[0]
            output=re.sub(r'(?m)^\s*\.\s+.*$','',output).strip()
            part=dict(line=line,text=output)
            parts.append(part)
        paths=sorted(Path(folder).glob('*.png'),key=lambda f:int(f.stem))
        graphs=[part for part in parts if is_graph(part['line'])]
        if len(graphs)!=len(paths):
            item.update(failed=True,text='그래프 개수가 실행 계획과 다릅니다.')
        else:
            for part,path in zip(graphs,paths): part['png']=base64.b64encode(path.read_bytes()).decode()
            item['text']='\n\n'.join('. '+p['line']+'\n'+p['text'] for p in parts)
        return dict(item=item,parts=parts,state=state(),exports=exports)

def load_example(name):
    # Resolve only files supplied with this Stata installation, never the working directory.
    base=(Path(active_folder)/'ado'/'base').resolve()
    path=(base/name[0]/(name+'.dta')).resolve()
    if not path.is_relative_to(base) or not path.is_file() or any(x in str(path) for x in ('$',chr(96),'"')):
        raise ValueError('설치된 Stata의 내장 예제 데이터만 불러올 수 있습니다.')
    if Macro.getGlobal('c(changed)')!='0':
        raise ValueError('현재 데이터에 저장하지 않은 변경이 있습니다. 작업을 저장한 뒤 다시 요청하세요.')
    # No clear: Stata also checks for unsaved changes. Record a portable command.
    item=run('use "'+path.as_posix()+'"')
    item['code']='sysuse '+name
    if item['failed']:
        item['text']='내장 예제 데이터를 불러오지 못했습니다.'
    current=state()
    return dict(item=item,state=current,loaded=not item['failed'])

def kosis_download(req):
    import re
    current=Macro.getGlobal('c(frame)')
    if (not re.fullmatch('kosis_[a-f0-9]{8}',current) or current!=req.get('frame')
            or len(history)!=req.get('revision') or not history
            or history[-1]['code']!='frame change '+current):
        raise ValueError('자료가 변경되었습니다. KOSIS에서 다시 불러와 주세요.')
    fmt=req.get('format')
    commands={'dta':'save "{path}"','csv':'export delimited using "{path}"',
              'xlsx':'export excel using "{path}", firstrow(variables)'}
    if fmt not in commands:raise ValueError('지원되지 않는 저장 형식입니다.')
    with tempfile.TemporaryDirectory() as tmp, contextlib.redirect_stdout(io.StringIO()):
        path=Path(tmp)/('KOSIS.'+fmt)
        if any(c in str(path) for c in ['$',chr(96),'"','\n','\r']):
            raise ValueError('임시 경로에 사용할 수 없는 문자가 있습니다.')
        # Saving a copy leaves the active frame's filename and modified flag intact.
        copy='sp_export_'+secrets.token_hex(6)
        stata.run('frame copy '+current+' '+copy,inline=False)
        try:
            stata.run('frame '+copy+': '+commands[fmt].format(path=path.as_posix()),inline=False)
            return dict(content=base64.b64encode(path.read_bytes()).decode('ascii'))
        finally:
            stata.run('frame drop '+copy,inline=False)


def action(req):
    op = req['op']
    if op in ('kosis_find','kosis_plan'):
        if not engine or req.get('revision')!=len(history):
            raise ValueError('Stata 연결 또는 세션이 바뀌었습니다. 다시 요청하세요.')
        try:
            if op=='kosis_find':return kosis_job.start(req,len(history))
            return kosis_job.preview(req,len(history),imports)
        except ValueError:raise
        except Exception:raise ValueError('KOSIS 자동 조회에 실패했습니다. 지표, 지역 및 기간을 확인하세요.') from None
    if op=='kosis_download':
        if not engine:raise ValueError('먼저 Stata를 연결하세요.')
        return kosis_download(req)
    if op=='mcp_lookup':
        tables=[]
        return dict(result=pilot_mcp.lookup(req,tables),tables=tables)
    if op in ('kosis_meta','kosis_preview','kosis_import'):
        if not engine:raise ValueError('먼저 Stata를 연결하세요.')
        previous=Macro.getGlobal('c(frame)')
        try:result=imports.handle(req,len(history))
        except ValueError:raise
        except Exception:raise ValueError('KOSIS 처리 실패. 통계표와 조회 범위를 확인하세요.') from None
        if op=='kosis_import':
            item=dict(code='frame change '+result['frame'],text='KOSIS · '+result['title']+' · '+str(result['n'])+'행',failed=False)
            history.append(item)
            result.update(item=item,state=state(),previous=previous)
            first=result.get('first',{})
            if (first.get('table_id') in (kosis_import.TFR,'DT_1B81A21') and first.get('item_id')=='T1'
                    and result['regionCount'] in (16,17) and len(result['periods'])>1
                    and result['selections'][0].find('전국 합계 제외')>=0):
                years=result['periods']
                marks=[years[round(i*(len(years)-1)/min(5,len(years)-1))] for i in range(min(6,len(years)))]
                result['trendGraph']=TFR_GRAPH+' xlabel( '+' '.join(marks)+', labsize(small))'
        return result
    if op=='stata_folder': return settings.choose()
    if op in ('settings','configure'):
        if op=='configure':
            provider=req['provider']
            key=req.get('key','').strip()
            validate_key(provider,key)
            if 'model' in req:ai_models.check(provider,req['model'])
            if req.get('stata')!=settings.read():settings.save(**req['stata'])
            configure(provider,key,req.get('storage','session'))
            if 'model' in req:ai_models.save(provider,req['model'])
        return dict(models=ai_models.MODELS,choices=ai_models.read(),temporary={p:p in session_keys for p in PROVIDERS},saved={p:bool(saved_key(p)) for p in PROVIDERS},ready={p:bool(credential(p)) for p in PROVIDERS},stata=settings.read(),folders=settings.folders(),engine=engine,active=active_folder)
    if not engine:raise ValueError('설정에서 Stata 설치 위치와 에디션을 선택하고 다시 시작하세요.')
    if op=='paper':
        if req.get('revision')!=len(history):raise ValueError('세션이 변경됐습니다. 다시 실행하세요.')
        try:
            paper=paper_table.execute(req['code'],state()['variables'],run)
            return dict(paper=paper, state=state(),item=dict(code=req['code'],text=paper['log'],failed=False))
        except Exception as e:
            return dict(state=state(),item=dict(code=req['code'],text=str(e)[:400],failed=True))
    if op in ('chat','agent_run') and req.get('agent'):
        if req.get('revision')!=len(history):
            raise ValueError('다른 명령이 실행되어 중단했습니다. 새로고침 후 다시 요청하세요.')
    needs_scope=op in ('review_block','block','agent_run') and (CONTROL.search(req['code']) or REF.search(req['code']))
    if op=='macro_run' or (op=='review_block' and needs_scope):return macro_action(req)
    if op=='agent_run' and needs_scope:
        if CONTROL.search(req['code']) or len(req['code'].splitlines())!=1:
            raise ValueError('자동 분석은 한 번에 한 명령만 허용합니다.')
        result=macro_action(req)
        if result.get('parts') and result['parts'][0].get('png'):
            result['png']=result['parts'][0]['png']
        return result
    if op=='review_block':
        if req.get('revision')!=len(history): raise ValueError('세션이 변경되었습니다. 새로고침 후 다시 요청하세요.')
        return dict(commands=prepare(req['code'],state()['variables']))
    if op=='agent_run':
        sample=example_name(req['code'],req.get('prompt')) if 'style' not in req else None
        if sample:
            if req.get('revision')!=len(history):
                raise ValueError('Stata 세션이 변경되었습니다. 다시 요청하세요.')
            return load_example(sample)
        variables=state()['variables']
        if 'style' in req:
            command=restyle(req['code'],req['style'],variables)
        else:
            command=verified_command(req['code'],variables)
        item=run(command)
        result=dict(item=item,state=state())
        if is_graph(command) and not item['failed']:
            try:
                result.update(action({'op':'graph'}))
            except Exception:
                result['graph_error']='그래프는 실행했지만 PNG 변환에 실패했습니다. 그래프 탭에서 다시 시도하세요.'
        return result
    if op=='chat': return chat(req)
    if op=='state':
        choices=ai_models.read()
        return dict(models=ai_models.MODELS,choices=choices,mcp=pilot_mcp.available(),configured=bool(credential(choices['provider'])),state=state(),history=history[-100:])
    if op=='block':
        import re
        scope=checked_scope(req.get('scope'))
        if needs_scope:
            try: compile_block(req['code'],state()['variables'],scope)
            except ValueError as err:
                if '정의 블록을 먼저' in str(err):raise
            else: return macro_action(dict(req,revision=len(history)))
        # Preserve simple declarations next to user-run commands such as sysuse.
        exports={}
        if needs_scope:
            declarations='\n'.join(line for line in req['code'].splitlines() if re.match(r'^\s*(local|global)\s+',line))
            if declarations and not re.search(r'(?m)^\s*(foreach|forvalues|if|while|program|macro|exit)\b',req['code']):
                try:compile_block(declarations,state()['variables'],scope,exports)
                except ValueError:exports={}
        item=run_scoped(req['code'],req['code'],scope,exports.get('global',{})) if needs_scope else run(req['code'])
        result=dict(item=item,state=state(),exports=exports if not item['failed'] else {})
        pattern=r'(?im)^\s*(?:(?:quietly|qui|noisily|noi)\s+)?(?:scatter|line|histogram|hist|twoway|kdensity|tsline|lowess|qnorm|rvfplot|marginsplot|coefplot|graph\s+(?:box|bar|hbar|pie|twoway|matrix|combine|use|display))\s*\b'
        if not item['failed'] and re.search(pattern,item['code']):
            try: result.update(action({'op':'graph'}))
            except Exception: result['graph_error']='현재 그래프를 PNG로 내보낼 수 없습니다.'
        return result
    if op=='run':
        return dict(item=run(req['code']),state=state())
    if op=='rows':
        start = max(0,int(req['start']))
        end = min(Data.getObsTotal(),start+50)
        width = min(80,Data.getVarCount())
        rows = Data.get(var=list(range(width)),obs=list(range(start,end)),missingval='.') if width and end>start else []
        return dict(rows=[[str(v)[:500] for v in row] for row in rows])
    if op=='graph':
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp)/'view.png'
            with contextlib.redirect_stdout(io.StringIO()):
                stata.run('graph export "'+path.as_posix()+'", width(1400)',inline=False)
            return dict(png=base64.b64encode(path.read_bytes()).decode())
    if op=='file':
        import tkinter as tk
        from tkinter import filedialog
        root=tk.Tk()
        root.withdraw()
        root.attributes('-topmost',True)
        try:
            path=filedialog.askopenfilename(parent=root,filetypes=[('Stata / CSV / Excel','*.dta *.csv *.xlsx *.xls')])
        finally:
            root.destroy()
        if not path: return dict(code='')
        if any(c in path for c in ['$',chr(96),'"','\n']): raise ValueError('경로에 Stata 매크로 문자가 있습니다.')
        suffix=Path(path).suffix.lower()
        return dict(code=('use "'+path+'", clear' if suffix=='.dta' else
            'import delimited "'+path+'", clear' if suffix=='.csv' else 'import excel "'+path+'", firstrow clear'))
    raise ValueError('Unknown operation')

class Handler(BaseHTTPRequestHandler):
    timeout = 2
    def reply(self,data,typ):
        self.send_response(200)
        self.send_header('Content-Type',typ+('; charset=utf-8' if typ.startswith('text/') or typ in ('application/javascript','application/json') else ''))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'")
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.headers.get('Host')!=host or self.path not in ('/','/style.css','/app.js','/markdown-it.js','/katex.min.js','/notebook.js'):
            return self.send_error(404)
        name,typ={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/app.js':('app.js','text/javascript'),'/katex.min.js':('katex.min.js','text/javascript'),'/markdown-it.js':('markdown-it.js','text/javascript'),'/notebook.js':('notebook.js','text/javascript')}[self.path]
        self.reply((ROOT/name).read_bytes().replace(b'__TOKEN__',TOKEN.encode()),typ)
    def do_POST(self):
        if (self.path not in ('/api','/export') or self.headers.get('Host')!=host or self.headers.get('Origin')!='http://'+host
            or self.headers.get('X-Session')!=TOKEN):
            return self.send_error(403)
        try:
            length=int(self.headers['Content-Length'])
            if self.path=='/export':
                from notebook_export import export
                if not 0<length<=40000000: raise ValueError('문서 크기 제한 40 MB')
                return self.reply(*export(json.loads(self.rfile.read(length))))
            if not 0<length<=4000000: raise ValueError('요청 크기 제한 4 MB')
            result=action(json.loads(self.rfile.read(length)))
        except Exception as exc:
            result=dict(error=str(exc) or type(exc).__name__)
        self.reply(json.dumps(result,ensure_ascii=False).encode('utf-8','replace'),'application/json')

if __name__=='__main__':
    try:connect()
    except Exception:
        engine=None
        print('Stata 연결 실패. 설정에서 설치 폴더와 에디션을 확인하세요.',flush=True)
    server=HTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(server.server_port)
    print('http://'+host,flush=True)
    print('Keep this window open. Ctrl+C to stop.',flush=True)
    if '--desktop' in sys.argv:
        # The desktop host owns the other end of the pipe. EOF also covers a crash.
        import threading
        def stop_with_window():
            try:
                if os.name=='nt':
                    # Avoid a blocking read on the desktop pipe during Stata image export.
                    import ctypes, msvcrt, time
                    from ctypes import wintypes
                    handle=msvcrt.get_osfhandle(sys.stdin.fileno())
                    peek=ctypes.WinDLL('kernel32',use_last_error=True).PeekNamedPipe
                    peek.argtypes=(wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD,
                                   ctypes.c_void_p,ctypes.POINTER(wintypes.DWORD),ctypes.c_void_p)
                    available=wintypes.DWORD()
                    while peek(handle,None,0,None,ctypes.byref(available),None) and not available.value:
                        time.sleep(0.3)
                else:
                    sys.stdin.buffer.read(1)
            finally:
                server.shutdown()
        threading.Thread(target=stop_with_window, daemon=True).start()
    elif '--no-browser' not in sys.argv:
        webbrowser.open('http://'+host)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()


