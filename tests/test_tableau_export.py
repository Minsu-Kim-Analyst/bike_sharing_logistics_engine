"""Tableau export database URL regression tests. No database required."""
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from generate_business_metrics import get_engine, ROOT


class ExportConnectionTests(unittest.TestCase):
    def test_uses_installed_psycopg2_driver(self):
        config = {
            'DB_USER': 'bike_app', 'DB_PASS': 'some-password',
            'DB_HOST': 'localhost', 'DB_PORT': '5432',
            'DB_NAME': 'bike_share_dw_revised'
        }
        with patch.dict(os.environ, config):
            engine = get_engine()
        try:
            self.assertEqual(engine.url.drivername, 'postgresql+psycopg2')
            self.assertEqual(engine.url.database, 'bike_share_dw_revised')
            self.assertEqual(engine.url.username, 'bike_app')
        finally:
            engine.dispose()

    def test_url_escapes_special_characters_in_password(self):
        secret = 'p@ss/word:#?+=!'
        with patch.dict(os.environ, {
            'DB_USER': 'bike_app', 'DB_PASS': secret,
            'DB_HOST': 'localhost', 'DB_PORT': '5432',
            'DB_NAME': 'bike_share_dw_revised'
        }):
            engine = get_engine()
        try:
            self.assertEqual(engine.url.password, secret)
            self.assertEqual(engine.url.host, 'localhost')
        finally:
            engine.dispose()

    def test_output_root_is_repo_not_current_directory(self):
        self.assertTrue((ROOT / 'src' / 'generate_business_metrics.py').exists())


if __name__ == '__main__':
    unittest.main()
