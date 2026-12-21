"""Per-user, local-machine Windows generic credentials for StataPilot."""
import ctypes as c
from ctypes import wintypes as w

class Entry(c.Structure):
    _fields_ = [('Flags', w.DWORD), ('Type', w.DWORD), ('TargetName', w.LPWSTR),
                ('Comment', w.LPWSTR), ('LastWritten', w.FILETIME),
                ('CredentialBlobSize', w.DWORD), ('CredentialBlob', c.c_void_p),
                ('Persist', w.DWORD), ('AttributeCount', w.DWORD),
                ('Attributes', c.c_void_p), ('TargetAlias', w.LPWSTR), ('UserName', w.LPWSTR)]

api=c.WinDLL('advapi32.dll',use_last_error=True)
ptr=c.POINTER(Entry)
api.CredReadW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD,c.POINTER(ptr)]
api.CredFree.argtypes=[c.c_void_p]
api.CredFree.restype=None
api.CredWriteW.argtypes=[ptr,w.DWORD]
api.CredDeleteW.argtypes=[w.LPCWSTR,w.DWORD,w.DWORD]

def target(provider):
    return 'StataPilot/API/'+provider

def read(provider):
    item=ptr()
    if not api.CredReadW(target(provider),1,0,c.byref(item)):
        if c.get_last_error()==1168:return ''
        raise ValueError('Windows 자격 증명을 읽을 수 없습니다.')
    try:
        e=item.contents
        return c.string_at(e.CredentialBlob,e.CredentialBlobSize).decode('utf-16-le')
    finally:
        api.CredFree(item)

def save(provider,key):
    raw=key.encode('utf-16-le')
    buf=c.create_string_buffer(raw)
    entry=Entry(Type=1,TargetName=target(provider),UserName=provider,Persist=2,
                CredentialBlobSize=len(raw),CredentialBlob=c.addressof(buf))
    try:
        if not api.CredWriteW(c.byref(entry),0):raise ValueError('Windows 자격 증명 저장 실패')
    finally:
        c.memset(buf,0,len(raw))

def forget(provider):
    if not api.CredDeleteW(target(provider),1,0) and c.get_last_error()!=1168:
        raise ValueError('Windows 자격 증명 삭제 실패')
