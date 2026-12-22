import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
import server
from guard import example_name, verified_command


class ExampleTests(unittest.TestCase):
    def test_named_builtin_only(self):
        for cmd in ('sysuse lifeexp, clear','sysuse lifeexp','sysuse lifeexp.dta,clear'):
            self.assertEqual(example_name(cmd,'lifeexp를 분석해줘'),'lifeexp')
        for cmd in ('sysuse ../lifeexp, clear','sysuse lifeexp, replace','sysuse lifeexp\nclear','sysuse $target'):
            self.assertIsNone(example_name(cmd,'lifeexp'))
        with self.assertRaises(ValueError):
            example_name('sysuse lifeexp, clear','uslifeexp')
        with self.assertRaises(ValueError):
            verified_command('sysuse lifeexp, clear', [])

    def test_unsaved_data_and_unavailable_examples(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(server,'active_folder',tmp), \
             patch.object(server,'Macro',create=True) as macro, patch.object(server,'run') as run:
            macro.getGlobal.return_value='1'
            path=Path(tmp)/'ado/base/l/lifeexp.dta'
            path.parent.mkdir(parents=True)
            path.touch()
            with self.assertRaisesRegex(ValueError,'저장하지'):
                server.load_example('lifeexp')
            macro.getGlobal.return_value='0'
            with self.assertRaisesRegex(ValueError,'내장 예제'):
                server.load_example('missing')
            run.assert_not_called()
