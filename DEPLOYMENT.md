# Deployment Information

## Public URL

https://day14-agent-rla9.onrender.com

## Platform

Render Blueprint `day14-agent-stack`, deployed from commit `f870611`.

- Web service `day14-agent`: Free plan.
- Key Value `day14-redis`: Free plan.

Free-tier limitations: the web service spins down after inactivity, which can add a cold-start delay of 50 seconds or more. Free Key Value has persistence disabled, so Redis data (including rate-limit and budget counters) can be lost when it restarts.

## Live verification

- `GET /health`: HTTP 200, `{"status":"ok"}`.
- `GET /ready`: HTTP 200, `{"status":"ready"}` with Redis available.
- `POST /ask` with valid JSON but no API key: HTTP 401.
- Render reports the web service as Live and both services as Free.

Local Part 6 verification: the Docker image was 238 MB; `/ready` returned 503 without Redis, and `/ask` enforced API-key, rate-limit, and budget responses.

## Environment variables

Set these in the cloud provider's secret/environment settings, not in source control:

- `PORT`
- `ENVIRONMENT`
- `AGENT_API_KEY`
- `REDIS_URL`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD` or `MONTHLY_BUDGET_USD`

## Screenshots

No Render dashboard screenshot was captured.
