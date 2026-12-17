"""Replay match updates and report Série A standings and pre-match forecasts."""

import argparse
import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

COLUMNS = ("match_id", "kickoff", "home", "away", "observed_at", "status", "home_goals", "away_goals")
HOME_ADVANTAGE = 65
START_RATING = 1500


@dataclass(frozen=True)
class Match:
    match_id: str
    kickoff: datetime
    home: str
    away: str
    observed_at: datetime
    status: str
    home_goals: int | None
    away_goals: int | None


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    if parsed.utcoffset() is None:
        raise ValueError(f"Explicit time zone required for {value!r}")
    return parsed


def read_matches(path, as_of):
    latest = {}
    seen = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if not set(COLUMNS).issubset(reader.fieldnames or ()):
            raise ValueError(f"Expected CSV columns: {', '.join(COLUMNS)}")
        for row in reader:
            match_id, kickoff, home, away, observed_at, status, home_goals, away_goals = (
                (row[column] or "").strip() for column in COLUMNS
            )
            observed = timestamp(observed_at)
            if observed > as_of:
                continue
            start = timestamp(kickoff)
            if not all((match_id, home, away)) or home == away:
                raise ValueError(f"Line {reader.line_num}: invalid match or teams")
            if status in {"live", "final"}:
                score = int(home_goals), int(away_goals)
                if min(score) < 0 or observed < start:
                    raise ValueError(f"Line {reader.line_num}: invalid score or observation time")
            elif status in {"scheduled", "postponed"} and not (home_goals or away_goals):
                score = None, None
            else:
                raise ValueError(f"Line {reader.line_num}: invalid status or unexpected score")
            match = Match(match_id, start, home, away, observed, status, *score)
            previous = seen.setdefault((match_id, observed), match)
            if previous != match:
                raise ValueError(f"Line {reader.line_num}: conflicting updates for {match_id}")
            if match_id not in latest or latest[match_id].observed_at < observed:
                latest[match_id] = match
    return sorted(latest.values(), key=lambda match: (match.kickoff, match.match_id))


def standings(matches, teams, statuses):
    rows = {
        team: {"club": team, "played": 0, "points": 0, "wins": 0, "goals_for": 0, "goals_against": 0}
        for team in teams
    }
    for match in matches:
        if match.status not in statuses:
            continue
        home, away = rows[match.home], rows[match.away]
        home["played"] += 1
        away["played"] += 1
        home["goals_for"] += match.home_goals
        home["goals_against"] += match.away_goals
        away["goals_for"] += match.away_goals
        away["goals_against"] += match.home_goals
        if match.home_goals == match.away_goals:
            home["points"] += 1
            away["points"] += 1
        else:
            winner = home if match.home_goals > match.away_goals else away
            winner["wins"] += 1
            winner["points"] += 3
    for row in rows.values():
        row["goal_difference"] = row["goals_for"] - row["goals_against"]
    return sorted(
        rows.values(),
        key=lambda row: (-row["points"], -row["wins"], -row["goal_difference"], -row["goals_for"], row["club"]),
    )


def probabilities(home_rating, away_rating):
    # Extend the Elo win ratio with a draw weight that rises for even matchups.
    ratio = 10 ** ((home_rating + HOME_ADVANTAGE - away_rating) / 400)
    draw_weight = 0.65 * ratio ** 0.5
    total = ratio + draw_weight + 1
    return ratio / total, draw_weight / total, 1 / total


def forecasts(matches, as_of):
    rating = defaultdict(lambda: START_RATING)
    for match in matches:
        if match.status != "final":
            continue
        win, draw, _ = probabilities(rating[match.home], rating[match.away])
        actual = 1 if match.home_goals > match.away_goals else 0
        if match.home_goals == match.away_goals:
            actual = 0.5
        adjustment = 24 * (actual - (win + draw / 2))
        rating[match.home] += adjustment
        rating[match.away] -= adjustment

    output = []
    for match in matches:
        if match.status != "scheduled" or match.kickoff <= as_of:
            continue
        home_rating, away_rating = rating[match.home], rating[match.away]
        win, draw, loss = probabilities(home_rating, away_rating)
        output.append({
            "match_id": match.match_id,
            "home": match.home,
            "away": match.away,
            "kickoff": match.kickoff.isoformat(),
            "ratings": {"home": round(home_rating, 1), "away": round(away_rating, 1)},
            "probabilities": {"home_win": round(win, 4), "draw": round(draw, 4), "away_win": round(loss, 4)},
        })
    return output


def report(path, as_of):
    matches = read_matches(path, as_of)
    teams = {team for match in matches for team in (match.home, match.away)}
    confirmed = standings(matches, teams, {"final"})
    provisional = standings(matches, teams, {"live", "final"})
    confirmed_positions = {row["club"]: position for position, row in enumerate(confirmed, start=1)}
    return {
        "as_of": as_of.isoformat(),
        "confirmed_table": confirmed,
        "provisional_table": provisional,
        "live_position_changes": [
            {"club": row["club"], "from": confirmed_positions[row["club"]], "to": position}
            for position, row in enumerate(provisional, start=1)
            if confirmed_positions[row["club"]] != position
        ],
        "pre_match_forecasts": forecasts(matches, as_of),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("updates", type=Path)
    parser.add_argument("--as-of", required=True, help="ISO 8601 observation cutoff with a time zone")
    args = parser.parse_args()
    try:
        result = report(args.updates, timestamp(args.as_of))
    except (OSError, ValueError, csv.Error) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
