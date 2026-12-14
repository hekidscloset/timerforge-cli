'''Tests for timerforge spec parsing and unit rendering.'''

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from src.timerforge import JobSpec, SpecError, main, read_spec, render_units, service_text, timer_text


SPEC_TEXT = '''[job]
name = nightly-backup
command = /usr/local/bin/backup-bundles --dest /srv/backups
schedule = *-*-* 02:30:00
description = Nightly backup bundle
working_directory = /srv/bundles
user = backup
environment = BACKUP_MODE=full;RETENTION_DAYS=14
persistent = true
randomized_delay = 10m
'''


class SpecParsingTest(unittest.TestCase):
    def test_read_spec_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'job.ini'
            path.write_text('[job]\nname = backup\ncommand = /bin/true\nschedule = daily\n', encoding='utf-8')
            spec = read_spec(path)
        self.assertEqual(spec.name, 'backup')
        self.assertEqual(spec.command, '/bin/true')
        self.assertTrue(spec.persistent)

    def test_invalid_name_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'job.ini'
            path.write_text('[job]\nname = bad/name\ncommand = /bin/true\nschedule = daily\n', encoding='utf-8')
            with self.assertRaises(SpecError):
                read_spec(path)

    def test_boolean_values_are_checked(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'job.ini'
            path.write_text('[job]\nname = backup\ncommand = /bin/true\nschedule = daily\npersistent = maybe\n', encoding='utf-8')
            with self.assertRaises(SpecError):
                read_spec(path)


class UnitRenderingTest(unittest.TestCase):
    def setUp(self):
        self.spec = JobSpec(
            name='nightly-backup',
            command='/usr/local/bin/backup-bundles --dest /srv/backups',
            schedule='*-*-* 02:30:00',
            description='Nightly backup bundle',
            working_directory='/srv/bundles',
            user='backup',
            environment='BACKUP_MODE=full;RETENTION_DAYS=14',
            persistent=True,
            randomized_delay='10m',
        )

    def test_service_contains_command_and_install_target(self):
        text = service_text(self.spec)
        self.assertIn('ExecStart=/usr/local/bin/backup-bundles --dest /srv/backups', text)
        self.assertIn('WorkingDirectory=/srv/bundles', text)
        self.assertIn('WantedBy=multi-user.target', text)

    def test_timer_uses_matching_service(self):
        text = timer_text(self.spec)
        self.assertIn('OnCalendar=*-*-* 02:30:00', text)
        self.assertIn('Unit=nightly-backup.service', text)
        self.assertIn('Persistent=true', text)
        self.assertIn('RandomizedDelaySec=10m', text)

    def test_dry_run_does_not_create_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / 'units'
            files = render_units(self.spec, out, dry_run=True)
            self.assertEqual(sorted(files), ['nightly-backup.service', 'nightly-backup.timer'])
            self.assertFalse(out.exists())

    def test_dry_run_reports_units_without_writing(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / 'job.ini'
            spec_path.write_text(SPEC_TEXT, encoding='utf-8')
            out = Path(tmp) / 'units'
            buffer = io.StringIO()
            with redirect_stdout(buffer):
                code = main([str(spec_path), '--out', str(out), '--dry-run'])
            self.assertEqual(code, 0)
            self.assertIn('would write', buffer.getvalue())
            self.assertFalse(out.exists())

    def test_main_writes_both_units(self):
        with tempfile.TemporaryDirectory() as tmp:
            spec_path = Path(tmp) / 'job.ini'
            spec_path.write_text(SPEC_TEXT, encoding='utf-8')
            out = Path(tmp) / 'units'
            self.assertEqual(main([str(spec_path), '--out', str(out)]), 0)
            self.assertTrue((out / 'nightly-backup.service').is_file())
            self.assertTrue((out / 'nightly-backup.timer').is_file())


if __name__ == '__main__':
    unittest.main()
