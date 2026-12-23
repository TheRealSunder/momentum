"""Regression tests using an isolated copy of the engine and fake clock changes."""
import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch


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
        a.dispatch('addActivity', 'Assessment')
        a.dispatch('select', [a.current_section, a.modules[1], 'Assessment'])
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

    def test_rename(self):
        a = self.app
        old, module = a.current_section, a.current_module
        a.dispatch('group', 'Week 1')
        a.dispatch('move', 'Week 1')
        a.dispatch('flag', 'Review')
        a.start()
        a.resumed_at -= 90
        a.stop()
        a.start()
        a.dispatch('rename', [old, 'Writing'])
        self.assertEqual(a.session_section, 'Writing')
        self.assertEqual(a.rows[0]['section'], 'Writing')
        self.assertEqual(self.b.read_log()[0]['section'], 'Writing')
        reopened = self.b.PomodoroApp()
        self.assertEqual(reopened.current_section, 'Writing')
        self.assertEqual(reopened.current_module, module)
        self.assertEqual(reopened.subsections['Week 1'], [module])
        self.assertEqual(reopened.meta[module]['flags'], ['Review'])
        self.assertNotIn(old, reopened.selections)

    def test_failed_rename_rolls_back(self):
        a = self.app
        old = a.current_section
        a.dispatch('flag', 'Keep')
        a.start()
        a.resumed_at -= 90
        a.stop()
        paths = [self.b.LOG_FILE, self.b.SECTIONS_FILE, self.b.META_FILE, self.b.SETTINGS_FILE]
        before = [path.read_bytes() for path in paths]
        replace = Path.replace

        def fail_settings(path, destination):
            if destination == self.b.SETTINGS_FILE:
                raise PermissionError('Settings locked')
            return replace(path, destination)

        with patch.object(Path, 'replace', fail_settings), self.assertRaises(PermissionError):
            a.dispatch('rename', [old, 'Writing'])
        self.assertEqual(a.current_section, old)
        self.assertEqual([path.read_bytes() for path in paths], before)

    def test_move_and_archive_other_section(self):
        a = self.app
        original, module = a.current_section, a.current_module
        other = next(k for k in a.sections if k != original)
        a.dispatch('archive', other)
        for name in (' ', other.lower()):
            with self.assertRaises(ValueError):
                a.dispatch('rename', [original, name])
        a.dispatch('group', 'Notes')
        second = a.modules[1]
        a.dispatch('move', [original, second, 'Notes'])
        self.assertEqual(a.subsections['Notes'], [second])
        self.assertEqual(a.current_module, module)
        a.dispatch('move', [original, second, ''])
        self.assertIn(second, a.main_modules)
        self.assertFalse(a.subsections['Notes'])

    def test_custom_activity(self):
        a = self.app
        self.assertEqual(a.activities, ['Reading'])
        a.dispatch('addActivity', ' Writing ')
        with self.assertRaises(ValueError):
            a.dispatch('addActivity', 'writing')
        reopened = self.b.PomodoroApp()
        reopened.select(a.current_section)
        self.assertEqual(reopened.activity, 'Writing')
        self.assertEqual(reopened.activities, ['Reading', 'Writing'])

    def test_edit_activities(self):
        a = self.app
        module = a.current_module
        a.start()
        a.resumed_at -= 90
        a.stop()
        a.dispatch('addActivity', 'Writing')
        a.dispatch('select', ['Projects', '', 'Reading'])
        a.dispatch('select', ['Study', module, 'Reading'])
        a.start()
        a.dispatch('renameActivity', ['Reading', 'Research'])
        self.assertEqual(a.session_activity, 'Research')
        self.assertEqual(self.b.read_log()[0]['activity'], 'Research')
        with self.assertRaises(ValueError):
            a.dispatch('removeActivity', 'Research')
        a.stop()
        a.dispatch('removeActivity', 'Research')
        self.assertEqual(a.activity, 'Writing')
        self.assertEqual(a.selections['Projects']['activity'], 'Writing')
        reopened = self.b.PomodoroApp()
        self.assertEqual(reopened.activities, ['Writing'])
        self.assertEqual(self.b.read_log()[0]['activity'], 'Research')
        with self.assertRaises(ValueError):
            a.dispatch('removeActivity', 'Writing')

    def test_move_multiple_modules_and_rename_subsection(self):
        a = self.app
        first, second, third = a.modules
        a.dispatch('group', 'Notes')
        a.dispatch('group', 'Review')
        a.dispatch('move', ['Study', third, 'Notes'])
        a.dispatch('renameGroup', ['Study', 'Notes', 'Week 1'])
        self.assertEqual(list(a.subsections), ['Week 1', 'Review'])
        with self.assertRaises(ValueError):
            a.dispatch('move', ['Study', [second, 'Missing'], 'Review'])
        self.assertIn(second, a.main_modules)
        a.dispatch('move', ['Study', [third, second], 'Review'])
        self.assertEqual(a.current_module, first)
        self.assertEqual(a.main_modules, [first])
        self.assertEqual(a.subsections, {'Week 1': [], 'Review': [second, third]})
        self.assertEqual(self.b.load_sections()[0]['Study']['subsections'], a.subsections)
        a.dispatch('ungroup', 'Review')
        self.assertEqual(a.main_modules, [first, second, third])

    def test_focus_volume(self):
        a = self.app
        a.dispatch('volumePreview', 25)
        a.music.set_volume.assert_called_with(0.25)
        self.assertEqual(self.b.load_settings()['music_volume'], 60)
        a.dispatch('volume', 25)
        self.assertEqual(self.b.load_settings()['music_volume'], 25)
        a.dispatch('settings', {'music_muted': True})
        a.dispatch('volume', 80)
        a.music.set_volume.assert_called_with(0.0)
        self.assertEqual(self.b.load_settings()['music_volume'], 80)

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
        for key, value in [('section','日本語'), ('module','Notes'), ('group','A'),
                           ('move','A'), ('flag','Revision'),
                           ('archive',''), ('restore','日本語')]:
            a.dispatch(key, value)
        self.assertEqual(self.b.load_sections()[0]['日本語']['subsections']['A'], ['Notes'])
        self.assertEqual(self.b.load_meta()['日本語']['Notes']['flags'], ['Revision'])

    def test_legacy(self):
        b = self.b
        b.LOG_FILE.write_text('date,module,actual_min\n2025-01-01,Projects Notes,8\n',encoding='utf8')
        b.migrate_log()
        self.assertEqual(b.read_log()[0]['section'], 'Projects')

    def test_legacy_ine(self):
        b = self.b
        b.LOG_FILE.write_text('date,module,actual_min\n2025-01-01,INE Notes,8\n',encoding='utf8')
        b.migrate_log()
        self.assertEqual(b.read_log()[0]['section'], 'INE')
        self.assertTrue(b.LOG_FILE.with_name('sessions.csv.bak').exists())


if __name__ == '__main__':
    unittest.main()
