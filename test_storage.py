"""Settings tests use isolated in-memory credentials only."""
import json
import os
import unittest
from unittest.mock import patch

import assistant_api as api
import server


@unittest.skipUnless(os.name == 'nt', 'Windows settings')
class Storage(unittest.TestCase):
    def setUp(self):
        self.store = {}
        vault = self.enterContext(patch.object(api, 'pilot_vault'))
        vault.read.side_effect = lambda provider: self.store.get(provider, '')
        vault.save.side_effect = self.store.__setitem__
        vault.forget.side_effect = lambda provider: self.store.pop(provider, None)
        self.enterContext(patch.dict(api.session_keys, clear=True))
        self.enterContext(patch.dict(os.environ, OPENAI_API_KEY='', ANTHROPIC_API_KEY=''))
        self.enterContext(patch.object(server.settings, 'read', return_value={}))
        self.enterContext(patch.object(server.settings, 'folders', return_value={}))

    def test_session_override_and_restart(self):
        api.configure('openai', 'sk-first')
        self.assertFalse(self.store)
        api.configure('openai', '', 'save')
        api.configure('openai', 'sk-tmp')
        self.assertEqual(api.credential(), 'sk-tmp')
        api.session_keys.clear()
        self.assertEqual(api.credential(), 'sk-first')

    def test_save_replace_forget_and_status(self):
        api.configure('claude', 'sk-ant-test', 'save')
        for key in ('sk-first', 'sk-second'):
            result = server.action(dict(op='configure', provider='openai', key=key,
                                        storage='save', stata={}))
            self.assertTrue(result['saved']['openai'])
            self.assertNotIn('sk-', json.dumps(result))
            self.assertEqual(api.credential(), key)
        api.configure('openai', 'sk-temp')
        api.configure('openai', '', 'forget')
        self.assertFalse(api.credential())
        self.assertEqual(api.credential('claude'), 'sk-ant-test')

    def test_no_implicit_environment_persistence(self):
        os.environ['OPENAI_API_KEY'] = 'sk-env'
        for value in ('', 'sk-ant-wrong'):
            with self.assertRaises(ValueError):
                api.configure('openai', value, 'save')
        self.assertFalse(self.store)
        self.assertEqual(api.credential(), 'sk-env')
