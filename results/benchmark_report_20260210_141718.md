# SAGAI-MID Benchmark Report

**Provider**: openai
**Model**: gpt-5-nano
**Runs per scenario**: 3
**Started**: 2026-02-10T12:45:23.837919+00:00
**Finished**: 2026-02-10T14:17:18.084983+00:00

## Table 1: Per-Scenario Correctness

| Scenario | Strategy | pass@1 | Mean F1 | Value Acc. | Det. Prec. | Det. Recall |
|----------|----------|--------|---------|------------|------------|-------------|
| scenario_01_weather_version | DIRECT | 0.67 | 1.000 | 0.933 | 0.944 | 1.000 |
| scenario_01_weather_version | CODEGEN | 0.67 | 1.000 | 0.933 | 0.685 | 1.000 |
| scenario_02_sensor_analytics | DIRECT | 1.00 | 1.000 | 1.000 | 0.833 | 1.000 |
| scenario_02_sensor_analytics | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.000 | 1.000 | 0.239 | 0.333 |
| scenario_04_multi_sensor | CODEGEN | 0.67 | 0.833 | 1.000 | 0.273 | 0.444 |
| scenario_05_date_bridging | DIRECT | 0.33 | 1.000 | 0.667 | 0.567 | 0.833 |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.000 | 1.000 | 0.833 | 1.000 |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.000 | 1.000 | 0.857 | 1.000 |
| scenario_07_metric_normalization | DIRECT | 0.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_07_metric_normalization | CODEGEN | 0.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.000 | 1.000 | 0.444 | 0.500 |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.000 | 1.000 | 0.556 | 0.667 |
| scenario_09_array_single | DIRECT | 1.00 | 1.000 | 1.000 | 0.833 | 1.000 |
| scenario_09_array_single | CODEGEN | 1.00 | 1.000 | 1.000 | 1.000 | 1.000 |
| scenario_10_combined_complex | DIRECT | 0.33 | 1.000 | 0.926 | 0.611 | 0.733 |
| scenario_10_combined_complex | CODEGEN | 0.00 | 1.000 | 0.852 | 0.556 | 0.700 |
| **Mean** | **DIRECT** | **0.73** | **1.000** | **0.953** | **0.733** | **0.840** |
| **Mean** | **CODEGEN** | **0.73** | **0.983** | **0.979** | **0.776** | **0.881** |

## Table 2: Performance Metrics

| Scenario | Strategy | Mean Latency (ms) | P95 Latency (ms) | Mean Tokens | Est. Cost ($) |
|----------|----------|--------------------|-------------------|-------------|---------------|
| scenario_01_weather_version | DIRECT | 55599 | 67197 | 16795 | 0.0037 |
| scenario_01_weather_version | CODEGEN | 62363 | 71959 | 16877 | 0.0038 |
| scenario_02_sensor_analytics | DIRECT | 35089 | 44336 | 10005 | 0.0019 |
| scenario_02_sensor_analytics | CODEGEN | 35326 | 53237 | 10118 | 0.0021 |
| scenario_03_stock_casing | DIRECT | 18778 | 19736 | 6465 | 0.0010 |
| scenario_03_stock_casing | CODEGEN | 33026 | 37813 | 6886 | 0.0014 |
| scenario_04_multi_sensor | DIRECT | 70895 | 86268 | 20171 | 0.0039 |
| scenario_04_multi_sensor | CODEGEN | 72582 | 76256 | 20852 | 0.0043 |
| scenario_05_date_bridging | DIRECT | 60840 | 69255 | 14036 | 0.0030 |
| scenario_05_date_bridging | CODEGEN | 53437 | 76960 | 10579 | 0.0025 |
| scenario_06_nested_to_flat | DIRECT | 33077 | 33610 | 8123 | 0.0016 |
| scenario_06_nested_to_flat | CODEGEN | 49765 | 60909 | 15620 | 0.0031 |
| scenario_07_metric_normalization | DIRECT | 41472 | 47107 | 16021 | 0.0028 |
| scenario_07_metric_normalization | CODEGEN | 45912 | 49633 | 15702 | 0.0029 |
| scenario_08_missing_fields | DIRECT | 27790 | 29442 | 6776 | 0.0013 |
| scenario_08_missing_fields | CODEGEN | 40488 | 47486 | 9849 | 0.0019 |
| scenario_09_array_single | DIRECT | 48457 | 51379 | 14334 | 0.0028 |
| scenario_09_array_single | CODEGEN | 55203 | 59897 | 12466 | 0.0027 |
| scenario_10_combined_complex | DIRECT | 114184 | 116925 | 29004 | 0.0062 |
| scenario_10_combined_complex | CODEGEN | 103141 | 109083 | 29093 | 0.0066 |
| **Mean** | **DIRECT** | **50618** | **56525** | **14173** | **0.0028** |
| **Mean** | **CODEGEN** | **55124** | **64323** | **14804** | **0.0031** |

