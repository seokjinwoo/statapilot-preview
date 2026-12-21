"""Stata installation selection. No credentials are stored in the preference file."""
import os, json
from pathlib import Path

PREFS=Path(__file__).resolve().with_name('.stata-local.json')
def read():
    try:
        v=json.loads(PREFS.read_text(encoding='utf8'))
        if isinstance(v,dict) and isinstance(v.get('folder'),str) and v.get('edition') in ('auto','mp','se','be'):
            return v
    except (ValueError,OSError): pass
    return dict(folder='',edition='auto')

def editions(folder):
    if not folder or str(folder).startswith(('\\\\','//')): return []
    path=Path(folder)
    if not path.is_absolute() or not (path/'utilities/pystata').is_dir():return []
    return [e for e in ('mp','se','be') if (path/(e+'-64.dll')).is_file()]

extra=set()
def folders():
    base=Path(os.environ.get('ProgramFiles','C:/Program Files'))
    paths=[os.getenv('STATA_HOME',''),*[str(base/('Stata'+s)) for s in ('Now19','19','18','17')],read()['folder'],*sorted(extra)]
    return {f:editions(f) for f in dict.fromkeys(paths) if editions(f)}

def choose():
    import tkinter as tk
    from tkinter import filedialog
    root=tk.Tk()
    root.withdraw()
    root.attributes('-topmost',True)
    try: path=filedialog.askdirectory(parent=root,title='신뢰하는 Stata 설치 폴더 선택')
    finally: root.destroy()
    if not path:return {}
    if not editions(path):raise ValueError('PyStata와 Stata DLL이 있는 로컬 설치 폴더를 선택하세요.')
    path=str(Path(path))
    extra.add(path)
    return dict(folder=path,editions=editions(path))

def save(folder,edition):
    options=folders()
    if folder and folder not in options:raise ValueError('설치 폴더를 다시 선택하세요.')
    if edition!='auto' and not any(edition in es for f,es in options.items() if not folder or f==folder):
        raise ValueError('선택한 Stata 에디션이 설치되어 있지 않습니다.')
    tmp=PREFS.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(folder=folder,edition=edition)),encoding='utf8')
    tmp.replace(PREFS)

def candidates():
    pref=read()
    for folder,available in folders().items():
        if pref['folder'] and folder!=pref['folder']:continue
        for e in available:
            if pref['edition'] in ('auto',e):yield Path(folder),e
