# Legacy export concentration and reporter coverage

See [Fixed-panel HHI coverage](panel_coverage.md) for the current panel and gap audit.

## Coverage screen

The latest 12 calendar months are screened. A month is dropped when its count of reporters with observed export values is below 80% of the mean count in the previous 12 calendar months. The baseline excludes the month being screened and uses observed counts even if an earlier month failed the screen.

| Month | Reporters | Prior 12-month mean | Ratio | Decision |
| --- | ---: | ---: | ---: | --- |
| 2025-11 | 73 | 80.75 | 90.40% | Keep |
| 2025-12 | 76 | 79.50 | 95.60% | Keep |
| 2026-01 | 68 | 78.58 | 86.53% | Keep |
| 2026-02 | 69 | 77.33 | 89.22% | Keep |
| 2026-03 | 72 | 76.42 | 94.22% | Keep |
| 2026-04 | 66 | 75.92 | 86.94% | Keep |
| 2026-05 | 60 | 74.67 | 80.36% | Keep |
| 2026-06 | 57 | 73.25 | 77.82% | Drop |
| 2026-07 | 58 | 71.42 | 81.21% | Keep |
| 2026-08 | 55 | 69.58 | 79.04% | Drop |
| 2026-09 | 35 | 67.67 | 51.72% | Drop |
| 2026-10 | 14 | 63.83 | 21.93% | Drop |

## Fixed panel

Up to 10 reporters are selected by total observed exports over the 198 retained months, among those with at least 95% monthly coverage. A reporter's share is its fraction of the panel's total exports that month. The fixed-panel HHI is blank when any member has no observed value or the panel total is zero.

Panel selection uses the full retained sample. Forecast backtests should freeze panel selection using information available at the forecast origin.

| Reporter | Code | Observed months | Coverage | Exports (USD) |
| --- | ---: | ---: | ---: | ---: |
| China, Hong Kong SAR | 344 | 197 | 99.5% | 2,319,463,804,191.25 |
| Singapore | 702 | 194 | 98.0% | 1,547,817,434,983.38 |
| Malaysia | 458 | 197 | 99.5% | 875,360,742,758.84 |
| USA | 842 | 198 | 100.0% | 683,121,945,603.00 |
| Japan | 392 | 198 | 100.0% | 496,627,510,586.32 |
| Philippines | 608 | 197 | 99.5% | 306,927,811,154.00 |
| Germany | 276 | 198 | 100.0% | 250,578,241,916.32 |
| Thailand | 764 | 197 | 99.5% | 136,330,231,787.46 |
| France | 251 | 192 | 97.0% | 119,920,525,788.52 |
| Netherlands | 528 | 198 | 100.0% | 101,198,909,622.82 |

## All-reporters sensitivity

The all-reporters HHI uses all observed reporters within each retained month. All series sum squared export shares on the 0–10,000 scale.

- Months dropped by the recent coverage screen: 4.
- Retained months without a fixed-panel HHI: 91.
- Months with both HHI values: 107.
- Fixed panel mean HHI over comparable months: 2,101.45.
- All reporters mean HHI over comparable months: 1,343.60.

## Top-five reporting gaps

At least one top-five exporter is missing in 95 calendar months. The legacy HHI series are blank in these months and in trailing windows that include them. Other concentration measures describe observed exports only and should be read with the gap flags. The table includes months already dropped by the 80% screen.

