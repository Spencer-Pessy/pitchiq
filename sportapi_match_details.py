"""Build a small, private-key-backed cache of completed match events and stats.

Only completed club fixtures already present in data.json are considered. The
provider fixture is matched conservatively by UTC date, home/away team names,
competition, and kickoff time. Unmatched or ambiguous fixtures are skipped.
"""
import json
import os
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

from pitchiq_data import normalize_team_name
from sportapi_smoke_test import request_json

STAT_FIELDS = (
    "shots", "shots_on_target", "fouls", "total_passes", "pass_accuracy",
    "tackles", "saves", "yellow_cards", "red_cards", "corners", "offsides",
)
MAX_FIXTURES_PER_RUN = 6
CACHE_RETENTION_DAYS = 30
RETRY_AFTER_HOURS = 24


def _parse_utc(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        return None
    return parsed.astimezone(timezone.utc)


def _valid_completed_matches(data):
    rows = data.get("matches") if isinstance(data, dict) else None
    if not isinstance(rows, list):
        raise ValueError("data.json must contain a matches list")
    result = []
    for row in rows:
        if not isinstance(row, dict) or str(row.get("status", "")).upper() != "FINISHED":
            continue
        if row.get("id") is None or not isinstance(row.get("h"), str) or not isinstance(row.get("a"), str):
            continue
        kickoff = _parse_utc(row.get("utc"))
        if kickoff is None:
            continue
        result.append((kickoff, row))
    return sorted(result, key=lambda item: item[0])


def _provider_match(target, rows):
    target_home = normalize_team_name(target.get("h"))
    target_away = normalize_team_name(target.get("a"))
    target_comp = normalize_team_name(target.get("comp"))
    target_kickoff = _parse_utc(target.get("utc"))
    if not target_home or not target_away or target_kickoff is None:
        return None

    candidates = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("id"), int):
            continue
        home = normalize_team_name(row.get("home_team"))
        away = normalize_team_name(row.get("away_team"))
        kickoff = _parse_utc(row.get("kickoff_utc"))
        if home != target_home or away != target_away or kickoff is None:
            continue
        if kickoff.date() != target_kickoff.date():
            continue
        difference = abs((kickoff - target_kickoff).total_seconds())
        if difference > 12 * 3600:
            continue
        competition = normalize_team_name(row.get("league_name"))
        comp_penalty = 0 if target_comp and competition == target_comp else 1
        candidates.append((comp_penalty, difference, row))

    if not candidates:
        return None
    candidates.sort(key=lambda item: (item[0], item[1]))
    if len(candidates) > 1 and candidates[0][:2] == candidates[1][:2]:
        return None
    return candidates[0][2]


def _normalize_events(payload, final_score):
    rows = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(rows, list):
        return False, []
    events = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        event_type = row.get("event_type")
        side = row.get("team_side")
        if not isinstance(event_type, str) or side not in ("home", "away"):
            continue
        player = row.get("player_name")
        minute = row.get("minute")
        extra = row.get("extra_info")
        events.append({
            "type": event_type.strip().lower(),
            "side": side,
            "player": player.strip() if isinstance(player, str) else None,
            "minute": str(minute).strip() if minute is not None else None,
            "info": extra.strip() if isinstance(extra, str) else None,
        })
    # An empty event list is meaningful for a verified 0-0; otherwise it may
    # mean the provider has no event coverage for that fixture.
    available = bool(events) or final_score == [0, 0]
    return available, events


def _normalize_stats(payload):
    if not isinstance(payload, dict) or payload.get("available") is not True:
        return False, None
    data = payload.get("data")
    if not isinstance(data, dict):
        return False, None
    result = {}
    for side in ("home", "away"):
        source = data.get(side)
        if not isinstance(source, dict):
            return False, None
        values = {}
        for key in STAT_FIELDS:
            value = source.get(key)
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)) and value >= 0:
                values[key] = value
        result[side] = values
    if not any(result.values()):
        return False, None
    return True, result


