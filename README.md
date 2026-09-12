# timerforge-cli

timerforge-cli turns a small INI job spec into a matching systemd service and timer pair. It is a single-file Python CLI with no dependencies and writes only the two unit files requested by the spec.

## Quick start

Create `job.ini`:

```ini
[job]
name = nightly-backup
command = /usr/local/bin/backup-bundles --dest /srv/backups
schedule = *-*-* 02:30:00
persistent = true
randomized_delay = 10m
environment = BACKUP_MODE=full;RETENTION_DAYS=14
```

Render the units:

```sh
python -m src.timerforge examples/job.ini --out units/
```

Expected output:

```text
wrote units/nightly-backup.service
wrote units/nightly-backup.timer
```

Inspect before installing:

```sh
systemctl cat --no-pager units/nightly-backup.service
```

## Spec fields

| Field | Required | Notes |
| --- | --- | --- |
| `name` | no | Defaults to the spec filename. Letters, digits, `.`, `_`, `@`, and `-` only. |
| `command` | yes | Written to `ExecStart`. |
| `schedule` | yes | Written to `OnCalendar`. |
| `description` | no | Falls back to the job name. |
| `working_directory` | no | Written to `WorkingDirectory`. |
| `user` | no | Written to `User`. |
| `environment` | no | Semicolon-separated `KEY=value` entries. |
| `persistent` | no | Boolean, defaults to `true`. |
| `randomized_delay` | no | Written to `RandomizedDelaySec`. |

## Generated units

The service is a `Type=oneshot` unit with `WantedBy=multi-user.target`. The timer uses `OnCalendar` from the spec, sets `Unit=<name>.service`, and installs under `timers.target`. Rendering is deterministic: the same spec and output directory produce the same two files.

## Validation

The CLI exits with status `2` for missing sections, empty commands or schedules, invalid names, and malformed booleans. Output directories are created with `parents=True`; existing unit files are replaced only when rendering succeeds.

## Development and tests

Run the test suite with the standard library runner:

```sh
python -m unittest discover -s tests -v
```

The project targets Python 3.10 or newer and uses only `argparse`, `configparser`, `pathlib`, `dataclasses`, and `unittest` from the standard library.

## Limitations and license

The renderer covers the common service/timer pair; it does not install units, run `systemctl daemon-reload`, or manage drop-ins. See `LICENSE` for the MIT terms.