## Table 3: Safeguard Impact

| Scenario | Strategy | pass@1 (no SG) | pass@1 (with SG) | Delta | Ensemble % | Fallback % |
|----------|----------|----------------|-------------------|-------|------------|------------|
| scenario_01_weather_version | DIRECT | 0.67 | 0.67 | +0.00 | 67% | 0% |
| scenario_01_weather_version | CODEGEN | 0.67 | 0.67 | +0.00 | 67% | 0% |
| scenario_02_sensor_analytics | DIRECT | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_02_sensor_analytics | CODEGEN | 0.67 | 1.00 | +0.33 | 33% | 0% |
| scenario_03_stock_casing | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_03_stock_casing | CODEGEN | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_04_multi_sensor | DIRECT | 1.00 | 1.00 | +0.00 | 100% | 0% |
| scenario_04_multi_sensor | CODEGEN | 1.00 | 0.67 | -0.33 | 67% | 33% |
| scenario_05_date_bridging | DIRECT | 0.33 | 0.33 | +0.00 | 67% | 0% |
| scenario_05_date_bridging | CODEGEN | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_06_nested_to_flat | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_06_nested_to_flat | CODEGEN | 1.00 | 1.00 | +0.00 | 67% | 0% |
| scenario_07_metric_normalization | DIRECT | 0.00 | 0.00 | +0.00 | 0% | 100% |
| scenario_07_metric_normalization | CODEGEN | 0.00 | 0.00 | +0.00 | 0% | 100% |
| scenario_08_missing_fields | DIRECT | 1.00 | 1.00 | +0.00 | 0% | 0% |
| scenario_08_missing_fields | CODEGEN | 1.00 | 1.00 | +0.00 | 33% | 0% |
| scenario_09_array_single | DIRECT | 1.00 | 1.00 | +0.00 | 100% | 0% |
| scenario_09_array_single | CODEGEN | 1.00 | 1.00 | +0.00 | 67% | 0% |
| scenario_10_combined_complex | DIRECT | 0.00 | 0.33 | +0.33 | 100% | 0% |
| scenario_10_combined_complex | CODEGEN | 0.33 | 0.00 | -0.33 | 100% | 0% |

## Table 4: Reliability

| Scenario | Strategy | F1 Std Dev | Latency Std Dev (ms) | pass@1 |
|----------|----------|------------|----------------------|--------|
| scenario_01_weather_version | DIRECT | 0.0000 | 13460 | 0.67 |
| scenario_01_weather_version | CODEGEN | 0.0000 | 14166 | 0.67 |
| scenario_02_sensor_analytics | DIRECT | 0.0000 | 9914 | 1.00 |
| scenario_02_sensor_analytics | CODEGEN | 0.0000 | 18309 | 1.00 |
| scenario_03_stock_casing | DIRECT | 0.0000 | 982 | 1.00 |
| scenario_03_stock_casing | CODEGEN | 0.0000 | 5249 | 1.00 |
| scenario_04_multi_sensor | DIRECT | 0.0000 | 16310 | 1.00 |
| scenario_04_multi_sensor | CODEGEN | 0.2887 | 4130 | 0.67 |
| scenario_05_date_bridging | DIRECT | 0.0000 | 13102 | 0.33 |
| scenario_05_date_bridging | CODEGEN | 0.0000 | 23897 | 1.00 |
| scenario_06_nested_to_flat | DIRECT | 0.0000 | 564 | 1.00 |
| scenario_06_nested_to_flat | CODEGEN | 0.0000 | 12014 | 1.00 |
| scenario_07_metric_normalization | DIRECT | 0.0000 | 5801 | 0.00 |
| scenario_07_metric_normalization | CODEGEN | 0.0000 | 3797 | 0.00 |
| scenario_08_missing_fields | DIRECT | 0.0000 | 1919 | 1.00 |
| scenario_08_missing_fields | CODEGEN | 0.0000 | 7265 | 1.00 |
| scenario_09_array_single | DIRECT | 0.0000 | 3780 | 1.00 |
| scenario_09_array_single | CODEGEN | 0.0000 | 7897 | 1.00 |
| scenario_10_combined_complex | DIRECT | 0.0000 | 3024 | 0.33 |
| scenario_10_combined_complex | CODEGEN | 0.0000 | 6264 | 0.00 |

## Summary

- **Total tokens consumed**: 1,316,653
- **Total estimated cost**: $0.2744
- **Scenarios evaluated**: 10
- **Total scenario-strategy-mode combinations**: 40
