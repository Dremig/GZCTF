# KoH Game demo backend

Local-only trusted Game backend used to exercise team verification, reporter credentials,
snapshot reporting and score persistence.

The service reads the environment variables injected by GZCTF:

- `GZCTF_KOH_API_BASE`
- `GZCTF_KOH_REPORTER_TOKEN`
- `GZCTF_KOH_RESULT_TYPE`
- `GZCTF_KOH_SETTLEMENT`
- `GZCTF_KOH_DATA_DIR`

Each submission verifies the supplied participation token and increments that team's internal score
by `DEMO_POINTS_PER_SUBMIT` (default `10`). In Rank mode the internal score determines each team's
reported rank; in Score mode it is the reported score.

After at least one team is registered, a background thread simulates game progress every
`DEMO_AUTO_REPORT_SECONDS` seconds (default `60`) and reports automatically. Snapshot mode updates
`main`; RoundSum mode creates a new `round-N` settlement unit.

State and pending requests are stored in `state.json` under the mounted data directory.

The same image also works as a Classic hill: when no reporter token is injected, the page writes a
submitted control token directly to `/koh/king`.

The page exposes a token form, current scores and automatic reporting status.

```sh
docker build --platform linux/amd64 -t gzctf/koh-game-demo:local .
```

This image is for local integration testing only. It intentionally accepts any valid participation
token and does not implement an actual game.
