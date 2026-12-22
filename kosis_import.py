"""Preview public KOSIS observations, then commit only the reviewed snapshot."""
import json
import math
import re
import secrets
import time
import http.client
import threading

import pilot_mcp

FREQ = {'년':'Y','연':'Y','분기':'Q','월':'M','반기':'S','일':'D','부정기':'IR','다년':'F'}
NUMBERS = {'year','value','period_num','region_id'}

# Compare full province names across KOSIS code systems. Do not merge lower levels.
PROVINCES = ('서울특별시','부산광역시','대구광역시','인천광역시','광주광역시','대전광역시',
             '울산광역시','세종특별자치시','경기도','강원특별자치도','충청북도','충청남도',
             '전북특별자치도','전라남도','경상북도','경상남도','제주특별자치도')
ALIASES = dict(zip(('서울','부산','대구','인천','광주','대전','울산','세종','경기','강원','충북',
                   '충남','전북','전남','경북','경남','제주'),PROVINCES))
ALIASES.update(dict(zip(PROVINCES,PROVINCES)))
ALIASES.update({'서울시':PROVINCES[0],'세종시':PROVINCES[7],'강원도':PROVINCES[9],
                '전라북도':PROVINCES[12],'제주도':PROVINCES[-1]})


def province(name):
    return ALIASES.get(name.strip())



def regional(g):
    return bool(re.search('지역|시도|시군구|읍면동|행정구역|소재지',re.sub(r'[\s·/ㆍ,()]','',g['label'])))


def sido_codes(g):
    codes={k:province(v) for k,v in g['options'].items() if province(v)}
    return {k:v for k,v in codes.items() if not any(other!=k and k.startswith(other) and codes[other]==v for other in codes)}



_pause_lock=threading.Lock()
_resume_at=0.0


def read_page(tool,args):
    # Concurrent year requests share the cooldown. Retry the very same cursor.
    global _resume_at
    for limit_attempt in range(3):
        delay=_resume_at-time.monotonic()
        if delay>0:time.sleep(delay)
        for attempt in range(3):
            try:
                page=json.loads(pilot_mcp.korea(tool,dict(args,pageSize=200)))
                break
            except (OSError,http.client.HTTPException,RuntimeError,json.JSONDecodeError):
                if attempt==2:raise
                time.sleep(2**attempt)
        if str(page.get('errorCode'))!='40':return page
        with _pause_lock:
            _resume_at=max(_resume_at,time.monotonic()+65)
    raise RuntimeError('KOSIS 호출 한도에 도달했습니다. 잠시 후 다시 시도하세요.')


def pages(tool, args):
    recent = 'recentCount' in args
    for _ in range(40):
        d=read_page(tool,args)
        if d.get('errorCode')=='response_incomplete':
            raise ValueError('일부 분류의 시작 또는 종료 시점에 자료가 없습니다. 기간을 줄이거나 개별 분류로 조회하세요.')
        if not d.get('success'):
            raise ValueError('KOSIS 조회 실패. 분류, 항목 및 수록 기간을 다시 확인하세요.')
        yield d
        if not d.get('hasMore'):
            if d.get('traversalComplete') is False and not (recent and d.get('currentPageScope')=='complete_observed_response'):
                raise ValueError('조회가 완료되지 않았습니다. 기간을 줄여 주세요.')
            return
        if not d.get('nextCursor'):
            raise ValueError('KOSIS에서 다음 페이지를 확인하지 못했습니다.')
        args = dict(args, cursor=d['nextCursor'])
    if tool=='get_table_info':
        raise ValueError('분류가 8천 개를 초과합니다. 더 작은 지역 단위의 통계표를 선택하세요.')
    raise ValueError('조회 범위가 큽니다. 기간 또는 분류를 좁혀 주세요.')


TFR='DT_1B81A17'


def district_system(g):
    # Identify a code family using both a district and its province hierarchy.
    options=g['options']
    children={c for c in options if len(c)>2}
    if not children or not all(re.fullmatch('[0-9]{5}',c) and
            g.get('parents',{}).get(c)==c[:2] and c[:2] in options for c in children):
        return ''
    if options.get('11010','').strip()=='종로구' and province(options.get('31',''))=='경기도':
        return 'KOSIS'
    if options.get('11110','').strip()=='종로구' and province(options.get('41',''))=='경기도':
        return '행정구역'
    return ''


