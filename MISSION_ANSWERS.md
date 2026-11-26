# Day 14 Lab — Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns in the basic agent

1. API and database credentials are hardcoded in `01-localhost-vs-production/develop/app.py`; a real secret would be exposed by committing the file.
2. `DEBUG=True` and `MAX_TOKENS` are constants rather than environment-backed configuration.
3. `print()` is used for logs, and the API key is printed directly.
4. There is no health/readiness endpoint.
5. The server binds to `localhost`, fixes the port at `8000`, and enables reload mode, so it is not configured for a production container.

The production-oriented version reads configuration from environment variables, emits structured logs, binds to `0.0.0.0`, uses `PORT`, exposes `/health`, `/ready`, and `/metrics`, and has a lifespan shutdown hook.

### Exercise 1.2–1.3: Run and compare

- Basic agent: `POST /ask?question=Hello` returned HTTP 200.
- Production-oriented agent: `/health` returned HTTP 200; a JSON `POST /ask` returned HTTP 200.
- Rotate a key by replacing the configured environment variable, deploying/restarting the service, and revoking the old value. Never log or commit either key.

| Feature | Basic | Production-oriented | Why it matters |
|---|---|---|---|
| Configuration | Hardcoded values | Environment variables | Same image can be promoted across environments without embedding secrets. |
| Health | No health route | `/health` and `/ready` | Orchestrators can distinguish a live process from one ready for traffic. |
| Logging | Debug `print()` including key | Structured logs without credentials | Logs can be queried safely by aggregators. |
| Shutdown | No graceful lifecycle | Lifespan hook and Uvicorn handling | In-flight work and connections can finish before exit. |
| Network/port | `localhost:8000` | `0.0.0.0:$PORT` | Container traffic and platform-assigned ports work. |

## Part 2: Docker

### Exercise 2.1: Dockerfile questions

1. Base image: `python:3.11`.
2. Working directory: `/app`.
3. Copying `requirements.txt` before application code preserves the dependency-install layer when only source files change.
4. `CMD` supplies the default command/arguments and can be overridden at runtime; `ENTRYPOINT` defines the executable that remains the container's primary command.

### Exercises 2.2–2.4: Build results

Measured with Docker on this machine:

- Develop image: **1.67 GB**
- Multi-stage advanced image: **240 MB**
- Advanced image reduction: approximately **85.6%** relative to the develop image.

The advanced Compose stack started agent, Redis, Qdrant, and Nginx. Health and an agent request through Nginx both returned HTTP 200. Redis/Qdrant health checks reported healthy.

## Part 3: Cloud Deployment

- Public URL: https://day14-agent-rla9.onrender.com (Render Free plan).
- Render Blueprint `day14-agent-stack` created a Free Docker web service and Free Key Value service. `/health` and `/ready` returned HTTP 200; a valid `POST /ask` without an API key returned HTTP 401. The free web service can spin down after inactivity, and free Redis data is not persistent. Railway config selects the Dockerfile builder and `/health` health check.
- Cloud Run pipeline summary: Cloud Build installs dependencies and runs pytest, builds an image tagged with the commit SHA and `latest`, pushes both tags, then deploys the SHA-tagged image to Cloud Run in `asia-southeast1`. The service manifest configures public ingress, concurrency, scaling limits, resource limits, environment/secrets, liveness, and startup probes.

## Part 4: API Security

### Exercise 4.1

- The develop example verifies `X-API-Key` through a FastAPI dependency.
- Missing key returned HTTP 401; a correct `secret-key-123` returned HTTP 200. The example returns 403 for a supplied but incorrect key.
- Rotate by setting a new environment value, redeploying, and revoking the previous key.

### Exercises 4.2–4.4

- JWT flow: `POST /auth/token` with the lab account (`student` / `demo123`) returns a bearer token; `/ask` validates the signature/expiry and derives the role. The token is intentionally not included here.
- The example uses an in-memory sliding-window limiter: 10 requests/minute for the student role and 100/minute for the admin role. Test result: 10 authorized calls succeeded and the 11th returned HTTP 429.
- The Part 4 cost-guard example tracks usage and blocks at the configured daily budget. A production budget check should use an atomic Redis operation and a date/month-scoped key so the state is shared across workers and resets at the intended period. Part 6 implements Redis-backed cost tracking.

## Part 5: Scaling & Reliability

- `/health` is a liveness check: it should report that the process is running. `/ready` checks dependencies such as Redis and returns 503 if the instance should not receive traffic.
- Stateless scaling test: three agent instances served the five requests. The same session history remained available through Redis and contained 10 messages (five user + five assistant).
- Graceful shutdown: an in-flight request during Docker container stop returned HTTP 200. The Part 6 checker also measured Docker stop at exit code 0 in 1.0 second.

## Part 6: Final Project

- `check_production_ready.py` completed in a temporary Linux/POSIX container with Docker Desktop access: **PASS 12/12 criteria, 43/43 checks**. The production image was **238 MB**.
- Direct SIGTERM check passed with an in-flight request; it returned HTTP 200. Docker stop also passed with exit code 0 in 0.7 seconds.
- No additional WSL distribution was installed; the Linux checker environment was temporary.

## Part 7: Benchmark & Observability

See [`BENCHMARK_REPORT.md`](BENCHMARK_REPORT.md). The measured load/eval JSON files are in [`reports/`](reports/); final eval reached 23/23 with no regression. Production Locust runs generated one- and three-replica CSVs in `06-lab-complete/benchmark-observability/production/benchmark-results/`; the measured `/ask` p95 was 720 ms and 270 ms, respectively. Mock-injected HTTP 503s made Locust return exit code 1, while both runs still saved their CSV results. CP8 evidence is in [`screenshots/`](screenshots/): Grafana dashboard, slow/error Jaeger traces, matching JSON logs by `trace_id`, and a Prometheus screenshot with two SLO alerts firing together.

## AI log

- Used Copilot to implement the Part 6 skeleton TODOs, add the Part 7 question-length histogram and eval knowledge-base entries, and create the CI quality-gate workflow.
- Validation performed: Part 6 checker, in-flight Docker shutdown test, Parts 1/2/4/5 endpoint tests, Part 7 load/eval/scale reports, Prometheus alert firing, Grafana dashboard, and Jaeger trace/log correlation.
- Reviewed the reported results against actual command output and saved JSON/CSV. Render Free deployment is live at the URL listed in Part 3; `/health` and `/ready` were verified.