def build_match_details(data, previous, fetch_json, now=None,
                        max_fixtures=MAX_FIXTURES_PER_RUN, sleep_fn=time.sleep):
    """Return an updated cache and a diagnostic summary; fetch_json(path)->JSON."""
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    now = now.astimezone(timezone.utc)
    previous = previous if isinstance(previous, dict) else {}
    old_matches = previous.get("matches", {})
    if not isinstance(old_matches, dict):
        old_matches = {}

    cutoff = now - timedelta(days=CACHE_RETENTION_DAYS)
    cache = {}
    for key, value in old_matches.items():
        if not isinstance(value, dict):
            continue
        checked = _parse_utc(value.get("checked_at"))
        if checked is not None and checked >= cutoff:
            cache[str(key)] = value

    candidates = []
    for kickoff, match in _valid_completed_matches(data):
        key = str(match["id"])
        existing = cache.get(key)
        checked = _parse_utc(existing.get("checked_at")) if existing else None
        if checked is not None and now - checked < timedelta(hours=RETRY_AFTER_HOURS):
            continue
        candidates.append((kickoff, match))

    dates = sorted({kickoff.date().isoformat() for kickoff, _ in candidates})
    provider_rows = {}
    date_failures = []
    for date_text in dates:
        try:
            payload = fetch_json(f"/fixtures/date/{date_text}")
            rows = payload.get("data") if isinstance(payload, dict) else None
            if not isinstance(rows, list):
                raise ValueError("date response did not contain a data list")
            provider_rows[date_text] = rows
        except Exception as error:
            date_failures.append({"date": date_text, "error": str(error)})

    fetched = 0
    unmatched = []
    for kickoff, match in candidates:
        if fetched >= max_fixtures:
            break
        date_text = kickoff.date().isoformat()
        if date_text not in provider_rows:
            continue
        provider_fixture = _provider_match(match, provider_rows[date_text])
        if provider_fixture is None:
            unmatched.append(str(match["id"]))
            continue

        provider_id = provider_fixture["id"]
        # Pace detail calls to avoid bursts against the provider's free tier.
        try:
            sleep_fn(1)
            events_payload = fetch_json(f"/fixtures/{provider_id}/events")
            events_available, events = _normalize_events(events_payload, match.get("score"))
        except Exception:
            events_available, events = False, []
        try:
            sleep_fn(1)
            stats_payload = fetch_json(f"/fixtures/{provider_id}/stats")
            stats_available, stats = _normalize_stats(stats_payload)
        except Exception:
            stats_available, stats = False, None

        cache[str(match["id"])] = {
            "provider": "SportAPI",
            "provider_fixture_id": provider_id,
            "checked_at": now.isoformat(),
            "events_available": events_available,
            "events": events,
            "stats_available": stats_available,
            "stats": stats,
        }
        fetched += 1

    cache_changed = cache != old_matches
    report_updated = now.isoformat() if cache_changed else previous.get("updated") or now.isoformat()
    return {
        "provider": "SportAPI",
        "updated": report_updated,
        "matches": cache,
    }, {
        "completed_candidates": len(candidates),
        "details_fetched": fetched,
        "unmatched_fixture_ids": unmatched,
        "date_lookup_failures": date_failures,
    }


def write_match_details(report, path="details.json"):
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8",
                                     dir=destination.parent, delete=False) as handle:
        json.dump(report, handle, ensure_ascii=False)
        temporary = handle.name
    os.replace(temporary, destination)


def run(api_key, data_path="data.json", details_path="details.json"):
    if not isinstance(api_key, str) or not api_key.strip():
        raise RuntimeError("SPORTAPI_KEY is missing; add it as a repository Actions secret")
    with open(data_path, encoding="utf-8") as handle:
        data = json.load(handle)
    try:
        with open(details_path, encoding="utf-8") as handle:
            previous = json.load(handle)
    except FileNotFoundError:
        previous = {}

    report, summary = build_match_details(
        data, previous, lambda path: request_json(path, api_key)[0]
    )
    write_match_details(report, details_path)
    return summary


if __name__ == "__main__":
    summary = run(os.environ.get("SPORTAPI_KEY"))
    print(json.dumps(summary, indent=2))
    print("Match details cache updated; provider credentials were not written.")