def district_options(g):
    scopes={'':'전국',**{k:g['options'][k] for k in g.get('scopes',g['sido'])}}
    return {'@'+mode+code:name+' · '+scope
            for code,scope in scopes.items()
            for mode,name in [('basic','시군구별 (기초 단위)'),('leaf','시군구별 (최하위 단위)')]}


def district_rows(rows, choice, system='KOSIS'):
    # KOSIS statistical codes group even non-autonomous wards under the province.
    # The fifth digit distinguishes these wards from their city total.
    leaf=choice.startswith('@leaf')
    scope=choice[5:] if leaf else choice[6:]
    codes={r['region_code'] for r in rows if len(r['region_code'])==5 and r['sido_code']}
    wards={c for c in codes if system=='KOSIS' and c[-1]!='0'}
    parents={c[:4]+'0' for c in wards}
    if not leaf and not parents.issubset(codes):
        raise ValueError('일반구에 해당하는 시 합계를 확인할 수 없습니다.')
    result=[]
    for r in rows:
        code=r['region_code']
        if code not in codes or (scope and r['sido_code']!=scope):continue
        if (leaf and code in parents) or (not leaf and code in wards):continue
        result.append(r)
    if not result:
        raise ValueError(rows[0]['period']+'년에 해당 시군구 자료가 없습니다.')
    return result


def districts(ids, meta, req, pos):
    from concurrent.futures import ThreadPoolExecutor
    choice=req['choices'][pos]
    g=meta['dims'][pos]
    if choice not in g['districts'] or req['freq']!='Y':
        raise ValueError('시군구 조회 조건을 확인하세요.')
    bounds=re.search(r'(\d{4})\s*~\s*(\d{4})$',meta['periods']['Y'])
    if not bounds:raise ValueError('수록 연도를 확인할 수 없습니다.')
    lo,hi=req['start'].strip(),req['end'].strip()
    if not lo and not hi:
        count=req.get('recent',5)
        if type(count)!=int or not 1<=count<=100:raise ValueError('조회 기간을 확인하세요.')
        hi=bounds[2]
        lo=str(max(int(bounds[1]),int(hi)-count+1))
    if not (re.fullmatch('[0-9]{4}',lo) and re.fullmatch('[0-9]{4}',hi) and bounds[1]<=lo<=hi<=bounds[2]):
        raise ValueError('통계표 수록 기간 내의 시작·종료 연도를 지정하세요.')
    def annual(year):
        choices=list(req['choices'])
        choices[pos]='ALL'
        query=dict(req,choices=choices,start=str(year),end=str(year))
        title,rows=observations(ids,meta,query)
        return title,district_rows(rows,choice,g.get('system','KOSIS'))
    # Query one complete year at a time, since administrative boundaries change.
    with ThreadPoolExecutor(max_workers=2 if int(hi)-int(lo)>4 else 3) as pool:
        batches=list(pool.map(annual,range(int(lo),int(hi)+1)))
    return batches[0][0],[r for _,batch in batches for r in batch]


def metadata(ids):
    groups = {}
    for page in pages('get_table_info',dict(ids,infoType='ITM')):
        for v in page['rawData']:
            key = v['OBJ_ID']
            group = groups.setdefault(key,dict(key=key,label=v.get('OBJ_NM') or key,options={}))
            if v.get('UP_ITM_ID') and regional(group):
                group.setdefault('parents',{})[str(v['ITM_ID'])]=str(v['UP_ITM_ID'])
            group['options'][str(v['ITM_ID'])] = v['ITM_NM']
    periods = {}
    for page in pages('get_table_info',dict(ids,infoType='PRD')):
        for v in page['rawData']:
            label = v['PRD_SE']
            code = FREQ.get(label,label)
            if code in FREQ.values():
                periods[code] = f"{label} · {v.get('STRT_PRD_DE','')} ~ {v.get('END_PRD_DE','')}"
    dims = [g for k,g in groups.items() if k!='ITEM']
    for g in dims:
        if regional(g):
            codes=sido_codes(g)
            if len(codes)==17 and set(codes.values())==set(PROVINCES):
                g['sido']=list(codes)
            system=district_system(g)
            if system and 'Y' in periods and sum(regional(d) for d in dims)==1:
                g['scopes']=[c for c in g['options'] if len(c)==2 and c not in ('00','90','99')]
                g.setdefault('sido',[])
                g['system']=system
                g['districts']=district_options(g)
            else:
                g.pop('parents',None)
    if not periods or len(dims)>8:
        raise ValueError('이 통계표의 주기 또는 분류는 지원하지 않습니다.')
    return dict(dims=dims, items=groups.get('ITEM',{}).get('options',{}),periods=periods)


