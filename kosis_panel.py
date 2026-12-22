"""Annual province and district panels. KOSIS data are values, never Stata source."""
import json
import re
import secrets
import kosis_import as ki
import pilot_mcp

from kosis_import import PROVINCES, province


OPEN_RANGE=re.compile(r'(?<!\d)((?:19|20)\d{2})\s*년?\s*(?:부터|[~～–-])\s*(?:최근|최신|현재|지금)(?:\s*(?:연도|년도|시점))?(?:까지)?')


def latest_year(start, periods):
    bounds=re.search(r'(\d{4})\s*~\s*(\d{4})$',periods.get('Y',''))
    if not bounds or not bounds[1]<=start<=bounds[2]:
        raise ValueError('시작 연도와 통계표의 연간 수록 기간을 확인하세요.')
    return bounds[2]


def resolve_latest(prompt, periods):
    match=OPEN_RANGE.search(prompt)
    if not match:return prompt
    end=latest_year(match[1],periods)
    return prompt[:match.start()]+match[1]+'년부터 '+end+'년까지'+prompt[match.end():]


def district_tables(keyword,tables):
    # These nationwide tables have separate items for similarly named rates/counts.
    word=keyword.replace(' ','')
    table=ki.TFR if word=='합계출산율' else None
    if word in ('출생건수','조출생률','사망건수','조사망률','자연증가건수','자연증가율','혼인건수','조혼인율','이혼건수','조이혼율'):
        table='DT_1B8000I'
    if word in ('순이동자수','순이동'):table='DT_1B26002'
    if not table:
        return sorted(tables,key=lambda t:'시군구' not in t['tableName'].replace('/',''))
    return [dict(orgId='101',tableId=table,tableName='시군구별 '+keyword)]+[t for t in tables if t['tableId']!=table]


def merge(series, spec):
    district=spec.get('district')
    geography={}
    systems=set()

    sources, indexed, keys = [], [], set()
    for i,(keyword,title,rows) in enumerate(series):
        column='y' if not i else 'x'+str(i)
        values={}
        first=rows[0]
        for r in rows:
            if r['frequency']!='Y' or not re.fullmatch(r'\d{4}',r['period']):
                raise ValueError('연간 자료만 병합할 수 있습니다.')
            if (r['item_id'],r['unit'])!=(first['item_id'],first['unit']):
                raise ValueError(keyword+'의 항목 또는 단위가 일정하지 않습니다.')
            area=r['region']
            if district:
                area=r['sigungu_code']
                if not re.fullmatch('[0-9]{5}',area) or area[:2]!=r['sido_code']:
                    raise ValueError('시군구 코드를 확인하세요.')
                systems.add(r['system'])
                if len(systems)>1:raise ValueError('시군구 코드 체계가 서로 달라 병합을 중단했습니다. 같은 코드 체계의 통계표를 선택하세요.')
                names=(province(r['sido']) or r['sido'],r['sigungu'].strip())
                if geography.setdefault(area,names)!=names:
                    raise ValueError(area+' 코드의 시도 또는 시군구명이 달라 병합을 중단했습니다.')
            key=(int(r['period']),area)
            if key in values:raise ValueError(keyword+'에 연도·지역 중복이 있어 중단했습니다.')
            values[key]=r['value']
        keys.update(values)
        indexed.append(values)
        unit=first['unit']
        if first['table_id']==ki.TFR and first['item_id']=='T1':
            title='시군구별 합계출산율'
            unit='가임여성 1명당 출생아 수'
        if not unit and first['item'].endswith(')'):unit=first['item'].split('(')[-1][:-1]
        sources.append(dict(column=column,name=keyword,title=title,table=first['table_id'],
                            org=first['org_id'],item=first['item'],itemId=first['item_id'],
                            unit=unit,rows=len(values),selection=first.get('selection',(keyword,))))
    if len({(x['org'],x['table'],x['itemId'],x['selection']) for x in sources})!=len(sources):
        raise ValueError('중복된 지표입니다.')
    if spec['start']:
        years=list(range(int(spec['start']),int(spec['end'])+1))
    else:
        years=sorted({y for y,_ in keys})
    regions=sorted(geography) if district else spec['regions'] or [a for a in PROVINCES if any(r==a for _,r in keys)]
    output=[]
    for region in regions:
        for year in years:
            key=(year,region)
            if key not in keys:continue
            if district:
                sido,local=geography[region]
                row=dict(year=year,region_id=int(region),region=sido+' '+local,sido=sido,
                         sido_code=region[:2],sigungu=local,sigungu_code=region)
            else:
                row=dict(year=year,region_id=PROVINCES.index(region)+1,region=region)
            for src,values in zip(sources,indexed):
                row[src['column']]=values.get(key)
            output.append(row)
    for src in sources:
        src['missing']=sum(r[src['column']] is None for r in output)
    cols=[s['column'] for s in sources]
    complete=[r for r in output if all(r[c] is not None for c in cols)]
    nregions=len({r['region_id'] for r in complete})
    nyears=len({r['year'] for r in complete})
    if spec.get('downloadOnly'):
        if not output:raise ValueError('다운로드할 관측치가 없습니다.')
        return output,dict(downloadOnly=True,district=district,system=next(iter(systems),''),
            sources=sources,commands=[],years=years,regions=regions,complete=len(complete),
            unmatched=len(output)-len(complete),n=len(output),recent=not spec['start'])
    terms=cols.copy()
    df=len(cols)
    if spec['regionFE']:
        terms.append('i.region_id')
        df+=nregions-1
    if spec['yearFE']:
        terms.append('i.year')
        df+=nyears-1
    if len(complete)<=df or not nregions or (spec['regionFE'] and nregions<2) or (spec['yearFE'] and nyears<2):
        raise ValueError('일치하는 관측치가 회귀모형에 부족합니다. 기간이나 지역 범위를 넓혀 주세요.')
    if any(len({r[c] for r in complete})<2 for c in cols):
        raise ValueError('회귀 표본에서 값이 변하지 않는 지표가 있습니다.')
    commands=['summarize '+' '.join(cols),'regress '+' '.join(terms)+(', vce(robust)' if spec['robust'] else '')]
    if district:
        if nyears<2 or nregions<2:
            raise ValueError('시군구 패널 회귀에는 여러 지역과 2개 이상의 연도가 필요합니다.')
        if spec['regionFE']:
            for col in cols:
                first={}
                if all(first.setdefault(r['region_id'],r[col])==r[col] for r in complete):
                    raise ValueError(col+'에 지역 내 시간 변화가 없어 고정효과를 추정할 수 없습니다.')
        model='fe' if spec['regionFE'] else 're'
        terms=cols+(['i.year'] if spec['yearFE'] else [])
        commands=[commands[0],'xtset region_id year','xtreg '+' '.join(terms)+', '+model+(' vce(cluster region_id)' if spec['robust'] else '')]
    report=dict(district=district,system=next(iter(systems),''),sources=sources,commands=commands,years=years,regions=regions,complete=len(complete),
                unmatched=len(output)-len(complete),absent=len(regions)*len(years)-len(output),
                n=len(output),nregions=nregions,nyears=nyears,recent=not spec['start'])
    return output,report


