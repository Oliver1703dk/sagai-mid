# SAGAI-MID Benchmark Report

**Provider**: openai
**Model**: gpt-5.2
**Runs per scenario**: 3
**Started**: 2026-02-10T12:45:20.200944+00:00
**Finished**: 2026-02-10T13:49:24.558532+00:00

## Table 1: Per-Scenario Correctness

| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |
|----------|----------|--------|---------|------------|------------|-------------|
| scenario_01_weather_version | DIRECT | 1.00 | 1.000 | 1.000 | 0.670 | 1.000 |
| scenario_01_weather_version | CODEGEN | 1.00 | 1.000 | 1.000 | 0.585 | 1.000 |
| scenario_02_sensor_analytics | DIRECT | 0.33 | 1.000 | 0.867 | 0.778 | 1.000 |
| scenario_02_sensor_analytics | CODEGEN | 0.33 | 1.000 | 0.867 | 1.000 | 1.000 |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.000 | 1.000 | 0.462 | 1.000 |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.000 | 1.000 | 0.462 | 1.000 |
| scenario_05_date_bridging | DIRECT | 1.00 | 1.000 | 1.000 | 0.778 | 1.000 |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.000 | 1.000 | 0.333 | 1.000 |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.000 | 1.000 | 0.433 | 0.889 |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.000 | 1.000 | 0.696 | 1.000 |
| scenario_07_metric_normalization | DIRECT | 0.00 | 1.000 | 0.800 | 0.833 | 1.000 |
| scenario_07_metric_normalization | CODEGEN | 0.33 | 1.000 | 0.867 | 1.000 | 1.000 |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.000 | 1.000 | 0.444 | 0.667 |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.000 | 1.000 | 0.667 | 0.833 |
| scenario_09_array_single | DIRECT | 1.00 | 1.000 | 1.000 | 0.333 | 1.000 |
| scenario_09_array_single | CODEGEN | 1.00 | 1.000 | 1.000 | 0.611 | 1.000 |
| scenario_10_combined_complex | DIRECT | 1.00 | 1.000 | 1.000 | 0.629 | 0.900 |
| scenario_10_combined_complex | CODEGEN | 1.00 | 1.000 | 1.000 | 0.652 | 0.933 |
| **Mean** | **DIRECT** | **0.83** | **1.000** | **0.967** | **0.636** | **0.946** |
| **Mean** | **CODEGEN** | **0.87** | **1.000** | **0.973** | **0.701** | **0.977** |

## Table 2: Performance Metrics

| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) | Mean Tokens | Est. Cost ($) |
|----------|----------|--------------------|-------------------|-------------|---------------|
| scenario_01_weather_version | DIRECT | 33657 | 36190 | 7076 | 0.0394 |
| scenario_01_weather_version | CODEGEN | 43838 | 45809 | 6686 | 0.0433 |
| scenario_02_sensor_analytics | DIRECT | 40713 | 44223 | 14956 | 0.0679 |
| scenario_02_sensor_analytics | CODEGEN | 46645 | 49949 | 13348 | 0.0704 |
| scenario_03_stock_casing | DIRECT | 15123 | 16310 | 5527 | 0.0218 |
| scenario_03_stock_casing | CODEGEN | 24040 | 27451 | 5317 | 0.0265 |
| scenario_04_multi_sensor | DIRECT | 38988 | 45237 | 14749 | 0.0662 |
| scenario_04_multi_sensor | CODEGEN | 51149 | 53772 | 11201 | 0.0660 |
| scenario_05_date_bridging | DIRECT | 28880 | 33369 | 9638 | 0.0444 |
| scenario_05_date_bridging | CODEGEN | 41980 | 45505 | 13198 | 0.0670 |
| scenario_06_nested_to_flat | DIRECT | 30360 | 37964 | 7763 | 0.0363 |
| scenario_06_nested_to_flat | CODEGEN | 29222 | 32811 | 6430 | 0.0354 |
| scenario_07_metric_normalization | DIRECT | 44649 | 51563 | 15403 | 0.0738 |
| scenario_07_metric_normalization | CODEGEN | 36787 | 45095 | 11106 | 0.0576 |
| scenario_08_missing_fields | DIRECT | 17503 | 17923 | 5473 | 0.0221 |
| scenario_08_missing_fields | CODEGEN | 19233 | 21238 | 4874 | 0.0238 |
| scenario_09_array_single | DIRECT | 17303 | 18258 | 5056 | 0.0217 |
| scenario_09_array_single | CODEGEN | 24937 | 26418 | 5100 | 0.0274 |
| scenario_10_combined_complex | DIRECT | 49372 | 57079 | 17876 | 0.0842 |
| scenario_10_combined_complex | CODEGEN | 48899 | 50354 | 8918 | 0.0571 |
| **Mean** | **DIRECT** | **31655** | **35812** | **10352** | **0.0478** |
| **Mean** | **CODEGEN** | **36673** | **39840** | **8618** | **0.0475** |