def number(v):
    s = str(v).strip()
    if re.fullmatch(r'[+-]?\d{1,3}(?:,\d{3})+(?:\.\d+)?',s):
        s = s.replace(',','')
    try:
        x = float(s)
        return x if math.isfinite(x) and abs(x)<8.99e307 else None
    except ValueError:
        return None


def observations(ids, meta, req, subsets=None):
    freq = req['freq']
    choices = req['choices']
    if freq not in meta['periods'] or len(choices)!=len(meta['dims']):
        raise ValueError('주기와 분류를 선택하세요.')
    for i,g in enumerate(meta['dims']):
        if choices[i] in g.get('districts',{}):
            return districts(ids,meta,req,i)
    subsets=dict(subsets or {})
    choices=list(choices)
    regions=[i for i,g in enumerate(meta['dims']) if regional(g)]
    pos=regions[0] if len(regions)==1 else None
    for i,g in enumerate(meta['dims']):
        if choices[i]=='@sido' and g.get('sido'):
            subsets[i]=g['sido']
            choices[i]='ALL'
    args = dict(ids,periodType=freq,objL1='ALL')
    for i,(choice,g) in enumerate(zip(choices,meta['dims']),1):
        if choice!='ALL' and choice not in g['options']:
            raise ValueError('분류 코드를 확인하세요.')
        if subsets and i-1 in subsets:
            codes=subsets[i-1]
            if not codes or any(c not in g['options'] or not re.fullmatch(r'[A-Za-z0-9_-]+',c) for c in codes):
                raise ValueError('지역 코드가 올바르지 않습니다.')
            choice='+'.join(codes)
        args['objL'+str(i)] = choice
    if meta['items']:
        if req.get('item') not in meta['items']:
            raise ValueError('통계 항목을 선택하세요.')
        args['itemId'] = req['item']
    lo,hi = req['start'].strip(),req['end'].strip()
    if lo or hi:
        if not (re.fullmatch(r'\d{4,8}',lo) and len(lo)==len(hi) and hi.isdigit() and lo<=hi):
            raise ValueError('시작과 종료 시점을 같은 자리수의 숫자로 입력하세요.')
        args.update(startPeriod=lo,endPeriod=hi)
    else:
        count=req.get('recent',5)
        if type(count)!=int or not 1<=count<=100:raise ValueError('유효하지 않은 조회 기간입니다.')
        # Recent-count responses may be truncated without a cursor. Explicit
        # annual bounds support pagination for province-level requests.
        bounds=re.search(r'(\d{4})\s*~\s*(\d{4})$',meta['periods'][freq])
        if freq=='Y' and '@sido' in req['choices'] and bounds:
            hi=bounds[2]
            lo=str(max(int(bounds[1]),int(hi)-count+1))
            args.update(startPeriod=lo,endPeriod=hi)
        else:
            args['recentCount']=count
    # KOSIS checks the first and last year for each requested province.
    # Sejong's series in this table starts in 2012. Never fill earlier years.
    if (ids['tableId']==TFR and freq=='Y' and pos is not None and req['choices'][pos]=='@sido'
            and lo and lo<'2012' and '29' in subsets[pos]
            and province(meta['dims'][pos]['options']['29'])==PROVINCES[7]):
        early=[c for c in subsets[pos] if c!='29']
        before=dict(req,choices=['ALL'],start=lo,end=min(hi,'2011'))
        title,old=observations(ids,meta,before,subsets={pos:early})
        if len(old)!=len(early)*(int(before['end'])-int(lo)+1):
            raise ValueError('세종시 출범 전 시도별 자료가 불완전합니다.')
        if hi<'2012':return title,old
        _,new=observations(ids,meta,dict(req,start='2012',end=hi))
        return title,old+new
    rows = []
    seen = set()
    title = ''
    for page in pages('get_statistics_data',args):
        title = page.get('tableName') or ids['tableId']
        for v in page['data']:
            raw = v['raw']
            period = str(v['rawPeriod'])
            if not re.fullmatch(r'[0-9]{4,8}',period):
                raise ValueError('숫자로 표시되지 않는 시점은 지원하지 않습니다.')
            if (raw.get('TBL_ID')!=ids['tableId'] or v['periodType']!=freq
                    or (lo and not lo<=period<=hi)
                    or ('itemId' in args and v.get('itemId')!=args['itemId'])):
                raise ValueError('요청 조건과 반환된 통계표, 항목 또는 시점이 다릅니다.')
            text = str(v.get('rawValue') if v.get('rawValue') is not None else '')
            row = dict(value=number(text),year=number(period[:4]),period=period,
                       period_num=number(period),frequency=freq,item=str(v.get('item') or ''),
                       item_id=str(v.get('itemId') or ''),unit=str(v.get('unit') or ''),
                       raw_value=text,table_id=ids['tableId'],org_id=ids['orgId'])
            for i,(choice,g) in enumerate(zip(choices,meta['dims']),1):
                k = 'C'+str(i)
                code = str(raw.get(k,(v.get('classificationCodes') or {}).get(k,'')))
                if ((i-1 in subsets and code not in subsets[i-1]) or (choice!='ALL' and choice!=code) or code not in g['options']
                        or (raw.get(k+'_OBJ_NM') and raw[k+'_OBJ_NM'].strip()!=g['label'].strip())):
                    raise ValueError('통계표의 분류 순서 또는 코드가 조회 조건과 다릅니다. 다른 통계표를 선택하세요.')
                row['class'+str(i)] = str(raw.get(k+'_NM') or g['options'][code])
                row['code'+str(i)] = code
            if pos is not None:
                code=row['code'+str(pos+1)]
                name=row['class'+str(pos+1)]
                row=dict(region=name,region_code=code,**row)
            key = (period,row['item_id'],tuple(row['code'+str(i+1)] for i in range(len(choices))))
            if key in seen:
                raise ValueError('중복된 관측치가 있어 가져오기를 중단했습니다.')
            seen.add(key)
            rows.append(row)
    if not rows:
        raise ValueError('해당 조건에 관측치가 없습니다. 기간이나 분류를 변경하세요.')
    if pos is not None:
        found={r['region_code'] for r in rows}
        if req['choices'][pos]=='@sido' and found!=set(subsets[pos]):
            raise ValueError('17개 시도가 모두 조회되지 않았습니다. 기간을 확인하세요.')
        g=meta['dims'][pos]
        sido=g.get('sido',[])
        ordered=sorted(sido,key=lambda c:PROVINCES.index(province(g['options'][c])) if province(g['options'][c]) else 99)
        ordered.extend(sorted(set(g['options'])-set(sido)))
        ids_by_code={c:i for i,c in enumerate(ordered,1)}
        for r in rows:
            code=r['region_code']
            r['region_id']=ids_by_code[code]
            if 'districts' in g:
                district=len(code)==5
                parent=g['parents'].get(code) if district else code
                scopes=g.get('scopes',sido)
                if district and parent not in scopes:
                    raise ValueError('시도와 시군구의 연결을 확인할 수 없습니다.')
                r.update(sido=g['options'][parent] if parent in scopes else '',sido_code=parent if parent in scopes else '',
                         sigungu=r['region'] if district else '',sigungu_code=code if district else '')
                if district and g.get('system','KOSIS')=='KOSIS' and code[-1]!='0':
                    city=g['options'].get(code[:4]+'0')
                    if not city:raise ValueError('일반구의 상위 시를 확인할 수 없습니다.')
                    r['sigungu']=city+' '+r['region']
    return title,rows


