# Benchmark & Observability Report — Day 14

**Họ tên:** Chưa cung cấp

**Ngày chạy:** 2026-11-26

**Môi trường:** Windows 11, Docker Desktop Linux engine; Python 3.11.9, Docker Compose v5.5.1

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | ≤ 500 ms | Giới hạn tail latency thực dụng cho tương tác; p95 dễ phản ánh trải nghiệm phần lớn người dùng hơn average. |
| Error rate `/ask` | ≤ 2% | Cho phép một lượng nhỏ lỗi upstream tạm thời nhưng vẫn đặt error budget rõ ràng. |
| Accuracy trên golden dataset | ≥ 85% | Ngưỡng quality gate của CI; bản sửa KB cuối đạt 100%. |

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---:|---:|---:|---:|---:|---:|---|
| 1 | 4.12 | 206.7 | 260.9 | 1709.0 | 0.00% | PASS |
| 10 | 31.09 | 203.2 | 1652.5 | 1728.4 | 0.00% | FAIL (p95) |
| 50 | 71.23 | 295.1 | 1264.2 | 1946.4 | 0.00% | FAIL (p95) |
| 100 | 40.08 | 921.4 | 5271.8 | 5684.9 | 0.00% | FAIL (p95) |

**Nhận xét:** Throughput tăng tới concurrency 50 nhưng giảm ở 100; trên máy local, CPU/scheduling và tail requests làm hàng đợi/latency tăng. Tăng concurrency không đảm bảo throughput tăng tuyến tính.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---:|---:|---:|---:|
| 0 | 234.8 | 319.6 | 329.0 |
| 0.03 (mặc định) | 260.9 | 297.5 | 1698.9 |
| 0.1 | 363.7 | 1728.1 | 1795.4 |

**Nhận xét:** p99 nhạy với một nhóm request chậm nhỏ; khi tỷ lệ request chậm tăng đủ lớn, p95 cũng vượt SLO. Average gộp mọi request nên có thể che trải nghiệm xấu ở tail; nên đặt SLO theo p95/p99 cùng error rate.

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---:|---:|---:|
| Accuracy | 4.3% (1/23) | 91.3% (21/23) | 100% (23/23) |
| Avg tokens / câu | 57.0 | 109.1 | 113.7 |
| Tổng cost (USD) | 0.000403 | 0.000762 | 0.000790 |
| Cost / câu đúng (USD) | 0.00040275 | 0.00003627 | 0.00003436 |
| Quality gate | PASS* | PASS* | PASS |

`*` Initial measurements used `--min-accuracy 0` so reports were saved even when below the normal gate. Final run used `--min-accuracy 1.0` and the initial v2 report as baseline.

**Những câu v2 trả lời sai ban đầu và cách sửa:**

| ID | Keyword bị thiếu | Sửa trong knowledge base |
|---|---|---|
| `security-02` | token, hết hạn, chữ ký | Added JWT explanation describing signed tokens and expiry. |
| `scaling-03` | cpu, memory, custom metrics | Added Kubernetes HPA document covering CPU, memory, and custom metrics. |

**Trade-off:** v2 dùng retrieval nên tăng token và cost tổng so với v1 nhưng accuracy tăng từ 1/23 lên 21/23. Sau khi bổ sung hai KB entries, v2 đạt 23/23; cost trên mỗi câu đúng giảm rõ so với v1 do nhiều câu hơn đúng.

**Quality gate CI:** [`.github/workflows/eval.yml`](.github/workflows/eval.yml) chạy agent v2 trong PR và dùng exit code của `run_eval.py --min-accuracy 0.85`; non-zero exit code sẽ fail workflow.

## 4. Observability stack (production)

Stack Docker Compose chạy local với agent, Nginx, Prometheus, Grafana, Jaeger và Locust. Sau benchmark scaling với mock mặc định, chạy thêm Locust 4 phút với `MOCK_ERROR_RATE=0.1`, `MOCK_SLOW_RATE=0.25` để kiểm tra alert. Trong lượt này, Grafana hiển thị error rate 9.67%, p95 1.89 giây và một agent healthy; các giá trị đã vượt ngưỡng alert tương ứng.

| Bằng chứng | File |
|---|---|
| Grafana dashboard | [`screenshots/grafana-agent-dashboard.png`](screenshots/grafana-agent-dashboard.png) |
| Jaeger trace lỗi | [`screenshots/jaeger-error-trace.png`](screenshots/jaeger-error-trace.png) |
| Jaeger trace chậm | [`screenshots/jaeger-slow-trace.png`](screenshots/jaeger-slow-trace.png) |
| Prometheus: hai SLO alert cùng firing | [`screenshots/prometheus-alert-firing.png`](screenshots/prometheus-alert-firing.png) |

Hai alert SLO đã firing cùng lúc; `LLMCostBurnRateHigh` cũng firing trong cùng khoảng thời gian.

