'''Render systemd service and timer units from a small INI spec.'''

from __future__ import annotations

import argparse
import configparser
import re
import sys
from dataclasses import dataclass
from pathlib import Path

NAME_RE = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.@-]{0,63}$')
BOOL_VALUES = {
    '1': True,
    'yes': True,
    'true': True,
    'on': True,
    '0': False,
    'no': False,
    'false': False,
    'off': False,
}


class SpecError(ValueError):
    '''Raised when a job spec cannot be rendered.'''


@dataclass(frozen=True)
class JobSpec:
    name: str
    command: str
    schedule: str
    description: str = ''
    working_directory: str = ''
    user: str = ''
    environment: str = ''
    persistent: bool = True
    randomized_delay: str = ''


def parse_bool(value: str, field: str) -> bool:
    key = value.strip().lower()
    if key not in BOOL_VALUES:
        raise SpecError(f'{field} must be a boolean')
    return BOOL_VALUES[key]


def read_spec(path: Path) -> JobSpec:
    parser = configparser.ConfigParser(interpolation=None)
    parser.read_string(path.read_text(encoding='utf-8'))
    if 'job' not in parser:
        raise SpecError('missing [job] section')
    section = parser['job']
    name = section.get('name', path.stem).strip()
    if not NAME_RE.match(name):
        raise SpecError('name must use letters, digits, dot, underscore, at sign, or hyphen')
    command = section.get('command', '').strip()
    if not command:
        raise SpecError('command is required')
    schedule = section.get('schedule', '').strip()
    if not schedule:
        raise SpecError('schedule is required')
    if chr(10) in schedule:
        raise SpecError('schedule must be a single line')
    return JobSpec(
        name=name,
        command=command,
        schedule=schedule,
        description=section.get('description', '').strip(),
        working_directory=section.get('working_directory', '').strip(),
        user=section.get('user', '').strip(),
        environment=section.get('environment', '').strip(),
        persistent=parse_bool(section.get('persistent', 'true'), 'persistent'),
        randomized_delay=section.get('randomized_delay', '').strip(),
    )


def _single_line(value: str, field: str) -> str:
    if chr(10) in value:
        raise SpecError(f'{field} must be a single line')
    return value.strip()


def service_text(spec: JobSpec) -> str:
    description = _single_line(spec.description or spec.name, 'description')
    command = _single_line(spec.command, 'command')
    lines = [
        '[Unit]',
        f'Description={description}',
        '',
        '[Service]',
        'Type=oneshot',
        f'ExecStart={command}',
    ]
    if spec.working_directory:
        working_directory = _single_line(spec.working_directory, 'working_directory')
        lines.append(f'WorkingDirectory={working_directory}')
    if spec.user:
        user = _single_line(spec.user, 'user')
        lines.append(f'User={user}')
    if spec.environment:
        for item in spec.environment.split(';'):
            entry = item.strip()
            if entry:
                environment = _single_line(entry, 'environment')
                lines.append(f'Environment={environment}')
    lines.extend(['', '[Install]', 'WantedBy=multi-user.target', ''])
    return chr(10).join(lines)


def timer_text(spec: JobSpec) -> str:
    description = _single_line(spec.description or spec.name, 'description')
    schedule = _single_line(spec.schedule, 'schedule')
    persistent = 'true' if spec.persistent else 'false'
    lines = [
        '[Unit]',
        f'Description=Timer for {description}',
        '',
        '[Timer]',
        f'OnCalendar={schedule}',
        f'Unit={spec.name}.service',
        f'Persistent={persistent}',
    ]
    if spec.randomized_delay:
        delay = _single_line(spec.randomized_delay, 'randomized_delay')
        lines.append(f'RandomizedDelaySec={delay}')
    lines.extend(['', '[Install]', 'WantedBy=timers.target', ''])
    return chr(10).join(lines)


def render_units(spec: JobSpec, out_dir: Path, dry_run: bool = False) -> dict[str, str]:
    files = {
        f'{spec.name}.service': service_text(spec),
        f'{spec.name}.timer': timer_text(spec),
    }
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
        for filename, content in files.items():
            (out_dir / filename).write_text(content, encoding='utf-8')
    return files


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='timerforge',
        description='Render a systemd service and timer pair from an INI job spec.',
    )
    parser.add_argument('spec', type=Path, help='path to the job INI file')
    parser.add_argument('--out', type=Path, default=Path('units'), help='output directory')
    parser.add_argument('--dry-run', action='store_true', help='print planned files without writing')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        spec = read_spec(args.spec)
        files = render_units(spec, args.out, args.dry_run)
    except (OSError, UnicodeError, SpecError, configparser.Error) as exc:
        print(f'timerforge: {exc}', file=sys.stderr)
        return 2
    action = 'would write' if args.dry_run else 'wrote'
    for filename in files:
        print(f'{action} {args.out / filename}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
