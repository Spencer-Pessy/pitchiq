import unittest
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from refresh_today import apply_daily_updates, daily_date_window, validate_today_matches


class DailyRefreshWindowTests(unittest.TestCase):
    def test_qatar_day_uses_two_utc_calendar_dates_when_needed(self):
        now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        date_from, date_to, start, end, local_day = daily_date_window(now)
        self.assertEqual(local_day, "2026-12-16")
        self.assertEqual(date_from, "2026-12-15")
        self.assertEqual(date_to, "2026-12-17")
        self.assertEqual(start, datetime(2026, 12, 15, 21, 0, tzinfo=timezone.utc))
        self.assertEqual(end, datetime(2026, 12, 16, 21, 0, tzinfo=timezone.utc))

    def test_rejects_naive_datetime(self):
        with self.assertRaises(ValueError):
            daily_date_window(datetime(2026, 12, 16, 10, 0))

    def test_combined_response_accepts_only_configured_club_competitions(self):
        fixture = {
            "id": 123,
            "utcDate": "2026-12-16T11:00:00Z",
            "status": "SCHEDULED",
            "competition": {"code": "PL", "name": "Premier League"},
            "homeTeam": {"id": 1, "name": "Home FC"},
            "awayTeam": {"id": 2, "name": "Away FC"},
            "score": {"fullTime": {"home": None, "away": None}},
        }
        self.assertEqual(validate_today_matches({"matches": [fixture]}), [fixture])
        fixture["competition"] = {"code": "WC", "name": "World Cup"}
        with self.assertRaises(ValueError):
            validate_today_matches({"matches": [fixture]})

    def test_combined_response_rejects_missing_match_list(self):
        with self.assertRaises(ValueError):
            validate_today_matches({})


class DailyRefreshMergeTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 16, 10, 0, tzinfo=timezone.utc)
        self.data = {
            "updated": "2026-12-16T02:16:16+00:00",
            "matches": [{
                "id": 123, "status": "SCHEDULED", "utc": "2026-12-16T11:00:00Z",
                "h": "Home", "a": "Away", "s": {"h": {"elo": 1500}},
                "h2h": {"played": 1}, "score": None,
            }],
        }
        self.predictions = {
            "123": {"p": {"ph": 0.5, "pd": 0.2, "pa": 0.3},
                    "inputs": {"home": {"elo": 1500}},
                    "made": "2026-12-15T08:00:00+00:00", "final": None}
        }
        self.evaluation = {
            "123": {"p": {"ph": 0.4}, "made": "2026-12-15T08:00:00+00:00", "final": None}
        }

    def test_updates_today_score_and_result_without_rewriting_forecast(self):
        fixture = {
            "id": 123, "utcDate": "2026-12-16T11:00:00Z", "status": "FINISHED",
            "score": {"fullTime": {"home": 2, "away": 1}},
        }
        original_probability = dict(self.predictions["123"]["p"])
        report = apply_daily_updates(
            self.data, self.predictions, self.evaluation, [fixture], now=self.now
        )
        self.assertEqual(report["matched"], 1)
        self.assertEqual(report["finished"], 1)
        self.assertEqual(self.data["matches"][0]["score"], [2, 1])
        self.assertEqual(self.data["matches"][0]["status"], "FINISHED")
        self.assertEqual(self.data["matches"][0]["s"], {"h": {"elo": 1500}})
        self.assertEqual(self.data["matches"][0]["h2h"], {"played": 1})
        self.assertEqual(self.data["updated"], "2026-12-16T02:16:16+00:00")
        self.assertEqual(self.predictions["123"]["p"], original_probability)
        self.assertEqual(self.predictions["123"]["made"], "2026-12-15T08:00:00+00:00")
        self.assertEqual(self.predictions["123"]["final"], [2, 1])
        self.assertEqual(self.evaluation["123"]["final"], [2, 1])
        self.assertEqual(self.data["today_matches_date"], "2026-12-16")

    def test_unmatched_new_fixture_is_not_published_without_model_inputs(self):
        fixture = {
            "id": 999, "utcDate": "2026-12-16T12:00:00Z", "status": "SCHEDULED",
            "score": {"fullTime": {"home": None, "away": None}},
        }
        report = apply_daily_updates(
            self.data, self.predictions, self.evaluation, [fixture], now=self.now
        )
        self.assertEqual(report["matched"], 0)
        self.assertEqual(report["unmatched_new"], 1)
        self.assertEqual(len(self.data["matches"]), 1)

    def test_out_of_day_fixture_is_ignored(self):
        fixture = {
            "id": 123, "utcDate": "2026-12-17T01:00:00Z", "status": "FINISHED",
            "score": {"fullTime": {"home": 3, "away": 0}},
        }
        report = apply_daily_updates(
            self.data, self.predictions, self.evaluation, [fixture], now=self.now
        )
        self.assertEqual(report["matched"], 0)
        self.assertIsNone(self.predictions["123"]["final"])

    def test_no_match_changes_do_not_advance_published_timestamp(self):
        self.data["today_matches_updated"] = "2026-12-16T08:00:00+00:00"
        self.data["today_matches_date"] = "2026-12-16"
        fixture = {
            "id": 123, "utcDate": "2026-12-16T11:00:00Z", "status": "SCHEDULED",
            "score": {"fullTime": {"home": None, "away": None}},
        }
        report = apply_daily_updates(
            self.data, self.predictions, self.evaluation, [fixture], now=self.now
        )
        self.assertEqual(report["changed"], 0)
        self.assertEqual(self.data["today_matches_updated"], "2026-12-16T08:00:00+00:00")

    def test_empty_day_does_not_create_a_refresh_commit_marker(self):
        report = apply_daily_updates(
            self.data, self.predictions, self.evaluation, [], now=self.now
        )
        self.assertEqual(report["changed"], 0)
        self.assertNotIn("today_matches_updated", self.data)


if __name__ == "__main__":
    unittest.main()
