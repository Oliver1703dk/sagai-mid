# SAGAI-MID Benchmark Report

**Provider**: openai
**Model**: gpt-4o
**Runs per scenario**: 3
**Started**: 2026-02-11T07:04:39.150877+00:00
**Finished**: 2026-02-11T07:32:59.852000+00:00

## Table 1: Per-Scenario Correctness

| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |
|----------|----------|--------|---------|------------|------------|-------------|
| scenario_01_weather_version | DIRECT | 0.00 | 1.000 | 0.800 | 1.000 | 1.000 |
| scenario_01_weather_version | CODEGEN | 0.67 | 1.000 | 0.933 | 1.000 | 1.000 |
| scenario_02_sensor_analytics | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_02_sensor_analytics | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_05_date_bridging | DIRECT | 0.00 | 1.000 | 0.500 | 1.000 | 1.000 |
| scenario_05_date_bridging | CODEGEN | 0.67 | 1.000 | 0.833 | 1.000 | 1.000 |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_07_metric_normalization | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_07_metric_normalization | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.000 | 1.000 | 0.778 | 1.000 |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.000 | 1.000 | 0.778 | 1.000 |
| scenario_09_array_single | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_09_array_single | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_10_combined_complex | DIRECT | 0.00 | 1.000 | 0.889 | 0.909 | 1.000 |
| scenario_10_combined_complex | CODEGEN | 0.00 | 1.000 | 0.889 | 0.909 | 1.000 |
| **Mean** | **DIRECT** | **0.70** | **1.000** | **0.919** | **0.954** | **1.000** |
| **Mean** | **CODEGEN** | **0.83** | **1.000** | **0.966** | **0.954** | **1.000** |

## Table 2: Performance Metrics

| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) | Mean Tokens | Est. Cost ($) |
|----------|----------|--------------------|-------------------|-------------|---------------|
| scenario_01_weather_version | DIRECT | 16327 | 19528 | 5146 | 0.0195 |
| scenario_01_weather_version | CODEGEN | 20803 | 24895 | 7389 | 0.0300 |
| scenario_02_sensor_analytics | DIRECT | 13512 | 20855 | 4692 | 0.0172 |
| scenario_02_sensor_analytics | CODEGEN | 11859 | 14423 | 4460 | 0.0185 |
| scenario_03_stock_casing | DIRECT | 11615 | 13382 | 5370 | 0.0197 |
| scenario_03_stock_casing | CODEGEN | 12302 | 14048 | 5005 | 0.0206 |
| scenario_04_multi_sensor | DIRECT | 11693 | 12567 | 5573 | 0.0210 |
| scenario_04_multi_sensor | CODEGEN | 16246 | 17415 | 5292 | 0.0233 |
| scenario_05_date_bridging | DIRECT | 9837 | 11503 | 4106 | 0.0152 |
| scenario_05_date_bridging | CODEGEN | 13395 | 15736 | 4133 | 0.0174 |
| scenario_06_nested_to_flat | DIRECT | 10575 | 11362 | 5646 | 0.0206 |
| scenario_06_nested_to_flat | CODEGEN | 16488 | 19214 | 5437 | 0.0230 |
| scenario_07_metric_normalization | DIRECT | 8093 | 8500 | 4762 | 0.0171 |
| scenario_07_metric_normalization | CODEGEN | 10317 | 12430 | 4509 | 0.0182 |
| scenario_08_missing_fields | DIRECT | 9624 | 10600 | 5023 | 0.0182 |
| scenario_08_missing_fields | CODEGEN | 21119 | 27478 | 4528 | 0.0182 |
| scenario_09_array_single | DIRECT | 7709 | 8644 | 3925 | 0.0132 |
| scenario_09_array_single | CODEGEN | 11265 | 12954 | 4056 | 0.0159 |
| scenario_10_combined_complex | DIRECT | 18657 | 23171 | 7592 | 0.0293 |
| scenario_10_combined_complex | CODEGEN | 27105 | 28124 | 7058 | 0.0322 |
| **Mean** | **DIRECT** | **11764** | **14011** | **5184** | **0.0191** |
| **Mean** | **CODEGEN** | **16090** | **18672** | **5187** | **0.0217** |

## Table 3: Safeguard Impact

| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) | Delta | Ensemble % | Fallback % |
|----------|----------|----------------|-------------------|-------|------------|------------|
| scenario_01_weather_version | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 0% |
| scenario_01_weather_version | CODEGEN | 0.00 | 0.67 | +0.67 | 33% | 0% |
| scenario_02_sensor_analytics | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_02_sensor_analytics | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | CODEGEN | 1.00 | 0.67 | -0.33 | 0% | 0% |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_10_combined_complex | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 0% |
| scenario_10_combined_complex | CODEGEN | 0.33 | 0.00 | -0.33 | 0% | 0% |

## Table 4: Reliability

| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |
|----------|----------|------------|----------------------|--------|
| scenario_01_weather_version | DIRECT | 0.0000 | 3246 | 0.00 |
| scenario_01_weather_version | CODEGEN | 0.0000 | 4149 | 0.67 |
| scenario_02_sensor_analytics | DIRECT | 0.0000 | 7454 | 1.00 |
| scenario_02_sensor_analytics | CODEGEN | 0.0000 | 2600 | 1.00 |
| scenario_03_stock_casing | DIRECT | 0.0000 | 1833 | 1.00 |
| scenario_03_stock_casing | CODEGEN | 0.0000 | 1770 | 1.00 |
| scenario_04_multi_sensor | DIRECT | 0.0000 | 902 | 1.00 |
| scenario_04_multi_sensor | CODEGEN | 0.0000 | 1541 | 1.00 |
| scenario_05_date_bridging | DIRECT | 0.0000 | 1691 | 0.00 |
| scenario_05_date_bridging | CODEGEN | 0.0000 | 2483 | 0.67 |
| scenario_06_nested_to_flat | DIRECT | 0.0000 | 813 | 1.00 |
| scenario_06_nested_to_flat | CODEGEN | 0.0000 | 3010 | 1.00 |
| scenario_07_metric_normalization | DIRECT | 0.0000 | 472 | 1.00 |
| scenario_07_metric_normalization | CODEGEN | 0.0000 | 2153 | 1.00 |
| scenario_08_missing_fields | DIRECT | 0.0000 | 1124 | 1.00 |
| scenario_08_missing_fields | CODEGEN | 0.0000 | 8836 | 1.00 |
| scenario_09_array_single | DIRECT | 0.0000 | 950 | 1.00 |
| scenario_09_array_single | CODEGEN | 0.0000 | 2284 | 1.00 |
| scenario_10_combined_complex | DIRECT | 0.0000 | 4581 | 0.00 |
| scenario_10_combined_complex | CODEGEN | 0.0000 | 1194 | 0.00 |

## Summary

- **Total tokens consumed**: 615,196
- **Total estimated cost**: $2.4261
- **Scenarios evaluated**: 10
- **Total scenario-strategy-mode combinations**: 40
