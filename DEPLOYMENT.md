# Deployment Information

## Public URL

Not deployed yet. Render is selected and authenticated, but the service has not been created; no public URL is claimed.

## Platform

Render (deployment pending).

## Local verification

Part 6 was built and run locally in Docker. The image was 238 MB; `/health` returned HTTP 200, `/ready` returned 200 with Redis and 503 without Redis, and `/ask` enforced API key, rate-limit, and budget responses.

## Environment variables

Set these in the cloud provider's secret/environment settings, not in source control:

- `PORT`
- `ENVIRONMENT`
- `AGENT_API_KEY`
- `REDIS_URL`
- `RATE_LIMIT_PER_MINUTE`
- `DAILY_BUDGET_USD` or `MONTHLY_BUDGET_USD`

## Screenshots

Not available until the service is deployed.
