import unittest
from datetime import date, datetime, timezone
from unittest.mock import patch

import data_pipeline as p


class PipelineTests(unittest.TestCase):
    def spec(self, key):
        return next(x for x in p.INDICATORS if x["key"] == key)

    def test_gdp_same_quarter_not_previous_quarter(self):
        rows = p.transformed_rows(self.spec("gdp"), {"2000-01-01": 100, "2000-10-01": 150, "2001-01-01": 110})
        self.assertAlmostEqual(rows[0]["value"], 10)
        self.assertEqual(rows[0]["year_ago_value"], 100)

    def test_missing_calendar_period_does_not_shift(self):
        rows = p.transformed_rows(self.spec("imacec"), {"2000-01-01": 100, "2001-02-01": 110})
        self.assertEqual(rows, [])

    def test_zero_negative_growth_and_no_history_before_2001(self):
        rows = p.transformed_rows(self.spec("imacec"), {
            "1999-01-01": 90, "2000-01-01": 100, "2000-02-01": 100,
            "2001-01-01": 100, "2001-02-01": 90})
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["value"], 0)
        self.assertAlmostEqual(rows[1]["value"], -10)

    def test_copper_units_and_distinct_frequency_segments(self):
        rows = p.transformed_rows(self.spec("copper"), {"2012-10-05": 3.7},
                                  {"2001-01-01": 0.8, "2012-10-01": 3.6})
        self.assertEqual([r["value"] for r in rows], [0.8, 3.7])
        self.assertEqual([r["segment"] for r in rows], ["Historical", "Current"])

    def test_cpi_join_uses_published_rates_without_growth_twice(self):
        rows = p.transformed_rows(self.spec("inflation"), {"2011-01-01": 2.7},
                                  {"2010-12-01": 3, "2011-01-01": 2.8})
        self.assertEqual([r["value"] for r in rows], [3, 2.7])

    def test_nominal_tpm_regime_filter(self):
        rows = p.transformed_rows(self.spec("tpm"), {"2001-08-08": 3.5, "2001-08-09": 6.5})
        self.assertEqual([r["value"] for r in rows], [6.5])

    def test_observation_status_cutoff_and_nonfinite(self):
        payload = {"Codigo": 0, "Series": {"seriesId": "test", "Obs": [
            {"indexDateString": "01-01-2026", "value": "0", "statusCode": "OK"},
            {"indexDateString": "02-01-2026", "value": "NaN", "statusCode": "OK"},
            {"indexDateString": "03-01-2026", "value": "9", "statusCode": "ND"},
            {"indexDateString": "04-01-2026", "value": "5", "statusCode": "OK"}]}}
        self.assertEqual(p.parse_response(payload, "test", date(2026, 1, 3)), {"2026-01-01": 0})

    def test_error_never_echoes_provider_text(self):
        with self.assertRaises(ValueError) as error:
            p.parse_response({"Codigo": 5, "Descripcion": "token=PRIVATE"}, "x", date.today())
        self.assertNotIn("PRIVATE", str(error.exception))

    @patch("data_pipeline.time.sleep")
    def test_connection_error_redacts_token(self, pause):
        from unittest.mock import Mock
        import requests
        session = Mock()
        session.get.side_effect = requests.ConnectionError("URL contains token=PRIVATE")
        with self.assertRaises(ValueError) as error:
            p.fetch_series(session, "PRIVATE", "code", date(2026, 1, 3))
        self.assertNotIn("PRIVATE", str(error.exception))
        self.assertEqual(session.get.call_count, 3)

    def test_csv_growth_can_be_reconstructed_and_frequency_is_specific(self):
        import csv
        import io
        spec = self.spec("imacec")
        rows = p.transformed_rows(spec, {"2000-01-01": 100, "2001-01-01": 105})
        snapshot = {"cutoff": "2001-02-01", "indicators": {"imacec": dict(spec, rows=rows, status="ok")}}
        exported = list(csv.DictReader(io.StringIO(p.csv_text(snapshot))))[0]
        calculated = 100 * (float(exported["raw_value"]) / float(exported["year_ago_value"]) - 1)
        self.assertAlmostEqual(calculated, float(exported["value"]))
        self.assertEqual(exported["observation_date"], "2001-01-01")

    def test_wrong_series_is_rejected(self):
        with self.assertRaises(ValueError):
            p.parse_response({"Codigo": 0, "Series": {"seriesId": "wrong"}}, "expected", date.today())

    def test_chicago_cutoff_and_dst(self):
        winter = datetime(2026, 1, 5, 14, tzinfo=timezone.utc)
        summer = datetime(2026, 7, 5, 13, tzinfo=timezone.utc)
        self.assertTrue(p.scheduled_hour(winter))
        self.assertTrue(p.scheduled_hour(summer))
        self.assertFalse(p.scheduled_hour(winter.replace(hour=13)))
        self.assertEqual(p.cutoff_date(winter), date(2026, 1, 4))
        near_midnight = datetime(2026, 1, 5, 2, tzinfo=timezone.utc)
        self.assertEqual(p.cutoff_date(near_midnight), date(2026, 1, 3))

    @patch("data_pipeline.fetch_series", side_effect=ValueError("Temporary failure"))
    def test_failed_refresh_preserves_last_good_timestamp(self, mocked):
        row = {"date": "2026-01-02", "value": 900, "raw_value": 900,
               "year_ago_value": None, "series_code": "fx", "segment": "Current"}
        old = {"indicators": {"fx": {"rows": [row], "fetched_at": "2026-01-03T00:00:00+00:00"}}}
        result = p.refresh("test-token", old, datetime(2026, 1, 4, 14, tzinfo=timezone.utc))
        self.assertFalse(result["all_ok"])
        self.assertEqual(result["indicators"]["fx"]["rows"], [row])
        self.assertEqual(result["indicators"]["fx"]["fetched_at"], old["indicators"]["fx"]["fetched_at"])
        self.assertEqual(result["indicators"]["fx"]["status"], "stale")


if __name__ == "__main__":
    unittest.main()
