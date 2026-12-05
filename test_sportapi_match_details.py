"""Offline tests for the completed match events/statistics cache."""
import unittest
from datetime import datetime, timezone

from sportapi_match_details import (
    _normalize_events, _normalize_stats, build_match_details,
)


NOW = datetime(2026, 12, 5, 18, 0, tzinfo=timezone.utc)


class SportAPIMatchDetailsTests(unittest.TestCase):
    def target(self, **overrides):
        row = {
            "id": 560676, "status": "FINISHED",
            "h": "Chelsea", "a": "Liverpool",
            "comp": "Premier League", "utc": "2026-12-05T12:30:00Z",
            "score": [3, 0],
        }
        row.update(overrides)
        return row

    def provider_fixture(self, **overrides):
        row = {
            "id": 9001, "home_team": "Chelsea", "away_team": "Liverpool",
            "league_name": "Premier League",
            "kickoff_utc": "2026-12-05T12:30:00Z",
        }
        row.update(overrides)
        return row

    def fake_fetcher(self, calls=None, events=None, stats=None, fixtures=None):
        calls = calls if calls is not None else []
        events = events if events is not None else {
            "success": True, "data": [
                {"event_type": "goal", "team_side": "home",
                 "player_name": "Cole Palmer", "minute": "12'",
                 "extra_info": "Penalty"},
                {"event_type": "yellow_card", "team_side": "away",
                 "player_name": "Player A", "minute": "55'", "extra_info": None},
            ],
        }
        stats = stats if stats is not None else {
            "success": True, "available": True, "data": {
                "home": {"shots": 15, "shots_on_target": 7,
                         "total_passes": 520, "pass_accuracy": 89.2},
                "away": {"shots": 8, "shots_on_target": 2,
                         "total_passes": 410, "pass_accuracy": 82.5},
            },
        }
        fixtures = fixtures if fixtures is not None else [self.provider_fixture()]

        def fetch(path):
            calls.append(path)
            if path.startswith("/fixtures/date/"):
                return {"success": True, "data": fixtures}
            if path.endswith("/events"):
                return events
            if path.endswith("/stats"):
                return stats
            raise AssertionError(f"Unexpected endpoint: {path}")

        return fetch

    def test_completed_fixture_is_matched_and_events_stats_are_saved(self):
        calls = []
        report, summary = build_match_details(
            {"matches": [self.target()]}, {},
            self.fake_fetcher(calls), now=NOW, sleep_fn=lambda _: None,
        )
        row = report["matches"]["560676"]
        self.assertEqual(row["provider_fixture_id"], 9001)
        self.assertTrue(row["events_available"])
        self.assertEqual(row["events"][0]["player"], "Cole Palmer")
        self.assertEqual(row["events"][0]["type"], "goal")
        self.assertTrue(row["stats_available"])
        self.assertEqual(row["stats"]["home"]["shots"], 15)
        self.assertEqual(summary["details_fetched"], 1)
        self.assertEqual(calls, [
            "/fixtures/date/2026-12-05",
            "/fixtures/9001/events",
            "/fixtures/9001/stats",
        ])

    def test_unfinished_fixtures_are_not_requested(self):
        calls = []
        report, summary = build_match_details(
            {"matches": [self.target(status="TIMED")]}, {},
            self.fake_fetcher(calls), now=NOW, sleep_fn=lambda _: None,
        )
        self.assertEqual(report["matches"], {})
        self.assertEqual(calls, [])
        self.assertEqual(summary["details_fetched"], 0)

    def test_ambiguous_provider_match_is_skipped(self):
        rows = [
            self.provider_fixture(id=9001),
            self.provider_fixture(id=9002),
        ]
        report, summary = build_match_details(
            {"matches": [self.target()]}, {},
            self.fake_fetcher(fixtures=rows), now=NOW, sleep_fn=lambda _: None,
        )
        self.assertNotIn("560676", report["matches"])
        self.assertEqual(summary["unmatched_fixture_ids"], ["560676"])

    def test_wrong_date_or_reversed_teams_are_not_matched(self):
        rows = [
            self.provider_fixture(kickoff_utc="2026-12-06T12:30:00Z"),
            self.provider_fixture(id=9002, home_team="Liverpool", away_team="Chelsea"),
        ]
        report, summary = build_match_details(
            {"matches": [self.target()]}, {},
            self.fake_fetcher(fixtures=rows), now=NOW, sleep_fn=lambda _: None,
        )
        self.assertNotIn("560676", report["matches"])
        self.assertEqual(summary["details_fetched"], 0)

    def test_empty_events_for_nonzero_score_are_not_claimed_available(self):
        available, events = _normalize_events(
            {"success": True, "data": []}, [3, 0]
        )
        self.assertFalse(available)
        self.assertEqual(events, [])

    def test_empty_events_for_verified_nil_nil_score_are_available(self):
        available, events = _normalize_events(
            {"success": True, "data": []}, [0, 0]
        )
        self.assertTrue(available)
        self.assertEqual(events, [])

    def test_stats_unavailable_is_not_represented_as_zero(self):
        available, stats = _normalize_stats({
            "success": True, "available": False, "data": None
        })
        self.assertFalse(available)
        self.assertIsNone(stats)

    def test_stats_accept_only_nonnegative_numeric_values(self):
        available, stats = _normalize_stats({
            "success": True, "available": True, "data": {
                "home": {"shots": 4, "fouls": -1, "pass_accuracy": 82.5,
                         "yellow_cards": True},
                "away": {"shots": 2, "total_passes": 300},
            },
        })
        self.assertTrue(available)
        self.assertEqual(stats["home"], {"shots": 4, "pass_accuracy": 82.5})
        self.assertEqual(stats["away"], {"shots": 2, "total_passes": 300})

    def test_recent_cache_entry_prevents_duplicate_provider_calls(self):
        previous = {"updated": "2026-12-05T17:00:00+00:00", "matches": {"560676": {
            "checked_at": NOW.isoformat(), "provider_fixture_id": 9001,
            "events_available": True, "events": [], "stats_available": True,
            "stats": {"home": {}, "away": {}},
        }}}
        calls = []
        report, summary = build_match_details(
            {"matches": [self.target()]}, previous,
            self.fake_fetcher(calls), now=NOW, sleep_fn=lambda _: None,
        )
        self.assertEqual(calls, [])
        self.assertEqual(summary["details_fetched"], 0)
        self.assertEqual(report["updated"], "2026-12-05T17:00:00+00:00")
        self.assertIn("560676", report["matches"])

    def test_run_cap_limits_new_detail_fetches(self):
        targets = [
            self.target(id=560676 + i, h=f"Home {i}", a=f"Away {i}",
                        utc=f"2026-12-05T{10+i:02d}:00:00Z")
            for i in range(3)
        ]
        fixtures = [
            self.provider_fixture(id=9100 + i, home_team=f"Home {i}",
                                  away_team=f"Away {i}",
                                  kickoff_utc=f"2026-12-05T{10+i:02d}:00:00Z")
            for i in range(3)
        ]
        calls = []
        report, summary = build_match_details(
            {"matches": targets}, {},
            self.fake_fetcher(calls, fixtures=fixtures),
            now=NOW, max_fixtures=2, sleep_fn=lambda _: None,
        )
        self.assertEqual(summary["details_fetched"], 2)
        self.assertEqual(len(report["matches"]), 2)

    def test_malformed_data_json_is_rejected(self):
        with self.assertRaises(ValueError):
            build_match_details({}, {}, self.fake_fetcher(),
                                now=NOW, sleep_fn=lambda _: None)


if __name__ == "__main__":
    unittest.main()
