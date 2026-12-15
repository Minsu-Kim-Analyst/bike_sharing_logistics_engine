"""Synthetic tests for extracted Tableau package integrity checks."""
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "tableau"))
from verify_extract_package import verify


class TableauPackageChecks(unittest.TestCase):
    def test_insufficient_extracts_are_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "demo.twbx"
            with ZipFile(path, "w") as f:
                f.writestr("workbook.twb", "<workbook><dashboards><dashboard name='Observed'/><dashboard name='Scenario'/></dashboards></workbook>")
            with self.assertRaisesRegex(ValueError, "Hyper"):
                verify(path)

    def test_legacy_revenue_label_is_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "demo.twbx"
            with ZipFile(path, "w") as f:
                f.writestr("workbook.twb", "<workbook><dashboards><dashboard name='Observed'/><dashboard name='Scenario'/></dashboards><datasources/><text>Estimated Lost Revenue</text></workbook>")
                for i in range(5):
                    f.writestr(f"Data/extract{i}.hyper", b"fixture")
            with self.assertRaisesRegex(ValueError, "legacy labels"):
                verify(path)

if __name__ == "__main__":
    unittest.main()