def specification(prompt,spec):
    words=spec['indicators']
    if not 2<=len(words)<=8 or len(set(words))!=len(words):
        raise ValueError('서로 다른 지표 2~8개를 지정하세요.')
    for word in words:
        if not re.fullmatch(r'[가-힣A-Za-z0-9%() ·-]{1,32}',word) or word.replace(' ','') not in prompt.replace(' ',''):
            raise ValueError('각 통계 지표의 이름을 정확히 지정하세요.')
    q=re.sub(r'[\s·ㆍ,/]','',prompt)
    district=('leaf' if re.search('최하위|일반구(?:까지|포함|별|단위)',q) else 'basic') if re.search('시군구|일반구|기초자치|최하위|sigungu',q) else ''
    if re.search('분기별|월별|읍면동별',q):
        raise ValueError('현재 다중 지표 회귀분석은 연간 시도와 시군구 단위를 지원합니다.')
    years=re.findall(r'(?<!\d)(?:19|20)\d{2}(?!\d)',prompt)
    if len(years)>2 or years and years[-1]<years[0]:
        raise ValueError('시작 연도와 종료 연도를 순서대로 지정하세요.')
    regions=[]
    for token in spec.get('regions',[]):
        name=province(token)
        if not name or token not in prompt:raise ValueError('지역 이름을 시도 단위로 지정하세요.')
        if name not in regions:regions.append(name)
    recent=re.search(r'최근\s*(\d+)\s*(?:개)?년',prompt)
    if district and not regions:
        regions=list(dict.fromkeys(v for k,v in ki.ALIASES.items() if k in prompt))
    return dict(latest=bool(len(years)==1 and OPEN_RANGE.search(prompt)),district=district,start=years[0] if years else '',end=years[-1] if years else '',
                recent=int(recent[1]) if recent else 5,regions=regions,words=words,
                yearFE=spec.get('yearFE') is True,regionFE=not bool(re.search('확률효과|임의효과|랜덤효과|randomeffects',prompt.replace(' ',''),re.I)) if district else spec.get('regionFE') is True,
                robust=spec.get('robust') is True or bool(re.search('군집|클러스터|cluster',prompt,re.I)))


