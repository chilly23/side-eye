import json

from .store import atomic_json
from .credentials import protect

DEFAULTS = {'endpoint': '', 'model': '', 'encrypted_key': '', 'excluded_titles': ['InPrivate', 'Incognito'],
            'widget': True, 'max_gib': 10, 'reduced_motion': False, 'transparency': 0}




def load(root):
    path = root / 'settings.json'
    try:
        saved=json.loads(path.read_text('utf-8')) if path.exists() else {}
        if not isinstance(saved,dict):
            raise ValueError('Invalid settings')
        for key,value in saved.items():
            if key in DEFAULTS and type(value) is not type(DEFAULTS[key]):
                raise ValueError('Invalid setting type')
        if not 1 <= saved.get('max_gib',10) <= 100:
            raise ValueError('Invalid storage limit')
        if not 0 <= saved.get('transparency',0) <= 100:
            raise ValueError('Invalid transparency')
        if any(not isinstance(v,str) for v in saved.get('excluded_titles',[])):
            raise ValueError('Invalid exclusions')
        return DEFAULTS | saved
    except (OSError,ValueError):
        # Never salvage a partial endpoint or credential into a live connection.
        return dict(DEFAULTS, settings_notice='Settings could not be read. Connection reset; original file retained.')


def save(root, settings):
    atomic_json(root / 'settings.json', settings)
