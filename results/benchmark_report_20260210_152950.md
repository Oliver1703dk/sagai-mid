# SAGAI-MID Benchmark Report

**Provider**: openai
**Model**: gpt-5
**Runs per scenario**: 3
**Started**: 2026-02-10T12:45:26.822156+00:00
**Finished**: 2026-02-10T15:29:50.240558+00:00

## Table 1: Per-Scenario Correctness

| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |
|----------|----------|--------|---------|------------|------------|-------------|
| scenario_01_weather_version | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_01_weather_version | CODEGEN | 1.00 | 1.000 | 1.000 | 0.905 | 1.000 |
| scenario_02_sensor_analytics | DIRECT | 0.00 | 1.000 | 0.800 | 1.000 | 1.000 |
| scenario_02_sensor_analytics | CODEGEN | 0.00 | 1.000 | 0.800 | 1.000 | 1.000 |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.000 | 1.000 | 0.254 | 0.500 |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.000 | 1.000 | 0.376 | 0.722 |
| scenario_05_date_bridging | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_07_metric_normalization | DIRECT | 0.00 | 1.000 | 0.733 | 1.000 | 1.000 |
| scenario_07_metric_normalization | CODEGEN | 0.00 | 1.000 | 0.667 | 1.000 | 1.000 |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.000 | 1.000 | 0.611 | 0.833 |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.000 | 1.000 | 0.333 | 0.500 |
| scenario_09_array_single | DIRECT | 1.00 | 1.000 | 1.000 | 0.778 | 1.000 |
| scenario_09_array_single | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_10_combined_complex | DIRECT | 1.00 | 1.000 | 1.000 | 0.522 | 0.667 |
| scenario_10_combined_complex | CODEGEN | 1.00 | 1.000 | 1.000 | 0.611 | 0.733 |
| **Mean** | **DIRECT** | **0.80** | **1.000** | **0.953** | **0.802** | **0.900** |
| **Mean** | **CODEGEN** | **0.80** | **1.000** | **0.947** | **0.808** | **0.896** |

## Table 2: Performance Metrics

| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) | Mean Tokens | Est. Cost ($) |
|----------|----------|--------------------|-------------------|-------------|---------------|
| scenario_01_weather_version | DIRECT | 97763 | 114224 | 9238 | 0.0558 |
| scenario_01_weather_version | CODEGEN | 116995 | 131259 | 10354 | 0.0700 |
| scenario_02_sensor_analytics | DIRECT | 99891 | 112361 | 16248 | 0.0755 |
| scenario_02_sensor_analytics | CODEGEN | 106428 | 117420 | 17275 | 0.0894 |
| scenario_03_stock_casing | DIRECT | 30592 | 32086 | 5956 | 0.0204 |
| scenario_03_stock_casing | CODEGEN | 54325 | 57623 | 6425 | 0.0297 |
| scenario_04_multi_sensor | DIRECT | 87176 | 96755 | 9634 | 0.0486 |
| scenario_04_multi_sensor | CODEGEN | 138293 | 158853 | 16003 | 0.0986 |
| scenario_05_date_bridging | DIRECT | 64614 | 80513 | 6463 | 0.0337 |
| scenario_05_date_bridging | CODEGEN | 80650 | 86464 | 6851 | 0.0402 |
| scenario_06_nested_to_flat | DIRECT | 47277 | 51160 | 7107 | 0.0299 |
| scenario_06_nested_to_flat | CODEGEN | 63701 | 68627 | 7714 | 0.0409 |
| scenario_07_metric_normalization | DIRECT | 53213 | 64092 | 9631 | 0.0416 |
| scenario_07_metric_normalization | CODEGEN | 101906 | 140023 | 14286 | 0.0742 |
| scenario_08_missing_fields | DIRECT | 37701 | 43032 | 6361 | 0.0266 |
| scenario_08_missing_fields | CODEGEN | 49073 | 59774 | 6369 | 0.0314 |
| scenario_09_array_single | DIRECT | 81890 | 86904 | 14369 | 0.0678 |
| scenario_09_array_single | CODEGEN | 100130 | 106408 | 14847 | 0.0752 |
| scenario_10_combined_complex | DIRECT | 153799 | 194681 | 18275 | 0.0994 |
| scenario_10_combined_complex | CODEGEN | 226077 | 245413 | 28936 | 0.1637 |
| **Mean** | **DIRECT** | **75391** | **87581** | **10328** | **0.0499** |
| **Mean** | **CODEGEN** | **103758** | **117187** | **12906** | **0.0713** |

