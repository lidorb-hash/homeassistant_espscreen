"""Optional immutable source manifest, included only in an isolated beta addon."""
import json
import re
from pathlib import Path


def load(path):
    path = Path(path)
    if not path.exists():
        return None
    data = json.loads(path.read_text(encoding='utf-8'))
    if (not isinstance(data, dict) or set(data) != {'repository', 'commit'}
            or not isinstance(data['repository'], str)
            or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*/[A-Za-z0-9][A-Za-z0-9_.-]*', data['repository'])
            or not isinstance(data['commit'], str)
            or not re.fullmatch(r'[0-9a-f]{40}', data['commit'])):
        raise ValueError('Invalid immutable beta source manifest')
    return data


BETA = load(Path(__file__).with_name('hebrew_beta_source.json'))
