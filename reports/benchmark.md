# Benchmark de latence — german-credit, modèle v15

1000 appels par backend, après 10 appels de chauffe · x86_64 · Python 3.12.15

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 10.920 | 26.557 | 32.356 |
| onnx_python | 0.143 | 0.271 | 0.417 |
| onnx_batch_100 | 0.519 | 0.807 | 1.001 |

Accélération ONNX vs scikit-learn (P50, 1 ligne) : x76.3