def new_frame(rows, dims, panel=None):
    from sfi import Frame, Missing
    name = 'kosis_'+secrets.token_hex(4)
    frame = Frame.create(name)
    try:
        labels = dict(region='지역명',region_code='KOSIS 지역 코드',region_id='지역 식별자',value='KOSIS 통계값',year='연도',period='시점',period_num='시점 코드',
                      raw_value='원자료 표기',unit='단위',item='항목',item_id='항목 코드',
                      frequency='주기',table_id='통계표 ID',org_id='기관 ID')
        labels.update(sido='시도',sido_code='시도 코드',sigungu='시군구',sigungu_code='시군구 코드')
        for i,g in enumerate(dims,1):
            labels['class'+str(i)] = g['label']
            labels['code'+str(i)] = g['label']+' 코드'
        numeric=NUMBERS.copy()
        if panel:
            if not panel.get('district'):labels.update(region='시도',region_id='시도 식별자')
            numeric.add('region_id')
            for s in panel['sources']:
                labels[s['column']]=s['name']+' ('+s['unit']+')'
                numeric.add(s['column'])
        for key in rows[0]:
            if key in numeric:
                frame.addVarDouble(key)
            else:
                width = max(1,max(len(r[key].encode('utf8')) for r in rows))
                if width>2045 or any('\x00' in r[key] for r in rows):
                    raise ValueError('Stata 문자열 길이 또는 형식 제한을 초과했습니다.')
                frame.addVarStr(key,width)
            frame.setVarLabel(key,labels[key][:70])
        frame.addObs(len(rows))
        missing = Missing.getValue()
        frame.store(None,None,[[missing if v is None else v for v in r.values()] for r in rows])
        frame.changeToCWF()
    except Exception:
        frame.drop()
        raise
    return name


