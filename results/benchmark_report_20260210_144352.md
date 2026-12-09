# SAGAI-MID Benchmark Report

**Provider**: xai
**Model**: grok-4-1-fast-reasoning
**Runs per scenario**: 3
**Started**: 2026-02-10T12:26:59.717270+00:00
**Finished**: 2026-02-10T14:43:52.196026+00:00

## Table 1: Per-Scenario Correctness

| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |
|----------|----------|--------|---------|------------|------------|-------------|
| scenario_01_weather_version | DIRECT | 0.67 | 1.000 | 0.933 | 0.905 | 1.000 |
| scenario_01_weather_version | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_02_sensor_analytics | DIRECT | 0.00 | 1.000 | 0.800 | 1.000 | 1.000 |
| scenario_02_sensor_analytics | CODEGEN | 0.00 | 1.000 | 0.800 | 1.000 | 1.000 |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.000 | 1.000 | 0.286 | 0.333 |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.000 | 1.000 | 0.236 | 0.333 |
| scenario_05_date_bridging | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_07_metric_normalization | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_07_metric_normalization | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.000 | 1.000 | 0.500 | 0.500 |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.000 | 1.000 | 0.333 | 0.333 |
| scenario_09_array_single | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_09_array_single | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_10_combined_complex | DIRECT | 1.00 | 1.000 | 1.000 | 0.541 | 0.667 |
| scenario_10_combined_complex | CODEGEN | 1.00 | 1.000 | 1.000 | 0.522 | 0.667 |
| **Mean** | **DIRECT** | **0.87** | **1.000** | **0.973** | **0.809** | **0.850** |
| **Mean** | **CODEGEN** | **0.90** | **1.000** | **0.980** | **0.795** | **0.833** |

## Table 2: Performance Metrics

| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) | Mean Tokens | Est. Cost ($) |
|----------|----------|--------------------|-------------------|-------------|---------------|
| scenario_01_weather_version | DIRECT | 143650 | 167843 | 20793 | 0.0016 |
| scenario_01_weather_version | CODEGEN | 100665 | 115096 | 16047 | 0.0016 |
| scenario_02_sensor_analytics | DIRECT | 62376 | 77429 | 19276 | 0.0027 |
| scenario_02_sensor_analytics | CODEGEN | 60015 | 78786 | 15093 | 0.0020 |
| scenario_03_stock_casing | DIRECT | 16628 | 17155 | 7364 | 0.0014 |
| scenario_03_stock_casing | CODEGEN | 40345 | 50657 | 9326 | 0.0014 |
| scenario_04_multi_sensor | DIRECT | 56673 | 59638 | 12294 | 0.0015 |
| scenario_04_multi_sensor | CODEGEN | 68880 | 71507 | 13993 | 0.0015 |
| scenario_05_date_bridging | DIRECT | 72331 | 84128 | 12456 | 0.0011 |
| scenario_05_date_bridging | CODEGEN | 72768 | 76272 | 11918 | 0.0013 |
| scenario_06_nested_to_flat | DIRECT | 57547 | 65460 | 12026 | 0.0015 |
| scenario_06_nested_to_flat | CODEGEN | 83413 | 89513 | 14247 | 0.0017 |
| scenario_07_metric_normalization | DIRECT | 30804 | 39610 | 7977 | 0.0013 |
| scenario_07_metric_normalization | CODEGEN | 30103 | 32647 | 7953 | 0.0013 |
| scenario_08_missing_fields | DIRECT | 48926 | 55475 | 9597 | 0.0012 |
| scenario_08_missing_fields | CODEGEN | 58343 | 65881 | 10317 | 0.0013 |
| scenario_09_array_single | DIRECT | 51264 | 55204 | 9515 | 0.0011 |
| scenario_09_array_single | CODEGEN | 70688 | 94089 | 14695 | 0.0017 |
| scenario_10_combined_complex | DIRECT | 153932 | 179373 | 22328 | 0.0021 |
| scenario_10_combined_complex | CODEGEN | 122411 | 131713 | 20074 | 0.0022 |
| **Mean** | **DIRECT** | **69413** | **80131** | **13363** | **0.0016** |
| **Mean** | **CODEGEN** | **70763** | **80616** | **13366** | **0.0016** |

## Table 3: Safeguard Impact

| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) | Delta | Ensemble % | Fallback % |
|----------|----------|----------------|-------------------|-------|------------|------------|
| scenario_01_weather_version | DIRECT | 0.67 | 0.67 | +0.00 | 0% | 0% |
| scenario_01_weather_version | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_02_sensor_analytics | DIRECT | 0.00 | 0.00 | +0.00 | 67% | 0% |
| scenario_02_sensor_analytics | CODEGEN | 0.00 | 0.00 | +0.00 | 33% | 0% |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_07_metric_normalization | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_09_array_single | CODEGEN | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_10_combined_complex | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_10_combined_complex | CODEGEN | 0.33 | 1.00 | +0.67 | 0% | 0% |

## Table 4: Reliability

| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |
|----------|----------|------------|----------------------|--------|
| scenario_01_weather_version | DIRECT | 0.0000 | 27235 | 0.67 |
| scenario_01_weather_version | CODEGEN | 0.0000 | 14656 | 1.00 |
| scenario_02_sensor_analytics | DIRECT | 0.0000 | 21885 | 0.00 |
| scenario_02_sensor_analytics | CODEGEN | 0.0000 | 19648 | 0.00 |
| scenario_03_stock_casing | DIRECT | 0.0000 | 549 | 1.00 |
| scenario_03_stock_casing | CODEGEN | 0.0000 | 13956 | 1.00 |
| scenario_04_multi_sensor | DIRECT | 0.0000 | 3611 | 1.00 |
| scenario_04_multi_sensor | CODEGEN | 0.0000 | 2663 | 1.00 |
| scenario_05_date_bridging | DIRECT | 0.0000 | 14342 | 1.00 |
| scenario_05_date_bridging | CODEGEN | 0.0000 | 5321 | 1.00 |
| scenario_06_nested_to_flat | DIRECT | 0.0000 | 8208 | 1.00 |
| scenario_06_nested_to_flat | CODEGEN | 0.0000 | 6875 | 1.00 |
| scenario_07_metric_normalization | DIRECT | 0.0000 | 8956 | 1.00 |
| scenario_07_metric_normalization | CODEGEN | 0.0000 | 2848 | 1.00 |
| scenario_08_missing_fields | DIRECT | 0.0000 | 6921 | 1.00 |
| scenario_08_missing_fields | CODEGEN | 0.0000 | 11268 | 1.00 |
| scenario_09_array_single | DIRECT | 0.0000 | 6260 | 1.00 |
| scenario_09_array_single | CODEGEN | 0.0000 | 23771 | 1.00 |
| scenario_10_combined_complex | DIRECT | 0.0000 | 25793 | 1.00 |
| scenario_10_combined_complex | CODEGEN | 0.0000 | 9471 | 1.00 |

## Summary

- **Total tokens consumed**: 1,535,459
- **Total estimated cost**: $0.1806
- **Scenarios evaluated**: 10
- **Total scenario-strategy-mode combinations**: 40
