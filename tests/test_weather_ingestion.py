"""Offline regression tests for ECCC hourly CSV parsing."""
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from ingestion_weather import normalize_weather_csv

CSV_HEADER = '"Longitude (x)","Date/Time (LST)","Temp (°C)","Precip. Amount (mm)","Wind Spd (km/h)","Stn Press (kPa)"\n'
CSV_ROW = '"-79.4","2025-01-01 00:00","-3.2","0.0","12","100.1"\n'

class WeatherCsvTests(unittest.TestCase):
    def test_plain_csv(self):
        result = normalize_weather_csv(CSV_HEADER + CSV_ROW)
        self.assertEqual(len(result), 1)
        self.assertAlmostEqual(result['temperature_celsius'].iloc[0], -3.2)
        self.assertEqual(result['precipitation_mm'].iloc[0], 0)

    def test_preamble_and_bom(self):
        preamble = '\ufeffStation Name\nSome information\nClimate ID\nMetadata,has comma\n\n'
        result = normalize_weather_csv(preamble + CSV_HEADER + CSV_ROW)
        self.assertEqual(result['datetime_local'].dt.year.iloc[0], 2025)
        self.assertAlmostEqual(result['wind_speed_kmh'].iloc[0], 12)

    def test_missing_weather_fields_preserved_as_null(self):
        result = normalize_weather_csv('"Date/Time (LST)","Temp (°C)"\n"2025-01-01 00:00","2.0"\n')
        self.assertEqual(len(result), 1)
        self.assertTrue(result['precipitation_mm'].isna().iloc[0])

    def test_html_or_error_text_is_not_silently_accepted(self):
        with self.assertRaisesRegex(ValueError, 'lacks an hourly CSV'):
            normalize_weather_csv('<html>\n<body>Service unavailable, please retry</body>\n</html>')

    def test_empty_body(self):
        with self.assertRaisesRegex(ValueError, 'Empty ECCC response'):
            normalize_weather_csv('  ')

if __name__ == '__main__':
    unittest.main()
