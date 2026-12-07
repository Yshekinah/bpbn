import os
import subprocess
import sys

from django.conf import settings
from django.test import SimpleTestCase


def load_settings(env):
    """Import bpbn.settings in a fresh process with the given environment; return the result."""
    clean_env = {k: v for k, v in os.environ.items() if not k.startswith('DJANGO_')}
    return subprocess.run([sys.executable, '-c', 'import bpbn.settings as s; print(s.DEBUG, s.SECRET_KEY)'],
                          env={**clean_env, **env}, cwd=settings.BASE_DIR, capture_output=True, text=True)


class SettingsSecurityTest(SimpleTestCase):

    def test_production_refuses_to_start_without_secret_key(self):
        result = load_settings({})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('DJANGO_SECRET_KEY', result.stderr)

    def test_secret_key_and_debug_come_from_environment(self):
        result = load_settings({'DJANGO_SECRET_KEY': 'from-env'})
        self.assertEqual(result.stdout.split(), ['False', 'from-env'])

    def test_old_leaked_key_is_gone(self):
        with open(os.path.join(settings.BASE_DIR, 'bpbn', 'settings.py'), encoding='utf-8') as f:
            source = f.read()
        self.assertNotIn('e^zzrs@r', source)
        self.assertNotIn('52.59.228.47', source)
