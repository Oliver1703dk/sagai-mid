# SAGAI-MID Benchmark Report

**Provider**: xai
**Model**: grok-4-1-fast-non-reasoning
**Runs per scenario**: 3
**Started**: 2026-02-10T12:45:41.040547+00:00
**Finished**: 2026-02-10T13:08:21.496286+00:00

## Table 1: Per-Scenario Correctness

| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |
|----------|----------|--------|---------|------------|------------|-------------|
| scenario_01_weather_version | DIRECT | 0.00 | 1.000 | 0.800 | 0.714 | 1.000 |
| scenario_01_weather_version | CODEGEN | 0.33 | 1.000 | 0.900 | 0.857 | 1.000 |
| scenario_02_sensor_analytics | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_02_sensor_analytics | CODEGEN | 0.67 | 1.000 | 0.933 | 1.000 | 1.000 |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.000 | 1.000 | 0.515 | 0.889 |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.000 | 1.000 | 0.479 | 0.833 |
| scenario_05_date_bridging | DIRECT | 0.00 | 1.000 | 0.500 | 0.333 | 1.000 |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.000 | 1.000 | 0.389 | 1.000 |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.000 | 1.000 | 0.552 | 1.000 |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.000 | 1.000 | 0.662 | 1.000 |
| scenario_07_metric_normalization | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_07_metric_normalization | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.000 | 1.000 | 0.889 | 1.000 |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_09_array_single | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_09_array_single | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_10_combined_complex | DIRECT | 0.00 | 1.000 | 0.889 | 0.675 | 0.833 |
| scenario_10_combined_complex | CODEGEN | 0.67 | 1.000 | 0.963 | 0.636 | 0.867 |
| **Mean** | **DIRECT** | **0.70** | **1.000** | **0.919** | **0.768** | **0.972** |
| **Mean** | **CODEGEN** | **0.87** | **1.000** | **0.980** | **0.802** | **0.970** |

## Table 2: Performance Metrics

| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) | Mean Tokens | Est. Cost ($) |
|----------|----------|--------------------|-------------------|-------------|---------------|
| scenario_01_weather_version | DIRECT | 11498 | 11976 | 6531 | 0.0018 |
| scenario_01_weather_version | CODEGEN | 12960 | 13183 | 6190 | 0.0018 |
| scenario_02_sensor_analytics | DIRECT | 7305 | 7919 | 5528 | 0.0014 |
| scenario_02_sensor_analytics | CODEGEN | 9176 | 9619 | 5431 | 0.0015 |
| scenario_03_stock_casing | DIRECT | 7069 | 7674 | 6071 | 0.0015 |
| scenario_03_stock_casing | CODEGEN | 9142 | 9378 | 5785 | 0.0015 |
| scenario_04_multi_sensor | DIRECT | 9457 | 10633 | 6932 | 0.0018 |
| scenario_04_multi_sensor | CODEGEN | 12135 | 13166 | 6380 | 0.0018 |
| scenario_05_date_bridging | DIRECT | 7905 | 8301 | 5476 | 0.0014 |
| scenario_05_date_bridging | CODEGEN | 9865 | 10397 | 5220 | 0.0014 |
| scenario_06_nested_to_flat | DIRECT | 11675 | 13389 | 7627 | 0.0020 |
| scenario_06_nested_to_flat | CODEGEN | 10892 | 12150 | 6477 | 0.0018 |
| scenario_07_metric_normalization | DIRECT | 7952 | 8258 | 5699 | 0.0014 |
| scenario_07_metric_normalization | CODEGEN | 9493 | 10812 | 5400 | 0.0014 |
| scenario_08_missing_fields | DIRECT | 8432 | 9747 | 5567 | 0.0014 |
| scenario_08_missing_fields | CODEGEN | 7783 | 8606 | 5025 | 0.0013 |
| scenario_09_array_single | DIRECT | 6414 | 6576 | 4987 | 0.0012 |
| scenario_09_array_single | CODEGEN | 8040 | 8973 | 5071 | 0.0013 |
| scenario_10_combined_complex | DIRECT | 13963 | 15217 | 8350 | 0.0022 |
| scenario_10_combined_complex | CODEGEN | 15567 | 17777 | 8023 | 0.0023 |
| **Mean** | **DIRECT** | **9167** | **9969** | **6277** | **0.0016** |
| **Mean** | **CODEGEN** | **10505** | **11406** | **5900** | **0.0016** |

## Table 3: Safeguard Impact

| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) | Delta | Ensemble % | Fallback % |
|----------|----------|----------------|-------------------|-------|------------|------------|
| scenario_01_weather_version | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 0% |
| scenario_01_weather_version | CODEGEN | 0.67 | 0.33 | -0.33 | 0% | 0% |
| scenario_02_sensor_analytics | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_02_sensor_analytics | CODEGEN | 0.33 | 0.67 | +0.33 | 0% | 0% |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_10_combined_complex | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 0% |
| scenario_10_combined_complex | CODEGEN | 1.00 | 0.67 | -0.33 | 0% | 0% |

## Table 4: Reliability

| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |
|----------|----------|------------|----------------------|--------|
| scenario_01_weather_version | DIRECT | 0.0000 | 512 | 0.00 |
| scenario_01_weather_version | CODEGEN | 0.0000 | 349 | 0.33 |
| scenario_02_sensor_analytics | DIRECT | 0.0000 | 668 | 1.00 |
| scenario_02_sensor_analytics | CODEGEN | 0.0000 | 606 | 0.67 |
| scenario_03_stock_casing | DIRECT | 0.0000 | 614 | 1.00 |
| scenario_03_stock_casing | CODEGEN | 0.0000 | 249 | 1.00 |
| scenario_04_multi_sensor | DIRECT | 0.0000 | 1300 | 1.00 |
| scenario_04_multi_sensor | CODEGEN | 0.0000 | 1708 | 1.00 |
| scenario_05_date_bridging | DIRECT | 0.0000 | 481 | 0.00 |
| scenario_05_date_bridging | CODEGEN | 0.0000 | 539 | 1.00 |
| scenario_06_nested_to_flat | DIRECT | 0.0000 | 2338 | 1.00 |
| scenario_06_nested_to_flat | CODEGEN | 0.0000 | 1281 | 1.00 |
| scenario_07_metric_normalization | DIRECT | 0.0000 | 311 | 1.00 |
| scenario_07_metric_normalization | CODEGEN | 0.0000 | 1340 | 1.00 |
| scenario_08_missing_fields | DIRECT | 0.0000 | 1385 | 1.00 |
| scenario_08_missing_fields | CODEGEN | 0.0000 | 848 | 1.00 |
| scenario_09_array_single | DIRECT | 0.0000 | 264 | 1.00 |
| scenario_09_array_single | CODEGEN | 0.0000 | 964 | 1.00 |
| scenario_10_combined_complex | DIRECT | 0.0000 | 1614 | 0.00 |
| scenario_10_combined_complex | CODEGEN | 0.0000 | 2241 | 0.67 |

## Summary

- **Total tokens consumed**: 720,992
- **Total estimated cost**: $0.1904
- **Scenarios evaluated**: 10
- **Total scenario-strategy-mode combinations**: 40
