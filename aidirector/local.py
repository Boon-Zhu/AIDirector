"""Local-only configuration, shared by tests and diagnostics."""
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def paths(file, section):
    if not file:
        return {}
    file = Path(file).resolve()
    table = tomllib.loads(file.read_text(encoding='utf8'))[section]
    return {key: (file.parent / value).resolve() for key, value in table.items()}


def settings(file):
    local = paths(file, 'local')
    return {**paths(local.get('perform'), 'perform'), **local}
