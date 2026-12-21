import json, unittest, threading, http.client, tempfile
from pathlib import Path
from unittest.mock import patch,MagicMock
import assistant_api as api
import server
import stata_settings

class Preview(unittest.TestCase):
    def test_claude(self):
        with patch.object(api,'credential',return_value='sk-ant-offline'),patch.object(api.urllib.request,'urlopen') as send:
            req=dict(provider='claude',messages=[dict(role='user',content='count')],agent=True)
            send.return_value.__enter__.return_value.read.return_value=json.dumps(dict(content=[dict(type='tool_use',name='run_stata',input=dict(command='count'))])).encode()
            self.assertEqual(api.chat(req),dict(command='count'))
            r=send.call_args.args[0]
            self.assertEqual(r.full_url,'https://api.anthropic.com/v1/messages')
            self.assertEqual(r.get_header('X-api-key'),'sk-ant-offline')
            self.assertFalse(r.has_header('Authorization'))
            self.assertEqual(json.loads(r.data)['tools'][0]['name'],'run_stata')
            req['steps']=[dict(command='count',output='74')]
            send.return_value.__enter__.return_value.read.return_value=b'{"content":[{"type":"text","text":"74"}]}'
            self.assertEqual(api.chat(req),{'answer':'74'})
            self.assertEqual(json.loads(send.call_args.args[0].data)['messages'][-1]['content'][0]['type'],'tool_result')

    def test_settings(self):
        for provider,key in [('claude','sk-offline'),('openai','sk-ant-offline'),('other','')]:
            with self.assertRaises(ValueError): api.validate_key(provider,key)
        with tempfile.TemporaryDirectory() as td,patch.object(stata_settings,'PREFS',Path(td)/'prefs.json'):
            with self.assertRaises(ValueError):stata_settings.save('unlisted','mp')
            stata_settings.save('','auto')
            self.assertEqual(stata_settings.read(),dict(folder='',edition='auto'))

    def test_loopback(self):
        with server.HTTPServer(('127.0.0.1',0),server.Handler) as srv,patch.object(server,'host','127.0.0.1:'+str(srv.server_port),create=True),patch.object(server,'credential',return_value='offline-only'),patch.object(server,'saved_key',return_value='offline-only'):
            t=threading.Thread(target=srv.serve_forever,daemon=True)
            t.start()
            try:
                def call(method,path,h,payload=None):
                    c=http.client.HTTPConnection(server.host,timeout=5)
                    c.request(method,path,payload,h)
                    r=c.getresponse()
                    body=r.read()
                    c.close()
                    self.assertNotIn(b'offline-only',body)
                    return r.status
                hdr={'Origin':'http://'+server.host,'X-Session':server.TOKEN}
                self.assertEqual(call('GET','/.env.local',{}),404)
                self.assertEqual(call('GET','/server.py',{}),404)
                self.assertEqual(call('POST','/api',{}),403)
                self.assertEqual(call('POST','/api',dict(hdr,Origin='https://example.org')),403)
                self.assertEqual(call('POST','/export',dict(hdr,Host='localhost')),403)
                self.assertEqual(call('POST','/api',hdr,b'{"op":"settings"}'),200)
            finally:srv.shutdown()
if __name__=='__main__':unittest.main()

