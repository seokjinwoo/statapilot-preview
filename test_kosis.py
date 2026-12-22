import unittest
from unittest.mock import patch
import json

import kosis_import as ki


class KosisTests(unittest.TestCase):
    def setUp(self):
        self.ids = dict(orgId='101',tableId='EX')
        self.meta = dict(periods={'Y':'연간'},dims=[dict(label='지역',options={'01':'서울'})],
                         items={'T1':'지표'})
        self.query = dict(freq='Y',start='2021',end='2023',item='T1',choices=['01'])
        self.row = dict(rawPeriod='2021',periodType='Y',rawValue='1,234.5',itemId='T1',
                        classificationCodes={'C1':'01'},raw=dict(TBL_ID='EX',C1='01',C1_OBJ_NM='지역'))

    def test_pages(self):
        data = [dict(success=True,data=[self.row],hasMore=True,nextCursor='opaque'),
                dict(success=True,data=[dict(self.row,rawPeriod='2022',rawValue='-')],hasMore=False)]
        with patch.object(ki.pilot_mcp,'korea',side_effect=list(map(json.dumps,data))) as call:
            title,rows=ki.observations(self.ids,self.meta,self.query)
            self.assertEqual(call.call_args.args[1]['cursor'],'opaque')
            self.assertEqual(rows[0]['value'],1234.5)
            self.assertEqual(rows[0]['code1'],'01')
            self.assertIsNone(rows[1]['value'])
            self.assertEqual(rows[1]['raw_value'],'-')

    def test_bounds(self):
        for overrides in [dict(rawPeriod='2024'),dict(itemId='T2'),dict(raw=dict(TBL_ID='EX',C1='02'))]:
            with patch.object(ki,'pages',return_value=[dict(data=[dict(self.row,**overrides)])]):
                with self.assertRaises(ValueError):
                    ki.observations(self.ids,self.meta,self.query)

    def test_preview_guard(self):
        imp=ki.Importer()
        imp.meta=self.meta
        imp.ids=self.ids
        imp.key='k'
        with patch.object(ki.pilot_mcp,'available',return_value=['korea-stats']),patch.object(ki,'pages',return_value=[dict(data=[self.row])]):
            preview=imp.handle(dict(self.query,op='kosis_preview',key='k'),2)
        with patch.object(ki,'new_frame',return_value='test') as frame:
            req=dict(op='kosis_import',token=preview['token'])
            with self.assertRaises(ValueError):imp.handle(req,3)
            with self.assertRaises(ValueError):imp.handle(dict(req,token='wrong'),2)
            frame.assert_not_called()
            self.assertEqual(imp.handle(req,2)['n'],1)
            with self.assertRaises(ValueError):imp.handle(req,2)
            frame.assert_called_once()

    def test_incomplete(self):
        result=json.dumps(dict(success=True,hasMore=False,traversalComplete=False,currentPageScope='complete_observed_response'))
        with patch.object(ki.pilot_mcp,'korea',return_value=result):
            with self.assertRaises(ValueError):list(ki.pages('get_statistics_data',{}))
            self.assertEqual(len(list(ki.pages('get_statistics_data',dict(recentCount=5)))),1)

    def test_region_second_dimension_preserves_zero(self):
        self.meta['dims']=[dict(label='성별',options={'1':'남자'}),
                           dict(label='행정구역별',options={'00':'전국'})]
        row=dict(self.row,raw=dict(TBL_ID='EX',C1='1',C2='00'))
        with patch.object(ki,'pages',return_value=[dict(data=[row])]):
            _,rows=ki.observations(self.ids,self.meta,dict(self.query,choices=['1','00']))
        self.assertEqual((rows[0]['region'],rows[0]['region_code']),('전국','00'))
        self.assertEqual(rows[0]['code2'],'00')

    def test_sido_excludes_nested_sejong_and_national(self):
        options={str(i):name for i,name in enumerate(ki.PROVINCES,22)}
        options.update({'00':'전국','29010':'세종시'})
        itm=[dict(OBJ_ID='A',OBJ_NM='시군구별',ITM_ID=k,ITM_NM=v) for k,v in options.items()]
        with patch.object(ki,'pages',side_effect=[[dict(rawData=itm)],[dict(rawData=[dict(PRD_SE='년')])]]):
            meta=ki.metadata(self.ids)
        codes=meta['dims'][0]['sido']
        self.assertEqual(len(codes),17)
        self.assertNotIn('29010',codes)
        self.assertNotIn('00',codes)
        data=[dict(self.row,raw=dict(TBL_ID='EX',C1=c)) for c in codes]
        query=dict(self.query,choices=['@sido'])
        with patch.object(ki,'pages',return_value=[dict(data=data)]) as pages:
            _,rows=ki.observations(self.ids,meta,query)
            self.assertEqual(pages.call_args.args[1]['objL1'],'+'.join(codes))
            self.assertEqual({r['region_id'] for r in rows},set(range(1,18)))
            meta['periods']['Y']='년 · 2000 ~ 2025'
            ki.observations(self.ids,meta,dict(query,start='',end=''))
            args=pages.call_args.args[1]
            self.assertEqual((args['startPeriod'],args['endPeriod']),('2021','2025'))
            self.assertNotIn('recentCount',args)
            data.pop()
            with self.assertRaises(ValueError):ki.observations(self.ids,meta,query)
            data.append(dict(self.row,raw=dict(TBL_ID='EX',C1='00')))
            with self.assertRaises(ValueError):ki.observations(self.ids,meta,query)

    def test_tfr_district_years(self):
        ids=dict(orgId='101',tableId=ki.TFR)
        options={'00':'전국','31':'경기도','11':'서울특별시','31050':'부천시','31051':'원미구','11020':'중구'}
        g=dict(label='시군구별',sido=['11','31'],options=options,parents={c:c[:2] for c in options if len(c)==5})
        g['districts']=ki.district_options(g)
        meta=dict(periods={'Y':'년 · 2000 ~ 2025'},dims=[g],items={'T1':'합계출산율'})
        def annual(tool,args):
            y=args['startPeriod']
            self.assertEqual(y,args['endPeriod'])
            return [dict(data=[dict(self.row,rawPeriod=y,raw=dict(TBL_ID=ki.TFR,C1=c))
                               for c in options if y=='2024' or c!='31051'])]
        with patch.object(ki,'pages',side_effect=annual):
            def fetch(mode):
                return ki.observations(ids,meta,dict(self.query,start='2023',end='2024',choices=[mode]))[1]
            self.assertEqual([r['sigungu'] for r in fetch('@basic31')],['부천시','부천시'])
            self.assertEqual([r['sigungu'] for r in fetch('@leaf31')],['부천시','부천시 원미구'])
            self.assertEqual([r['sigungu_code'] for r in fetch('@leaf')],['31050','11020','31051','11020'])
            with self.assertRaises(ValueError):fetch('@leaf99')

    def test_latest_and_sejong(self):
        from kosis_agent import resolve_latest
        periods={'Y':'년 · 2000 ~ 2025'}
        self.assertEqual(resolve_latest('2000년부터 최근까지',periods),'2000년부터 2025년까지')
        self.assertEqual(resolve_latest('2000년부터 2011년까지',periods),'2000년부터 2011년까지')
        options={str(i):name for i,name in enumerate(ki.PROVINCES,22)}
        meta=dict(periods=periods,dims=[dict(label='시도',options=options,sido=list(options))],items={'T1':'합계출산율'})
        def annual(tool,args):
            codes=args['objL1'].split('+')
            if args['startPeriod']<'2012':self.assertNotIn('29',codes)
            return [dict(data=[dict(self.row,rawPeriod=str(year),raw=dict(TBL_ID=ki.TFR,C1=c))
                    for year in range(int(args['startPeriod']),int(args['endPeriod'])+1) for c in codes])]
        with patch.object(ki,'pages',side_effect=annual):
            _,rows=ki.observations(dict(self.ids,tableId=ki.TFR),meta,dict(self.query,start='2000',end='2025',choices=['@sido']))
        self.assertEqual(len(rows),430)
        self.assertEqual(min(r['year'] for r in rows if r['region_code']=='29'),2012)
        self.assertEqual(len({(r['year'],r['region_id']) for r in rows}),430)

    def test_sido_graph(self):
        from guard import verified_command, TFR_GRAPH
        variables=[('year','double',''),('value','double',''),('region','str20','')]
        cmd=TFR_GRAPH+' xlabel( 2000 2005 2010 2015 2020 2025, labsize(small))'
        self.assertEqual(verified_command(cmd,variables),cmd)
        for unsafe in [cmd+' extra',cmd.replace('2000','year'),cmd.replace('value year','value other')]:
            with self.assertRaises(ValueError):verified_command(unsafe,variables)

    def test_rate_limit_resumes_cursor(self):
        success=dict(success=True,data=[],hasMore=False)
        first=dict(success=True,data=[],hasMore=True,nextCursor='second')
        with patch.object(ki,'_resume_at',0),patch.object(ki.time,'sleep') as wait,patch.object(ki.pilot_mcp,'korea',side_effect=list(map(json.dumps,[first,dict(success=False,errorCode='40'),success]))) as api:
            result=list(ki.pages('get_statistics_data',{}))
            self.assertEqual(len(result),2)
            self.assertEqual(api.call_args_list[1],api.call_args_list[2])
            self.assertEqual(api.call_args.args[1]['cursor'],'second')
            wait.assert_called_once()