## Table 3: Safeguard Impact

| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) | Delta | Ensemble % | Fallback % |
|----------|----------|----------------|-------------------|-------|------------|------------|
| scenario_01_weather_version | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_01_weather_version | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_02_sensor_analytics | DIRECT | 0.00 | 0.00 | +0.00 | 100% | 0% |
| scenario_02_sensor_analytics | CODEGEN | 0.33 | 0.00 | -0.33 | 100% | 0% |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | DIRECT | 0.67 | 1.00 | +0.33 | 0% | 0% |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_05_date_bridging | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | DIRECT | 0.00 | 0.00 | +0.00 | 33% | 0% |
| scenario_07_metric_normalization | CODEGEN | 0.00 | 0.00 | +0.00 | 67% | 0% |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | DIRECT | 1.00 | 1.00 | +0.00 | 100% | 0% |
| scenario_09_array_single | CODEGEN | 1.00 | 1.00 | +0.00 | 100% | 0% |
| scenario_10_combined_complex | DIRECT | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_10_combined_complex | CODEGEN | 1.00 | 1.00 | +0.00 | 100% | 0% |

## Table 4: Reliability

| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |
|----------|----------|------------|----------------------|--------|
| scenario_01_weather_version | DIRECT | 0.0000 | 16704 | 1.00 |
| scenario_01_weather_version | CODEGEN | 0.0000 | 14461 | 1.00 |
| scenario_02_sensor_analytics | DIRECT | 0.0000 | 16146 | 0.00 |
| scenario_02_sensor_analytics | CODEGEN | 0.0000 | 11149 | 0.00 |
| scenario_03_stock_casing | DIRECT | 0.0000 | 1572 | 1.00 |
| scenario_03_stock_casing | CODEGEN | 0.0000 | 4031 | 1.00 |
| scenario_04_multi_sensor | DIRECT | 0.0000 | 10175 | 1.00 |
| scenario_04_multi_sensor | CODEGEN | 0.0000 | 34815 | 1.00 |
| scenario_05_date_bridging | DIRECT | 0.0000 | 16202 | 1.00 |
| scenario_05_date_bridging | CODEGEN | 0.0000 | 6271 | 1.00 |
| scenario_06_nested_to_flat | DIRECT | 0.0000 | 3983 | 1.00 |
| scenario_06_nested_to_flat | CODEGEN | 0.0000 | 8265 | 1.00 |
| scenario_07_metric_normalization | DIRECT | 0.0000 | 11112 | 0.00 |
| scenario_07_metric_normalization | CODEGEN | 0.0000 | 43312 | 0.00 |
| scenario_08_missing_fields | DIRECT | 0.0000 | 5439 | 1.00 |
| scenario_08_missing_fields | CODEGEN | 0.0000 | 10906 | 1.00 |
| scenario_09_array_single | DIRECT | 0.0000 | 6257 | 1.00 |
| scenario_09_array_single | CODEGEN | 0.0000 | 6696 | 1.00 |
| scenario_10_combined_complex | DIRECT | 0.0000 | 46329 | 1.00 |
| scenario_10_combined_complex | CODEGEN | 0.0000 | 19652 | 1.00 |

## Summary

- **Total tokens consumed**: 1,179,781
- **Total estimated cost**: $6.2462
- **Scenarios evaluated**: 10
- **Total scenario-strategy-mode combinations**: 40
