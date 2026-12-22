import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import ai_models
import assistant_api
import pilot_mcp


class AssistantSettings(unittest.TestCase):
    def test_selection(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(ai_models,'FILE',Path(temp)/'assistant.json'):
            ai_models.save('openai','gpt-6.2-sol')
            ai_models.save('claude','claude-sonnet-4-6')
            self.assertEqual(ai_models.read(),dict(provider='claude',openai='gpt-6.2-sol',claude='claude-sonnet-4-6'))
            with self.assertRaises(ValueError):
                ai_models.save('openai','claude-sonnet-4-6')
            self.assertEqual(ai_models.read()['provider'],'claude')

    def test_model_request(self):
        with patch.object(assistant_api,'credential',return_value='sk-ant-test'),patch.object(assistant_api.urllib.request,'urlopen') as send:
            send.return_value.__enter__.return_value.read.return_value=b'{"content":[{"type":"text","text":"ok"}]}'
            assistant_api.chat(dict(provider='claude',model='claude-opus-4-6',messages=[dict(role='user',content='explain')],attachment='reference'))
            body=json.loads(send.call_args.args[0].data)
            self.assertEqual(body['model'],'claude-opus-4-6')
            self.assertIn('reference',body['messages'][0]['content'])
            self.assertNotIn('tools',body)

    def test_mcp_limits(self):
        with patch.object(pilot_mcp,'configured',return_value={'stata-local':{},'korea-stats':{}}),patch.object(pilot_mcp,'stata') as local,patch.object(pilot_mcp,'korea',return_value='{"success":true,"period":"2024년","answer":"ok"}') as remote:
            for tool,query in [('stata_run','auto'),('summarize','lifeexp\nclear')]:
                with self.assertRaises(ValueError):
                    pilot_mcp.lookup(dict(server='stata-local',tool=tool,query=query))
            local.assert_not_called()
            pilot_mcp.lookup(dict(server='korea-stats',tool='quick_stats',query='인구',year='2024',messages=['private'],key='private'))
            remote.assert_called_once_with('quick_stats',dict(query='인구',year=2024))

    def test_kosis_fallback(self):
        rows=dict(results=[dict(orgId='101',tableId='T1',tableName='고용률')])
        for response in [dict(success=False),dict(success=True,period='2025년',answer='잘못된 시점')]:
            with patch.object(pilot_mcp,'korea',side_effect=[json.dumps(response),json.dumps(rows)]) as remote:
                text=pilot_mcp.statistics('quick_stats','2024년 청년 고용률 알려줘',{})
                self.assertIn('T1',text)
                self.assertNotIn('잘못된 시점',text)
                self.assertEqual(remote.call_args_list[0].args[1],dict(query='청년 고용률',year=2024))
                self.assertEqual(remote.call_args_list[1].args[0],'search_statistics')

    def test_no_matches(self):
        with patch.object(pilot_mcp,'korea',return_value='{"results":[]}'):
            with self.assertRaisesRegex(ValueError,'일치하는 통계표'):
                pilot_mcp.statistics('search_statistics','없는 키워드',{})