| Alert | Điều kiện / `for` | Bắt đầu pending | Thời gian từ lúc tải bắt đầu đến firing |
|---|---|---|---:|
| `AgentHighErrorRate` | Error rate > 5% / 1 phút | 08:55:57 UTC | khoảng 65 giây |
| `AgentHighLatencyP95` | p95 > 1 giây / 2 phút | 08:56:02 UTC | khoảng 130 giây |

Locust bắt đầu lúc 08:55:51.963 UTC. Thời gian firing được tính từ lúc Prometheus bắt đầu pending cộng với thời gian `for` trong rule; ảnh Prometheus ghi lại cả hai alert ở trạng thái firing.

Trace lỗi `d94eb61db619a8b1e5e297c070520d6a` (Jaeger duration 865 ms, HTTP 503) và trace chậm `831cd022125d2a831330f907297d40e1` (duration 1.7 giây, HTTP 200) khớp trực tiếp với JSON logs:

```json
{"ts":"2026-11-26T08:59:50.480011+00:00","level":"INFO","service":"observable-agent","instance":"a9027591d601","event":"llm_error","trace_id":"d94eb61db619a8b1e5e297c070520d6a","span_id":"2aee979917909056","request_id":"ac53f314e79c","error":"Upstream LLM error: 503 Service Unavailable (mock)"}
{"ts":"2026-11-26T08:59:50.480753+00:00","level":"INFO","service":"observable-agent","instance":"a9027591d601","event":"http_request","trace_id":"d94eb61db619a8b1e5e297c070520d6a","span_id":"2aee979917909056","request_id":"ac53f314e79c","method":"POST","route":"/ask","status":503,"ms":864.2}
{"ts":"2026-11-26T08:59:53.137353+00:00","level":"INFO","service":"observable-agent","instance":"a9027591d601","event":"llm_call","trace_id":"831cd022125d2a831330f907297d40e1","span_id":"8d7239cc905c180d","request_id":"a2a6016c6927","model":"mock-llm-small","agent_version":"v2","input_tokens":37,"output_tokens":20,"cost_usd":1.8e-05,"llm_ms":1676.2}
{"ts":"2026-11-26T08:59:53.137732+00:00","level":"INFO","service":"observable-agent","instance":"a9027591d601","event":"http_request","trace_id":"831cd022125d2a831330f907297d40e1","span_id":"8d7239cc905c180d","request_id":"a2a6016c6927","method":"POST","route":"/ask","status":200,"ms":1702.8}
```

Lần build ban đầu gặp Docker Hub HTTP 429; đã dùng public ECR mirror cho Python base image và sửa Python user-site path trong production Dockerfile để agent khởi động healthy. Đây không còn là blocker cho observability stack.

## 5. Benchmark scaling (production, Locust)

Locust chạy headless 2 phút với 100 users và spawn rate 10, qua Nginx. Trước mỗi lượt đã đặt đúng số replica agent; dùng `run --no-deps` để Compose không tự bật lại số replica mặc định. Bảng dưới lấy từ CSV summary (`/ask`):

| Agent replicas | Requests | Failures | RPS | Avg (ms) | p95 (ms) | p99 (ms) | Error rate | p95 SLO |
|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 1 | 6,877 | 74 | 57.81 | 294.7 | 720 | 1,700 | 1.08% | FAIL |
| 3 | 7,099 | 66 | 59.67 | 244.4 | 270 | 1,700 | 0.93% | PASS |

CSV: [`scale_1_stats.csv`](06-lab-complete/benchmark-observability/production/benchmark-results/scale_1_stats.csv) và [`scale_3_stats.csv`](06-lab-complete/benchmark-observability/production/benchmark-results/scale_3_stats.csv). Cả hai lượt ghi nhận HTTP 503 từ fault injection `MOCK_ERROR_RATE=0.01`; Locust trả exit code 1 vì có request lỗi, không phải vì không sinh được kết quả. Tỷ lệ lỗi đo được vẫn dưới error-rate SLO 2%.

Trong lượt ngắn này, scale từ 1 lên 3 tăng `/ask` throughput khoảng 3.2%, giảm average response time khoảng 17% và đưa p95 xuống dưới SLO 500 ms. Đây chỉ là một lần đo mỗi cấu hình trên máy local; chênh lệch nhỏ về throughput chưa đủ để kết luận scaling cải thiện throughput ổn định. p99 vẫn cao do mock slow-request injection.

## 6. Kết luận

1. p95/p99 cần xem cùng average: tail requests có thể làm trải nghiệm xấu dù average có vẻ ổn.
2. Tăng concurrency có thể tăng throughput tới một điểm; ở mức tải cao, latency/throughput phụ thuộc tài nguyên và nút thắt downstream.
3. Quality gate trên golden dataset bắt được regression chất lượng mà metrics hạ tầng không phát hiện.
4. Benchmark Locust cho thấy ba replica cải thiện p95 trong lần đo này, nhưng chưa chứng minh throughput scale tuyến tính.
5. Fault injection xác nhận dashboard, tracing và các alert error-rate/latency phản ứng như cấu hình.

Trong production thật, cần thêm alert cho dependency/Redis, saturation, queueing, và chất lượng trả lời.
