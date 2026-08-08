'''Parse timerforge job specs.'''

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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog='timerforge',
        description='Parse a timerforge job spec.',
    )
    parser.add_argument('spec', type=Path, help='path to the job INI file')
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        spec = read_spec(args.spec)
    except (OSError, UnicodeError, SpecError, configparser.Error) as exc:
        print(f'timerforge: {exc}', file=sys.stderr)
        return 2
    print(f'parsed {spec.name}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