## Table 3: Safeguard Impact

| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) | Delta | Ensemble % | Fallback % |
|----------|----------|----------------|-------------------|-------|------------|------------|
| scenario_01_weather_version | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_01_weather_version | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_02_sensor_analytics | DIRECT | 0.00 | 0.33 | +0.33 | 67% | 33% |
| scenario_02_sensor_analytics | CODEGEN | 0.00 | 0.33 | +0.33 | 100% | 0% |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.00 | +0.00 | 67% | 0% |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_05_date_bridging | DIRECT | 1.00 | 1.00 | +0.00 | 67% | 0% |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.00 | +0.00 | 100% | 0% |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | DIRECT | 0.00 | 0.00 | +0.00 | 100% | 0% |
| scenario_07_metric_normalization | CODEGEN | 0.00 | 0.33 | +0.33 | 67% | 0% |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_10_combined_complex | DIRECT | 1.00 | 1.00 | +0.00 | 67% | 0% |
| scenario_10_combined_complex | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |

## Table 4: Reliability

| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |
|----------|----------|------------|----------------------|--------|
| scenario_01_weather_version | DIRECT | 0.0000 | 4150 | 1.00 |
| scenario_01_weather_version | CODEGEN | 0.0000 | 2321 | 1.00 |
| scenario_02_sensor_analytics | DIRECT | 0.0000 | 6028 | 0.33 |
| scenario_02_sensor_analytics | CODEGEN | 0.0000 | 3685 | 0.33 |
| scenario_03_stock_casing | DIRECT | 0.0000 | 1244 | 1.00 |
| scenario_03_stock_casing | CODEGEN | 0.0000 | 3468 | 1.00 |
| scenario_04_multi_sensor | DIRECT | 0.0000 | 9771 | 1.00 |
| scenario_04_multi_sensor | CODEGEN | 0.0000 | 2750 | 1.00 |
| scenario_05_date_bridging | DIRECT | 0.0000 | 5732 | 1.00 |
| scenario_05_date_bridging | CODEGEN | 0.0000 | 3917 | 1.00 |
| scenario_06_nested_to_flat | DIRECT | 0.0000 | 9309 | 1.00 |
| scenario_06_nested_to_flat | CODEGEN | 0.0000 | 3668 | 1.00 |
| scenario_07_metric_normalization | DIRECT | 0.0000 | 8128 | 0.00 |
| scenario_07_metric_normalization | CODEGEN | 0.0000 | 12145 | 0.33 |
| scenario_08_missing_fields | DIRECT | 0.0000 | 701 | 1.00 |
| scenario_08_missing_fields | CODEGEN | 0.0000 | 2078 | 1.00 |
| scenario_09_array_single | DIRECT | 0.0000 | 1215 | 1.00 |
| scenario_09_array_single | CODEGEN | 0.0000 | 1757 | 1.00 |
| scenario_10_combined_complex | DIRECT | 0.0000 | 8421 | 1.00 |
| scenario_10_combined_complex | CODEGEN | 0.0000 | 1568 | 1.00 |

## Summary

- **Total tokens consumed**: 943,371
- **Total estimated cost**: $4.8512
- **Scenarios evaluated**: 10
- **Total scenario-strategy-mode combinations**: 40