def fetch(keyword, tables, spec, cache, choose):
    district=spec.get('district')
    failure='연간 시군구 코드와 상위 지역을 확인할 수 없습니다.' if district else '연간 시도 자료를 찾지 못했습니다.'
    for table in tables:
        ids={k:table[k] for k in ('tableId','orgId')}
        key=tuple(ids.values())
        try:
            if key not in cache:cache[key]=ki.metadata(ids)
            meta=cache[key]
            if 'Y' not in meta['periods']:continue
            regional=[]
            for i,g in enumerate(meta['dims']):
                if district and not g.get('districts'):continue
                codes=ki.sido_codes(g)
                if len(codes)>=2:regional.append((i,codes))
            if len(regional)!=1:continue
            pos,codes=regional[0]
            codes={k:v for k,v in codes.items() if not spec['regions'] or v in spec['regions']}
            if not codes or len(codes)!=len(set(codes.values())):continue
            if spec['regions'] and set(spec['regions'])!=set(codes.values()):continue
            items=meta['items']
            matches=[k for k,v in items.items() if re.sub(r'\s*\([^()]*\)$','',v).replace(' ','')==keyword.replace(' ','')]
            choices=[]
            for i,g in enumerate(meta['dims']):
                totals=[c for c,v in g['options'].items() if v.strip() in ('계','전체','총계','합계','전국','총수')]
                choices.append('ALL' if i==pos else (totals[0] if len(totals)==1 else ''))
            if district and ids['tableId']=='DT_1B26002' and keyword.replace(' ','')=='순이동자수' and items.get('T60')=='순이동':
                matches=['T60']
            if len(matches)==1 and '' not in choices:
                item=matches[0]
            else:
                selection=choose(keyword,table,meta,pos)
                item=selection.get('item','')
                choices=selection.get('choices',[])
                if len(choices)!=len(meta['dims']):continue
                choices[pos]='ALL'
            if any(v=='ALL' and i!=pos for i,v in enumerate(choices)):continue
            params=dict(choices=choices,item=item,freq='Y',start=spec['start'],end=spec['end'],recent=spec['recent'])
            if spec.get('latest'):
                params['end']=latest_year(spec['start'],meta['periods'])
            if district:
                g=meta['dims'][pos]
                choices[pos]='@'+district+(next(iter(codes)) if len(codes)==1 else '')
                title,rows=ki.observations(ids,meta,params)
                if spec['regions']:
                    rows=[r for r in rows if r['sido_code'] in codes]
                    if {r['sido_code'] for r in rows}!=set(codes):raise ValueError('요청한 시도 일부가 없습니다.')
                if not rows:raise ValueError('선택한 시도의 시군구 자료가 없습니다.')
                for r in rows:
                    r['system']=g['system']
                    r['selection']=tuple(choices)
                return keyword,title,rows
            title,rows=ki.observations(ids,meta,params,subsets={pos:list(codes)})
            for row in rows:
                code=row['code'+str(pos+1)]
                if code not in codes or province(row['class'+str(pos+1)])!=codes[code]:
                    raise ValueError('응답의 지역명과 분류 코드가 일치하지 않습니다.')
                row['region']=codes[code]
            return keyword,title,rows
        except ValueError as exc:
            failure=str(exc)
    raise ValueError(keyword+' · '+failure)


class Panel:
    def __init__(self,req,spec):
        self.spec=specification(req['prompt'],spec)
        self.spec['downloadOnly']=req.get('downloadOnly') is True
        self.req=req
        self.cache={}
        self.series=[]

    def step(self,importer,revision,plan,search):
        words=self.spec['words']
        keyword=words[len(self.series)]
        tables=search(keyword,'')
        district=self.spec.get('district')
        if district:tables=district_tables(keyword,tables)
        def choose(word,table,meta,pos):
            dims=[g if i!=pos else dict(label=g['label'],options={'ALL':'시군구별' if district else '시도별'}) for i,g in enumerate(meta['dims'])]
            return plan(self.req,'이번에는 '+word+' 하나만 지정합니다. 정확히 일치하는 항목 코드와 dims 순서별 선택 코드를 {"item":"코드","choices":["ALL","0"]}로 반환하세요. items가 없을 때만 item은 빈 문자열. 지역은 ALL, 요청하지 않은 다른 분류는 합계. 다른 지표로 대체하지 마세요.',dict(table=table,items=meta['items'],dims=dims))
        if not district and not tables[0].get('periodType'):
            rank=plan(self.req,'이번에 찾는 단일 지표는 '+keyword+'입니다. 연간 시도별 자료를 제공하는 표를 관련도 순서로 최대 3개 골라 {"tables":["통계표ID"]}로 응답하세요.',tables)
            byid={t['tableId']:t for t in tables}
            tables=[byid[t] for t in rank.get('tables',[]) if t in byid]
        self.series.append(fetch(keyword,tables[:3],self.spec,self.cache,choose))
        if len(self.series)<len(words):
            return dict(next=words[len(self.series)],count=len(self.series[-1][2]))
        if self.spec.get('latest'):
            # Use the last year reported by all selected indicators.
            self.spec['end']=min(max(r['period'] for r in rows) for _,_,rows in self.series)
            self.series=[(word,title,[r for r in rows if r['period']<=self.spec['end']])
                         for word,title,rows in self.series]
        rows,report=merge(self.series,self.spec)
        token=secrets.token_hex(12)
        importer.pending=dict(token=token,revision=revision,rows=rows,panel=report)
        return dict(title='연도·지역 병합',n=len(rows),token=token,missing=report['unmatched'])
