import unittest
from unittest.mock import Mock, patch
import kosis_agent as ka


class AutomatedSearch(unittest.TestCase):
    def setUp(self):
        self.job = ka.Workflow()
        self.job.key='j'
        self.job.revision=1
        self.job.tables=[dict(tableId='T',orgId='101')]
        self.job.req=dict(prompt='KOSIS 서울 실업률 2020~2024년 분석')
        self.importer=Mock()
        self.meta=dict(dims=[dict(label='시도',options={'11':'서울특별시','21':'부산광역시'})],
                       items={'T80':'실업률'},periods={'Y':'년'},key='meta')
        self.importer.handle.side_effect=[self.meta,dict(missing=0,token='ok')]
        self.importer.pending=dict(rows=[dict(period=str(y),item_id='T80',unit='%') for y in range(2020,2025)])
        self.choice=dict(choices=['11'],item='T80',freq='Y',start='2020',end='2024')

    def run_plan(self,selection):
        with patch.object(ka,'plan',side_effect=[dict(tables=['not_in_catalogue','T']),selection]):
            return self.job.preview(dict(job='j'),1,self.importer)

    def test_verified_catalogue(self):
        self.assertEqual(self.run_plan(self.choice)['token'],'ok')
        self.assertEqual(self.importer.handle.call_args_list[0].args[0]['tableId'],'T')
        with self.assertRaises(ValueError):self.run_plan(self.choice)

    def test_revision(self):
        with self.assertRaises(ValueError):self.job.preview(dict(job='j'),2,self.importer)
        self.importer.handle.assert_not_called()

    def test_wrong_region(self):
        self.job.region='서울'
        with self.assertRaises(ValueError):self.run_plan(dict(self.choice,choices=['21']))
        self.assertIsNone(self.importer.pending)

    def test_wrong_year(self):
        with self.assertRaises(ValueError):self.run_plan(dict(self.choice,end='2025'))
        self.assertIsNone(self.importer.pending)

    def test_no_data(self):
        self.importer.handle.side_effect=[self.meta,dict(missing=5)]
        with self.assertRaises(ValueError):self.run_plan(self.choice)
        self.assertIsNone(self.importer.pending)

    def test_keyword_restriction(self):
        with patch.object(ka.pilot_mcp,'available',return_value=['korea-stats']),patch.object(ka,'plan',return_value={'keyword':'unrelated'}),patch.object(ka.pilot_mcp,'korea') as remote:
            with self.assertRaises(ValueError):ka.discover(self.job.req)
            remote.assert_not_called()
