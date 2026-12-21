# Brasileirão Live Analysis and Forecasting

A match-data replay engine for Série A analysis. Given score and schedule updates, it reconstructs the confirmed standings and a provisional live table, reports position changes, and calculates three-way probabilities for upcoming fixtures.

## Run the synthetic demo

```sh
docker build -t brasileirao-live-analysis .
docker run --rm --network none brasileirao-live-analysis
```

The sample contains fictional clubs and scores. The default cutoff shows an in-progress goal affecting the provisional table. Move the cutoff forward to see it overturned.

```sh
docker run --rm --network none brasileirao-live-analysis examples/match_updates.csv --as-of 2026-03-08T19:30:00Z
```

Each CSV row is a full match update with an explicit observation time. For a given cutoff, the latest observed version of each fixture determines its status and score. Only confirmed scores update the baseline Elo ratings. The starter applies points, wins, goal difference, and goals scored, with alphabetical ordering for unresolved ties.

## Next development milestone

Validate the full Série A tiebreak rules and backtest forecast calibration on historical seasons. Add a live source adapter once source access is confirmed, then use the remaining fixture list to estimate title and relegation probabilities.

## License

This project is available under the [MIT License](LICENSE).
