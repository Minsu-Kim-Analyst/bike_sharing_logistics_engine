"""GeoMet hourly observations: API contract, station coverage and fail-closed checks."""
import sys
import unittest
from pathlib import Path
from unittest.mock import patch, Mock
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from ingestion_weather import (GEOMET_HOURLY_URL, fetch_month_geomet, 
                               normalize_geomet_hourly, ingest_full_year_weather)

CLIMATE_ID = '6158731'


def make_payload(year=2025, month=1, count=700, climate_id=CLIMATE_ID):
    from datetime import datetime, timedelta
    start = datetime(year, month, 1)
    return {
        'type': 'FeatureCollection',
        'numberMatched': count,
        'features': [
            {'type': 'Feature', 'properties': {
                'CLIMATE_IDENTIFIER': climate_id,
                'LOCAL_DATE': (start + timedelta(hours=i)).strftime('%Y-%m-%d %H:%M:%S'),
                'TEMP': -2.2,
                'PRECIP_AMOUNT': None,
                'WIND_SPEED': 12,
                'STATION_PRESSURE': 99.8,
            }} for i in range(count)
        ],
    }


class GeometHourlyTests(unittest.TestCase):
    def test_normalizes_hourly_observations(self):
        frame = normalize_geomet_hourly(make_payload(), CLIMATE_ID, 2025, 1)
        self.assertEqual(len(frame), 700)
        self.assertEqual(frame['temperature_celsius'].iloc[0], -2.2)
        self.assertEqual(frame['wind_speed_kmh'].iloc[0], 12)
        self.assertTrue(frame['precipitation_mm'].isna().all())
        self.assertEqual(frame['datetime_local'].dt.month.iloc[-1], 1)

    def test_rejects_wrong_station(self):
        with self.assertRaisesRegex(ValueError, 'Unexpected GeoMet station'):
            normalize_geomet_hourly(make_payload(climate_id='0000000'), CLIMATE_ID, 2025, 1)

    def test_rejects_outside_month(self):
        with self.assertRaisesRegex(ValueError, 'outside requested month'):
            normalize_geomet_hourly(make_payload(count=744, month=2), CLIMATE_ID, 2025, 2)

    def test_rejects_truncated_response(self):
        payload = make_payload(count=700)
        payload['numberMatched'] = 743
        with self.assertRaisesRegex(ValueError, 'response truncated'):
            normalize_geomet_hourly(payload, CLIMATE_ID, 2025, 1)

    def test_rejects_sparse_month(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete month'):
            normalize_geomet_hourly(make_payload(count=20), CLIMATE_ID, 2025, 1)

    def test_rejects_zero_temperature(self):
        payload = make_payload()
        for feature in payload['features']:
            feature['properties']['TEMP'] = None
        with self.assertRaisesRegex(ValueError, 'no temperature'):
            normalize_geomet_hourly(payload, CLIMATE_ID, 2025, 1)

    def test_rejects_error_page_and_uses_ogc_parameters(self):
        response = Mock()
        response.headers = {'content-type': 'text/html'}
        response.status_code = 200
        response.text = '<!DOCTYPE html><html>Maintenance</html>'
        with patch('ingestion_weather.requests.get', return_value=response) as get:
            with self.assertRaisesRegex(ValueError, 'not JSON'):
                fetch_month_geomet(2025, 1, CLIMATE_ID)
        args, kwargs = get.call_args
        self.assertEqual(args[0], GEOMET_HOURLY_URL)
        self.assertIn("properties.CLIMATE_IDENTIFIER = '6158731'", kwargs['params']['filter'])
        self.assertIn("properties.LOCAL_YEAR = 2025", kwargs['params']['filter'])
        self.assertEqual(kwargs['params']['limit'], 1000)

    def test_fetch_normalizes_geojson(self):
        response = Mock()
        response.headers = {'content-type': 'application/geo+json'}
        response.status_code = 200
        response.json.return_value = make_payload()
        with patch('ingestion_weather.requests.get', return_value=response):
            frame = fetch_month_geomet(2025, 1, CLIMATE_ID)
        self.assertEqual(len(frame), 700)

    def test_rejects_incomplete_year_without_db_write(self):
        from datetime import datetime, timedelta
        import pandas as pd
        def sparse_month(year, month, climate_identifier):
            start = datetime(year, month, 1)
            return pd.DataFrame([
                (start + timedelta(hours=i), 2, None, 3, 100)
                for i in range(650)
            ], columns=['datetime_local', 'temperature_celsius',
                        'precipitation_mm', 'wind_speed_kmh', 'station_pressure_kpa'])
        with patch('ingestion_weather.fetch_month_geomet', side_effect=sparse_month):
            with patch('ingestion_weather.get_engine') as engine:
                with self.assertRaisesRegex(ValueError, 'Incomplete year'):
                    ingest_full_year_weather(2025)
                engine.assert_not_called()


if __name__ == '__main__':
    unittest.main()
