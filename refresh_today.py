"""Refresh only today's club fixtures and results, preserving model inputs/history."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from pitchiq_data import validate_competition_fixtures

BASE = "https://api.football-data.org/v4"
COMPS = ["PL", "PD", "SA", "BL1", "FL1", "CL", "ELC", "DED", "PPL", "BSA"]
LOCAL_TZ = ZoneInfo("Asia/Qatar")
REQUEST_INTERVAL_SECONDS = 7.0
_last_request_at = None


def daily_date_window(now=None, local_tz=LOCAL_TZ):
    """Return provider UTC date filters and exact local-day UTC boundaries."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    local_now = now.astimezone(local_tz)
    local_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0)
    local_end = local_start + timedelta(days=1)
    utc_start = local_start.astimezone(timezone.utc)
    utc_end = local_end.astimezone(timezone.utc)
    # dateTo is exclusive in football-data.org's v4 date-range filters.
    date_from = utc_start.date().isoformat()
    date_to = (utc_end.date() + timedelta(days=1)).isoformat()
    return date_from, date_to, utc_start, utc_end, local_start.date().isoformat()


def _pace_request():
    global _last_request_at
    if _last_request_at is not None:
        remaining = REQUEST_INTERVAL_SECONDS - (time.monotonic() - _last_request_at)
        if remaining > 0:
            time.sleep(remaining)
    _last_request_at = time.monotonic()


def validate_today_matches(payload):
    """Validate a combined date-filtered response across the configured club leagues."""
    if not isinstance(payload, dict) or not isinstance(payload.get("matches"), list):
        raise ValueError("combined match response must contain a matches list")
    validated = []
    for index, fixture in enumerate(payload["matches"]):
        competition = fixture.get("competition") if isinstance(fixture, dict) else None
        code = competition.get("code") if isinstance(competition, dict) else None
        if code not in COMPS:
            raise ValueError(f"match {index} has an unknown or non-club competition code")
        if not isinstance(competition.get("name"), str) or not competition["name"].strip():
            raise ValueError(f"match {index} has no competition name")
        validate_competition_fixtures(
            {"competition": {"name": competition["name"]}, "matches": [fixture]}, code
        )
        validated.append(fixture)
    return validated


def fetch_day_fixtures(date_from, date_to, token):
    """Fetch today's matches for all supported club competitions in one API call."""
    query = urllib.parse.urlencode({
        "competitions": ",".join(COMPS),
        "dateFrom": date_from,
        "dateTo": date_to,
    })
    request = urllib.request.Request(
        f"{BASE}/matches?{query}", headers={"X-Auth-Token": token}
    )
    last_error = None
    for attempt in range(3):
        _pace_request()
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                payload = json.load(response)
            return validate_today_matches(payload)
        except urllib.error.HTTPError as error:
            last_error = f"HTTP {error.code} for today's club matches"
            if error.code == 429:
                time.sleep(65)
            elif error.code >= 500:
                time.sleep(5 * (attempt + 1))
            else:
                raise RuntimeError(last_error) from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            last_error = f"{type(error).__name__}: {error}"
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Could not refresh today's club matches after 3 attempts: {last_error}")

def _score_pair(fixture):
    score = fixture.get("score")
    full_time = score.get("fullTime") if isinstance(score, dict) else None
    if not isinstance(full_time, dict):
        return None
    home, away = full_time.get("home"), full_time.get("away")
    if (isinstance(home, bool) or not isinstance(home, int) or home < 0
            or isinstance(away, bool) or not isinstance(away, int) or away < 0):
        return None
    return [home, away]


def apply_daily_updates(data, predictions, evaluation, fixtures, now=None,
                        utc_start=None, utc_end=None, local_day=None):
    """Update today's known fixtures/results only; never recalculate forecasts."""
    now = now or datetime.now(timezone.utc)
    if utc_start is None or utc_end is None or local_day is None:
        _, _, utc_start, utc_end, local_day = daily_date_window(now)

    existing = {str(row.get("id")): row for row in data.get("matches", [])
                if isinstance(row, dict) and row.get("id") is not None}
    matched = 0
    changed = 0
    finished = 0
    unmatched = 0

    for fixture in fixtures:
        kickoff_text = fixture.get("utcDate")
        if not kickoff_text:
            continue
        try:
            kickoff = datetime.fromisoformat(kickoff_text.replace("Z", "+00:00"))
        except (TypeError, ValueError):
            continue
        if kickoff.tzinfo is None or not (utc_start <= kickoff.astimezone(timezone.utc) < utc_end):
            continue

        key = str(fixture.get("id"))
        row = existing.get(key)
        if row is None:
            # New same-day fixtures without precomputed inputs wait for the
            # normal full updater; never publish an unforecastable partial row.
            unmatched += 1
            continue

        new_status = fixture.get("status", row.get("status"))
        new_utc = kickoff.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        new_score = _score_pair(fixture)
        if (row.get("status") != new_status or row.get("utc") != new_utc
                or row.get("score") != new_score):
            changed += 1
        row["status"] = new_status
        row["utc"] = new_utc
        row["score"] = new_score
        matched += 1

        if new_status == "FINISHED" and new_score is not None:
            finished += 1
            for ledger in (predictions, evaluation):
                record = ledger.get(key)
                if isinstance(record, dict) and record.get("final") != new_score:
                    # Only the result may change. The saved probability, inputs,
                    # and original forecast timestamp remain untouched.
                    record["final"] = list(new_score)
                    changed += 1

    # Avoid a repository commit every five minutes when no fixture changed.
    # The last successful data-change time remains honest and useful.
    if changed:
        data["today_matches_updated"] = now.astimezone(timezone.utc).isoformat()
        data["today_matches_date"] = local_day
        data["today_matches_source"] = "football-data.org"
    return {
        "matched": matched, "changed": changed, "finished": finished,
        "unmatched_new": unmatched,
    }

def _load_json(path):
    try:
        with open(path, encoding="utf-8") as handle:
            value = json.load(handle)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Cannot safely read {path}: {error}") from None
    if not isinstance(value, dict):
        raise RuntimeError(f"Refusing to update malformed {path}: expected an object")
    return value


def _write_json(path, value):
    temporary = Path(str(path) + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temporary.replace(path)


def main():
    token = os.environ.get("FOOTBALL_DATA_KEY")
    if not token:
        raise RuntimeError("FOOTBALL_DATA_KEY is required")
    date_from, date_to, utc_start, utc_end, local_day = daily_date_window()
    # One date-filtered provider request covers all subscribed club competitions.
    all_fixtures = fetch_day_fixtures(date_from, date_to, token)

    data = _load_json("data.json")
    predictions = _load_json("predictions.json")
    evaluation = _load_json("model_evaluation.json")
    report = apply_daily_updates(
        data, predictions, evaluation, all_fixtures,
        utc_start=utc_start, utc_end=utc_end, local_day=local_day,
    )
    _write_json("data.json", data)
    _write_json("predictions.json", predictions)
    _write_json("model_evaluation.json", evaluation)
    print(
        f"Qatar matchday {local_day}: provider_fixtures={len(all_fixtures)}, "
        f"updated_existing={report['matched']}, finished_results={report['finished']}, "
        f"new_fixtures_waiting_for_full_refresh={report['unmatched_new']}"
    )


if __name__ == "__main__":
    main()