| Month | Missing reporters | Result of the 80% screen |
| --- | --- | --- |
| 2010-01 | Rep. of Korea | Passed |
| 2010-02 | Rep. of Korea | Passed |
| 2010-03 | Rep. of Korea | Passed |
| 2010-04 | Rep. of Korea | Passed |
| 2010-05 | Rep. of Korea | Passed |
| 2010-06 | Rep. of Korea | Passed |
| 2010-07 | Rep. of Korea | Passed |
| 2010-08 | Rep. of Korea | Passed |
| 2010-09 | Rep. of Korea | Passed |
| 2010-10 | Rep. of Korea | Passed |
| 2010-11 | Rep. of Korea | Passed |
| 2010-12 | Rep. of Korea | Passed |
| 2011-01 | Rep. of Korea | Passed |
| 2011-02 | Rep. of Korea | Passed |
| 2011-03 | Rep. of Korea | Passed |
| 2011-04 | Rep. of Korea | Passed |
| 2011-05 | Rep. of Korea | Passed |
| 2011-06 | Rep. of Korea | Passed |
| 2011-07 | Rep. of Korea | Passed |
| 2011-08 | Rep. of Korea | Passed |
| 2011-09 | Rep. of Korea | Passed |
| 2011-10 | Rep. of Korea | Passed |
| 2011-11 | Rep. of Korea | Passed |
| 2011-12 | Rep. of Korea | Passed |
| 2012-01 | Rep. of Korea | Passed |
| 2012-02 | Rep. of Korea | Passed |
| 2012-03 | Rep. of Korea | Passed |
| 2012-04 | Rep. of Korea | Passed |
| 2012-05 | Rep. of Korea | Passed |
| 2012-06 | Rep. of Korea | Passed |
| 2012-07 | Rep. of Korea | Passed |
| 2012-08 | Rep. of Korea | Passed |
| 2012-09 | Rep. of Korea | Passed |
| 2012-10 | Rep. of Korea; China | Passed |
| 2012-11 | Rep. of Korea; China | Passed |
| 2012-12 | Rep. of Korea; China | Passed |
| 2013-01 | China | Passed |
| 2013-02 | China | Passed |
| 2013-03 | China | Passed |
| 2013-04 | Singapore; China | Passed |
| 2013-05 | China | Passed |
| 2013-06 | China | Passed |
| 2013-07 | China | Passed |
| 2013-08 | China | Passed |
| 2013-09 | China | Passed |
| 2013-10 | China | Passed |
| 2013-11 | China | Passed |
| 2013-12 | China | Passed |
| 2014-01 | China | Passed |
| 2014-02 | China | Passed |
| 2014-03 | China | Passed |
| 2014-04 | China | Passed |
| 2014-05 | China | Passed |
| 2014-06 | China | Passed |
| 2014-07 | China; Malaysia | Passed |
| 2014-08 | China | Passed |
| 2014-09 | China | Passed |
| 2014-10 | China | Passed |
| 2014-11 | China | Passed |
| 2014-12 | China | Passed |
| 2015-01 | China | Passed |
| 2015-02 | China | Passed |
| 2015-03 | China | Passed |
| 2015-04 | China | Passed |
| 2015-05 | China | Passed |
| 2015-06 | China | Passed |
| 2015-07 | China | Passed |
| 2015-08 | China | Passed |
| 2015-09 | China | Passed |
| 2015-10 | China | Passed |
| 2015-11 | China | Passed |
| 2015-12 | China | Passed |
| 2018-07 | China, Hong Kong SAR | Passed |
| 2025-01 | China | Passed |
| 2025-02 | China | Passed |
| 2025-03 | China | Passed |
| 2025-04 | China | Passed |
| 2025-05 | China | Passed |
| 2025-06 | China | Passed |
| 2025-07 | China | Passed |
| 2025-08 | China | Passed |
| 2025-09 | China | Passed |
| 2025-10 | China | Passed |
| 2025-11 | China | Passed |
| 2025-12 | China | Passed |
| 2026-01 | Rep. of Korea; China | Passed |
| 2026-02 | Rep. of Korea; China | Passed |
| 2026-03 | Rep. of Korea; China | Passed |
| 2026-04 | Singapore; Rep. of Korea; China | Passed |
| 2026-05 | Singapore; Rep. of Korea; China | Passed |
| 2026-06 | Singapore; Rep. of Korea; China | Dropped |
| 2026-07 | Singapore; Rep. of Korea; China | Passed |
| 2026-08 | Singapore; Rep. of Korea; China | Dropped |
| 2026-09 | Singapore; Rep. of Korea; China | Dropped |
| 2026-10 | China, Hong Kong SAR; Singapore; Rep. of Korea; China | Dropped |

## China and Hong Kong sensitivity

The combined series pools exports reported by China (156) and Hong Kong SAR (344) into one share while keeping the same export total in comparable months. Goods shipped from China and re-exported through Hong Kong can appear as exports at both points. The extract uses world totals and export flow X, so this grouping leaves possible double counting in the shipment values.
