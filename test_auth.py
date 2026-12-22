"""Offline regression tests for authentication across tool configurations."""
import json
import unittest
from unittest.mock import patch, MagicMock
import assistant_api as api

class AuthTest(unittest.TestCase):
    def test_tool_options_never_override_credentials(self):
        for agent,graph,expected in [(False,None,0),(True,None,1),(True,'scatter price mpg',2)]:
            with self.subTest(agent=agent,graph=graph):
                result=MagicMock()
                result.__enter__.return_value.read.return_value=json.dumps({'output':[{'content':[{'type':'output_text','text':'ok'}]}]}).encode()
                with patch.object(api,'credential',return_value='sk-offline-sentinel'),patch.object(api.urllib.request,'urlopen',return_value=result) as send:
                    api.chat(dict(agent=agent,graph=graph,messages=[dict(role='user',content='test')]))
                    request=send.call_args.args[0]
                    self.assertEqual(request.get_header('Authorization'),'Bearer sk-offline-sentinel')
                    self.assertEqual(len(json.loads(request.data).get('tools',[])),expected)
    def test_invalidated_key(self):
        import io
        error = api.urllib.error.HTTPError('https://api.openai.com',401,'',{},
            io.BytesIO(b'{"error":{"code":"token_invalidated"}}'))
        with patch.object(api,'credential',return_value='sk-offline-sentinel'),patch.object(api.urllib.request,'urlopen',side_effect=error):
            with self.assertRaisesRegex(ValueError,'무효화.*401'):
                api.chat(dict(messages=[dict(role='user',content='count')]))
if __name__=='__main__': unittest.main()
