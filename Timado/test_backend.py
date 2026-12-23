"""Regression tests using an isolated copy of the engine and fake clock changes."""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock


class StudyTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / 'backend.py'
        shutil.copyfile(Path(__file__).with_name('backend.py'), path)
        spec = importlib.util.spec_from_file_location('engine', path)
        self.b = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.b)
        self.b.Bridge.start = lambda bridge: None
        self.b.MusicPlayer = Mock
        self.b.send = Mock()
        self.app = self.b.PomodoroApp()
        self.app.select('Study')

    def test_completion_once_per_phase(self):
        a = self.app
        a.start()
        for phase in ('focus', 'short_break'):
            self.b.send.reset_mock()
            a.end_at -= 2000
            a.tick()
            a.tick()
            events = [c.kwargs for c in self.b.send.call_args_list if 'phaseEnded' in c.kwargs]
            self.assertEqual([e['phaseEnded'] for e in events], [phase])
            self.assertTrue(events[0]['message'])

    def test_cycle(self):
        a = self.app
        a.settings['sessions_before_long'] = 2
        original = a.current_module
        a.start()
        a.dispatch('settings', {'theme':'Grove', 'focus_min': 10})
        a.dispatch('select', ['Study', a.modules[1], 'Assessment'])
        a.end_at -= 1600
        a.tick()
        self.assertEqual(a.mode, 'short_break')
        self.assertTrue(a.running)
        self.assertEqual(a.rows[0]['module'], original)
        self.assertEqual(a.rows[0]['actual_min'], 25)
        self.assertEqual(a.rows[0]['activity'], 'Reading')
        a.skip_break()
        a.start()
        a.end_at -= 601
        a.tick()
        self.assertEqual(a.mode, 'long_break')
        self.assertEqual(a.rows[1]['actual_min'], 10)
        self.assertEqual(a.rows[1]['activity'], 'Assessment')
        self.assertEqual(self.b.load_settings()['theme'], 'Grove')

    def test_partial(self):
        a = self.app
        a.start()
        a.stop()
        self.assertEqual(self.b.read_log(), [])
        a.start()
        a.resumed_at -= 90
        a.pause()
        a.stop()
        self.assertEqual(self.b.read_log()[0]['actual_min'], 1.5)

    def test_layout(self):
        a = self.app
        for key, value in [('section','æ—¥æœ¬èªž'), ('module','Notes'), ('group','A'),
                           ('move','A'), ('flag','Revision'), ('method',None),
                           ('archive',''), ('restore','æ—¥æœ¬èªž')]:
            a.dispatch(key, value)
        self.assertEqual(self.b.load_sections()[0]['æ—¥æœ¬èªž']['subsections']['A'], ['Notes'])
        self.assertEqual(self.b.load_meta()['æ—¥æœ¬èªž']['Notes'], {'methodology': True, 'flags':['Revision']})

    def test_legacy(self):
        b = self.b
        b.LOG_FILE.write_text('date,module,actual_min\n2025-01-01,Projects Notes,8\n',encoding='utf8')
        b.migrate_log()
        self.assertEqual(b.read_log()[0]['section'], 'Projects')
        self.assertTrue(b.LOG_FILE.with_name('sessions.csv.bak').exists())


if __name__ == '__main__':
    unittest.main()
