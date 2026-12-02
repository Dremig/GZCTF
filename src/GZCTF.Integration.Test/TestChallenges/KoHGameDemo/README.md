# KoH Game demo backend

Local-only trusted Game backend used to exercise team verification, reporter credentials,
snapshot reporting and score persistence.

The service reads the environment variables injected by GZCTF:

- `GZCTF_KOH_API_BASE`
- `GZCTF_KOH_REPORTER_TOKEN`
- `GZCTF_KOH_RESULT_TYPE`
- `GZCTF_KOH_SETTLEMENT`
- `GZCTF_KOH_DATA_DIR`

Each submission verifies the supplied participation token, increments that team's score by
`DEMO_POINTS_PER_SUBMIT` (default `10`), and submits a complete `main` snapshot. State and pending
requests are stored in `state.json` under the mounted data directory.

Use Score + Snapshot when configuring the challenge. The page exposes a token form, current scores
and pending request status.

```sh
docker build --platform linux/amd64 -t gzctf/koh-game-demo:local .
```

This image is for local integration testing only. It intentionally accepts any valid participation
token and does not implement an actual game.
