import unittest
import kosis_panel as kp


class PanelTests(unittest.TestCase):
    def setUp(self):
        self.spec=dict(start='2020',end='2022',regions=[],regionFE=False,yearFE=False,robust=True)
        self.series=[]
        for n in range(3):
            rows=[dict(region=r,period=str(y),item_id='T'+str(n),org_id='101',item='metric',frequency='Y',unit='%',
                table_id='DT'+str(n),value=(y-2019)**(n+1)+i) for i,r in enumerate(kp.PROVINCES[:3]) for y in range(2020,2023)]
            self.series.append((str(n),'title',rows))

    def test_order_and_missing(self):
        self.series[1][2].reverse()
        self.series[1][2].pop()
        self.series[2][2][2]['value']=None
        rows,report=kp.merge(self.series,self.spec)
        self.assertEqual(len(rows),9)
        self.assertIsNone(rows[0]['x1'])
        self.assertEqual(rows[1]['x1'],4)
        self.assertEqual(report['complete'],7)
        self.assertEqual(report['unmatched'],2)
        self.assertEqual(report['commands'][1],'regress y x1 x2, vce(robust)')

    def test_duplicate(self):
        self.series[0][2].append(self.series[0][2][0])
        with self.assertRaisesRegex(ValueError,'중복'):kp.merge(self.series,self.spec)

    def test_monthly(self):
        self.series[1][2][3]['frequency']='M'
        with self.assertRaisesRegex(ValueError,'연간'):kp.merge(self.series,self.spec)

    def test_effects(self):
        _,report=kp.merge(self.series,dict(self.spec,yearFE=True,regionFE=True))
        self.assertIn('i.region_id i.year',report['commands'][1])

    def test_regions(self):
        self.assertIsNone(kp.province('전국'))
        self.assertIsNone(kp.province('계'))
        self.assertEqual(kp.province('전라북도'),kp.province('전북특별자치도'))

    def test_user_roles(self):
        spec=kp.specification('서울과 부산의 고용률과 실업률을 병합, 실업률이 종속변수',dict(indicators=['실업률','고용률'],regions=['서울','부산']))
        self.assertEqual(spec['regions'],list(kp.PROVINCES[:2]))
        self.assertEqual(spec['words'][0],'실업률')

    def districts(self):
        self.spec.update(district='basic',regionFE=True,yearFE=True)
        for _,_,rows in self.series:
            for r in rows:
                code={'서울특별시':'11020','부산광역시':'21010','대구광역시':'22010'}[r['region']]
                r.update(sido=r['region'],sido_code=code[:2],region='중구',sigungu='중구',
                         sigungu_code=code,system='KOSIS')

    def test_district_merge_and_commands(self):
        from guard import verified_command
        self.districts()
        self.series[1][2].reverse()
        rows,report=kp.merge(self.series[:2],self.spec)
        self.assertEqual(len(rows),9)
        self.assertEqual(report['nregions'],3)
        self.assertEqual(rows[3]['region_id'],21010)
        self.assertEqual(rows[3]['sigungu_code'],'21010')
        self.assertEqual(rows[3]['x1'],2)
        self.assertEqual(report['commands'][1:],['xtset region_id year','xtreg y x1 i.year, fe vce(cluster region_id)'])
        variables=[(name,'double','') for name in ('region_id','year','y','x1')]
        for command in report['commands']:
            self.assertEqual(verified_command(command,variables),command)
        for command in ['xtset clear','xtset y x1','xtreg y x1, fe clear','xtreg y unknown, fe','xtreg y x1, fe vce(cluster missing)']:
            with self.assertRaises(ValueError):verified_command(command,variables)

    def test_district_mismatch(self):
        self.districts()
        row=self.series[1][2][0]
        row['system']='행정구역'
        with self.assertRaisesRegex(ValueError,'코드 체계'):kp.merge(self.series,self.spec)
        row.update(system='KOSIS',sigungu='종로구')
        with self.assertRaisesRegex(ValueError,'시군구명'):kp.merge(self.series,self.spec)

    def test_district_missing_and_re(self):
        self.districts()
        self.series[1][2].pop()
        rows,report=kp.merge(self.series[:2],dict(self.spec,regionFE=False,robust=False))
        self.assertEqual(report['complete'],8)
        self.assertIsNone(rows[-1]['x1'])
        self.assertEqual(report['commands'][-1],'xtreg y x1 i.year, re')

    def test_district_spec(self):
        spec=kp.specification('경기도 시·군·구 최하위 조혼인율과 조이혼율 패널 회귀 군집 표준오차',dict(indicators=['조혼인율','조이혼율']))
        self.assertEqual(spec['regions'],['경기도'])
        self.assertEqual(spec['district'],'leaf')
        self.assertTrue(spec['regionFE'] and spec['robust'])

    def test_municipal_codes_ending_in_five(self):
        g=dict(options={'11':'서울특별시','41':'경기도','11110':'종로구','11215':'광진구'},
               parents={'11110':'11','11215':'11'})
        system=kp.ki.district_system(g)
        self.assertEqual(system,'행정구역')
        data=[dict(sido_code='11',region_code='11215')]
        self.assertEqual(kp.ki.district_rows(data,'@basic',system),data)
        g['parents']['11215']='41'
        self.assertFalse(kp.ki.district_system(g))

    def test_download_without_regression(self):
        self.districts()
        for _,_,rows in self.series:
            rows[:]=[r for r in rows if r['period']=='2020']
            for row in rows:row['value']=0
        self.series[1][2].pop()
        data,report=kp.merge(self.series[:2],dict(self.spec,downloadOnly=True,end='2020'))
        self.assertEqual(len(data),3)
        self.assertEqual(report['commands'],[])
        self.assertEqual(report['unmatched'],1)
        self.assertIsNone(data[-1]['x1'])

    def test_latest_panel_uses_common_end(self):
        from unittest.mock import Mock,patch
        req=dict(prompt='2000년부터 최근까지 시군구별 합계출산율과 조혼인율을 다운로드해서 연도와 시군구 코드로 병합하고 패널 회귀분석까지 해줘')
        words=['합계출산율','조혼인율']
        job=kp.Panel(req,dict(indicators=words))
        self.assertTrue(job.spec['latest'])
        self.assertFalse(kp.specification('2000년 시군구별 합계출산율과 조혼인율',dict(indicators=words))['latest'])
        self.districts()
        for _,_,rows in self.series:
            for r in rows:r['period']=str(int(r['period'])-20)
        self.series[1][2][:]=[r for r in self.series[1][2] if r['period']!='2002']
        importer=Mock()
        with patch.object(kp,'fetch',side_effect=self.series[:2]):
            for _ in words:job.step(importer,1,None,lambda *args:[])
        report=importer.pending['panel']
        self.assertEqual(report['years'],[2000,2001])
        self.assertEqual(report['complete'],6)
        self.assertEqual(report['commands'][-1],'xtreg y x1, fe')

    def test_latest_panel_passes_bounds_to_query(self):
        from unittest.mock import patch
        spec=kp.specification('2000년부터 최근까지 전국 시군구별 합계출산율 조혼인율',dict(indicators=['합계출산율','조혼인율']))
        table=dict(tableId=kp.ki.TFR,orgId='101')
        g=dict(label='시군구별',options={'11':'서울특별시','21':'부산광역시'},districts={'@basic':'전국'},system='KOSIS')
        meta=dict(periods={'Y':'년 · 2000 ~ 2025'},dims=[g],items={'T1':'합계출산율'})
        with patch.object(kp.ki,'metadata',return_value=meta),patch.object(kp.ki,'observations',return_value=('test',[{}])) as obs:
            kp.fetch('합계출산율',[table],spec,{},None)
        self.assertEqual(obs.call_args.args[2]['start'],'2000')
        self.assertEqual(obs.call_args.args[2]['end'],'2025')
