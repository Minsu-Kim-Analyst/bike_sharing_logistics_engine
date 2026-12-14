"""GBFS v3 localized station-name regression tests; no API/database needed."""
import sys
from pathlib import Path
from unittest import TestCase
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from ingestion_stations import normalize_station_name, fetch_station_data


class StationNameTests(TestCase):
    def test_scalar_name(self):
        self.assertEqual(normalize_station_name('  Queen St  '), 'Queen St')

    def test_localized_name_prefers_english(self):
        self.assertEqual(normalize_station_name([
            {'language': 'fr', 'text': 'Gare'},
            {'language': 'en-CA', 'text': 'Station'}]), 'Station')

    def test_localized_name_falls_back(self):
        self.assertEqual(normalize_station_name([
            {'language': 'fr', 'text': 'Gare'}]), 'Gare')

    def test_invalid_names_fail(self):
        for value in (None, '', [], [{'language':'en'}], {'text': 'missing list'}):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    normalize_station_name(value)

    def test_fetch_normalizes_list_before_ingestion(self):
        response = Mock()
        response.json.return_value = {'data': {'stations': [
            {'station_id': '123', 'name': [{'language': 'fr', 'text': 'Gare'},
                                          {'language': 'en', 'text': 'Station'}],
             'lat': 43.7, 'lon': -79.4, 'capacity': 20}]}}
        with patch('ingestion_stations.requests.get', return_value=response):
            frame = fetch_station_data()
        self.assertEqual(frame['name'].iloc[0], 'Station')
        self.assertEqual(frame['station_id'].iloc[0], 123)
        response.raise_for_status.assert_called_once()
