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


def fetch_competition_day(code, date_from, date_to, token):
    query = urllib.parse.urlencode({"dateFrom": date_from, "dateTo": date_to})
    url = f"{BASE}/competitions/{code}/matches?{query}"
    request = urllib.request.Request(url, headers={"X-Auth-Token": token})
    last_error = None
    for attempt in range(3):
        _pace_request()
        try:
            with urllib.request.urlopen(request, timeout=25) as response:
                payload = json.load(response)
            rows = validate_competition_fixtures(payload, code)
            return rows
        except urllib.error.HTTPError as error:
            last_error = f"HTTP {error.code} for {code}"
            if error.code == 429:
                time.sleep(65)
            elif error.code >= 500:
                time.sleep(5 * (attempt + 1))
            else:
                raise RuntimeError(last_error) from None
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            last_error = f"{type(error).__name__} for {code}: {error}"
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"Could not refresh {code} after 3 attempts: {last_error}")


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

        row["status"] = fixture.get("status", row.get("status"))
        row["utc"] = kickoff.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
        row["score"] = _score_pair(fixture)
        matched += 1

        score = _score_pair(fixture)
        if row["status"] == "FINISHED" and score is not None:
            finished += 1
            for ledger in (predictions, evaluation):
                record = ledger.get(key)
                if isinstance(record, dict):
                    # Only the result may change. The saved probability, inputs,
                    # and original forecast timestamp remain untouched.
                    record["final"] = list(score)

    data["today_matches_updated"] = now.astimezone(timezone.utc).isoformat()
    data["today_matches_date"] = local_day
    data["today_matches_source"] = "football-data.org"
    return {"matched": matched, "finished": finished, "unmatched_new": unmatched}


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
    all_fixtures = []
    # Fetch every configured competition before touching any published file.
    for code in COMPS:
        rows = fetch_competition_day(code, date_from, date_to, token)
        for fixture in rows:
            fixture["_pitchiq_code"] = code
        all_fixtures.extend(rows)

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