class Importer:
    pending = None
    meta = None

    def handle(self, req, revision):
        op = req['op']
        if op=='kosis_import':
            if not self.pending or req.get('token')!=self.pending['token'] or self.pending['revision']!=revision:
                raise ValueError('미리보기 이후 세션이 변경되었습니다. 다시 조회하세요.')
            snapshot = self.pending
            rows = snapshot['rows']
            if 'panel' in snapshot:
                name=new_frame(rows,[],snapshot['panel'])
                self.pending=None
                return dict(frame=name,title='KOSIS 연도·지역 병합',n=len(rows),panel=snapshot['panel'])
            name = new_frame(rows,self.meta['dims'])
            self.pending = None
            return dict(regionCount=len({r['region_code'] for r in rows if 'region_code' in r}),selections=snapshot['selections'],recent=snapshot['recent'],frame=name,title=snapshot['title'],first=rows[0],n=len(rows),
                        periods=sorted({r['period'] for r in rows}),classes=[g['label'] for g in self.meta['dims']])
        self.pending = None
        if 'korea-stats' not in pilot_mcp.available():
            raise ValueError('KOSIS MCP 설정을 확인하세요.')
        if op=='kosis_meta':
            self.meta = None
            ids = {k:req[k] for k in ('orgId','tableId')}
            if not all(re.fullmatch(r'[\w.-]{1,80}',v) for v in ids.values()):
                raise ValueError('잘못된 통계표 ID입니다.')
            self.meta = metadata(ids)
            self.ids = ids
            self.key = secrets.token_hex(12)
            return dict(self.meta,key=self.key)
        if not self.meta or req.get('key')!=self.key:
            raise ValueError('통계표를 다시 선택하세요.')
        title,rows = observations(self.ids,self.meta,req)
        token = secrets.token_hex(12)
        selections=['17개 시도 (전국 합계 제외)' if c=='@sido' else g.get('districts',{}).get(c,g['options'].get(c,'전체')) for g,c in zip(self.meta['dims'],req['choices'])]
        if self.ids['tableId']==TFR and '@sido' in req['choices'] and min(r['period'] for r in rows)<'2012':
            selections=['전국 합계 제외 · 2011년까지 16개 시도, 2012년부터 세종시 포함 17개 시도']
        self.pending = dict(token=token,revision=revision,rows=rows,title=title,
                            selections=selections,recent=not req['start'].strip())
        return dict(title=title,token=token,n=len(rows),preview=rows[:10],
                    missing=sum(r['value'] is None for r in rows))
