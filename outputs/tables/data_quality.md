# Data quality

## Comtrade filtering

| Step (cumulative) | Rows |
| --- | ---: |
| Raw Comtrade rows | 248,236 |
| World partner (partnerCode 0) | 248,236 |
| Total transport mode (motCode 0) | 99,496 |
| Total customs procedure (customsCode C00) | 69,084 |
| World second partner (partner2Code 0) | 17,579 |
| After removing geographic aggregates | 17,579 |
| After removing exact duplicates among retained totals | 17,579 |

All retained rows have mode-of-supply code 0. Export value uses Comtrade's primaryValue field. Country codes use numeric reporterCode.

## Dates and values

| Series | Rows | First month | Last month | Zero | Negative | Missing value |
| --- | ---: | --- | --- | ---: | ---: | ---: |
| Raw Comtrade | 248,236 | 2010-01-01 | 2026-10-01 | 0 | 0 | 0 |
| Exports | 17,579 | 2010-01-01 | 2026-10-01 | 0 | 0 | 0 |
| WSTS sales | 490 | 1986-01-01 | 2026-10-01 | 0 | 0 | 0 |
| FRED | 322 | 2000-01-01 | 2026-10-01 | 0 | 0 | 0 |

- WSTS monthly regional cells contain 0 zeros and 0 negatives.
- WSTS has 0 partially reported months and 0 months with a published Worldwide total but an incomplete four-region sum. Sales use complete months.
- The four-region sum differs from published Worldwide in 12 comparable months. Maximum absolute difference is $2,000.

## Duplicate rows and output keys

| Source | Extra exact input rows | Extra output key rows |
| --- | ---: | ---: |
| Comtrade | 0 | 0 |
| WSTS Monthly Data | 0 | 0 |
| FRED | 0 | 0 |

## Export coverage per reporter

Coverage uses all 202 calendar months from 2010-01 through 2026-10, including the latest available year. A missing month has no retained row. Missing months are left absent.

| Country | Code | Observed months | Missing months | Coverage | Below 80% |
| --- | ---: | ---: | ---: | ---: | --- |
| Mali | 466 | 1 | 201 | 0.5% | Yes |
| Central African Rep. | 140 | 2 | 200 | 1.0% | Yes |
| Samoa | 882 | 2 | 200 | 1.0% | Yes |
| Solomon Isds | 90 | 2 | 200 | 1.0% | Yes |
| Sri Lanka | 144 | 2 | 200 | 1.0% | Yes |
| Cabo Verde | 132 | 3 | 199 | 1.5% | Yes |
| Dominica | 212 | 3 | 199 | 1.5% | Yes |
| Albania | 8 | 4 | 198 | 2.0% | Yes |
| Comoros | 174 | 4 | 198 | 2.0% | Yes |
| Greenland | 304 | 4 | 198 | 2.0% | Yes |
| Montserrat | 500 | 4 | 198 | 2.0% | Yes |
| Saint Kitts and Nevis | 659 | 4 | 198 | 2.0% | Yes |
| Sudan | 729 | 4 | 198 | 2.0% | Yes |
| Costa Rica | 188 | 5 | 197 | 2.5% | Yes |
| Niger | 562 | 6 | 196 | 3.0% | Yes |
| Bermuda | 60 | 7 | 195 | 3.5% | Yes |
| Burundi | 108 | 7 | 195 | 3.5% | Yes |
| Yemen | 887 | 8 | 194 | 4.0% | Yes |
| Belize | 84 | 9 | 193 | 4.5% | Yes |
| Panama | 591 | 9 | 193 | 4.5% | Yes |
| Faroe Isds | 234 | 11 | 191 | 5.4% | Yes |
| Seychelles | 690 | 11 | 191 | 5.4% | Yes |
| Lao People's Dem. Rep. | 418 | 14 | 188 | 6.9% | Yes |
| Antigua and Barbuda | 28 | 15 | 187 | 7.4% | Yes |
| Saint Vincent and the Grenadines | 670 | 16 | 186 | 7.9% | Yes |
| Cameroon | 120 | 18 | 184 | 8.9% | Yes |
| Myanmar | 104 | 18 | 184 | 8.9% | Yes |
| Uganda | 800 | 18 | 184 | 8.9% | Yes |
| Congo | 178 | 20 | 182 | 9.9% | Yes |
| Mongolia | 496 | 21 | 181 | 10.4% | Yes |
| Togo | 768 | 21 | 181 | 10.4% | Yes |
| Eswatini | 748 | 22 | 180 | 10.9% | Yes |
| Nigeria | 566 | 23 | 179 | 11.4% | Yes |
| Honduras | 340 | 24 | 178 | 11.9% | Yes |
| Malawi | 454 | 24 | 178 | 11.9% | Yes |
| Dem. Rep. of the Congo | 180 | 25 | 177 | 12.4% | Yes |
| Guyana | 328 | 25 | 177 | 12.4% | Yes |
| Kuwait | 414 | 25 | 177 | 12.4% | Yes |
| Ethiopia | 231 | 26 | 176 | 12.9% | Yes |
| Aruba | 533 | 30 | 172 | 14.9% | Yes |
| Benin | 204 | 30 | 172 | 14.9% | Yes |
| Jordan | 400 | 36 | 166 | 17.8% | Yes |
| Tunisia | 788 | 36 | 166 | 17.8% | Yes |
| Lesotho | 426 | 42 | 160 | 20.8% | Yes |
| Mozambique | 508 | 43 | 159 | 21.3% | Yes |
| Grenada | 308 | 47 | 155 | 23.3% | Yes |
| Qatar | 634 | 51 | 151 | 25.2% | Yes |
| United Arab Emirates | 784 | 51 | 151 | 25.2% | Yes |
| Algeria | 12 | 52 | 150 | 25.7% | Yes |
| United Rep. of Tanzania | 834 | 52 | 150 | 25.7% | Yes |
| Zimbabwe | 716 | 53 | 149 | 26.2% | Yes |
| China, Macao SAR | 446 | 55 | 147 | 27.2% | Yes |
| Senegal | 686 | 55 | 147 | 27.2% | Yes |
| New Caledonia | 540 | 60 | 142 | 29.7% | Yes |
| Rwanda | 646 | 61 | 141 | 30.2% | Yes |
| Armenia | 51 | 65 | 137 | 32.2% | Yes |
| Nicaragua | 558 | 66 | 136 | 32.7% | Yes |
| Oman | 512 | 67 | 135 | 33.2% | Yes |
| French Polynesia | 258 | 69 | 133 | 34.2% | Yes |
| Cambodia | 116 | 73 | 129 | 36.1% | Yes |
| Fiji | 242 | 73 | 129 | 36.1% | Yes |
| Kenya | 404 | 77 | 125 | 38.1% | Yes |
| Namibia | 516 | 77 | 125 | 38.1% | Yes |
| Burkina Faso | 854 | 81 | 121 | 40.1% | Yes |
| Uzbekistan | 860 | 87 | 115 | 43.1% | Yes |
| State of Palestine | 275 | 88 | 114 | 43.6% | Yes |
| Brunei Darussalam | 96 | 90 | 112 | 44.6% | Yes |
| Zambia | 894 | 94 | 108 | 46.5% | Yes |
| Kyrgyzstan | 417 | 95 | 107 | 47.0% | Yes |
| Uruguay | 858 | 96 | 106 | 47.5% | Yes |
| Bahrain | 48 | 97 | 105 | 48.0% | Yes |
| Austria | 40 | 103 | 99 | 51.0% | Yes |
| Paraguay | 600 | 105 | 97 | 52.0% | Yes |
| Côte d'Ivoire | 384 | 108 | 94 | 53.5% | Yes |
| Russian Federation | 643 | 108 | 94 | 53.5% | Yes |
| Viet Nam | 704 | 108 | 94 | 53.5% | Yes |
| Ghana | 288 | 113 | 89 | 55.9% | Yes |
| Barbados | 52 | 116 | 86 | 57.4% | Yes |
| Morocco | 504 | 120 | 82 | 59.4% | Yes |
| Botswana | 72 | 122 | 80 | 60.4% | Yes |
| Mauritius | 480 | 125 | 77 | 61.9% | Yes |
| Trinidad and Tobago | 780 | 125 | 77 | 61.9% | Yes |
| Montenegro | 499 | 127 | 75 | 62.9% | Yes |
| Saudi Arabia | 682 | 133 | 69 | 65.8% | Yes |
| Belarus | 112 | 135 | 67 | 66.8% | Yes |
| Azerbaijan | 31 | 137 | 65 | 67.8% | Yes |
| Pakistan | 586 | 137 | 65 | 67.8% | Yes |
| Colombia | 170 | 140 | 62 | 69.3% | Yes |
| Peru | 604 | 140 | 62 | 69.3% | Yes |
| China | 156 | 141 | 61 | 69.8% | Yes |
| Ecuador | 218 | 155 | 47 | 76.7% | Yes |
| Rep. of Korea | 410 | 156 | 46 | 77.2% | Yes |
| Argentina | 32 | 157 | 45 | 77.7% | Yes |
| Madagascar | 450 | 157 | 45 | 77.7% | Yes |
| Bolivia (Plurinational State of) | 68 | 158 | 44 | 78.2% | Yes |
| Indonesia | 360 | 164 | 38 | 81.2% |  |
| Egypt | 818 | 171 | 31 | 84.7% |  |
| Malta | 470 | 174 | 28 | 86.1% |  |
| Angola | 24 | 177 | 25 | 87.6% |  |
| Iceland | 352 | 178 | 24 | 88.1% |  |
| Ukraine | 804 | 178 | 24 | 88.1% |  |
| Dominican Rep. | 214 | 181 | 21 | 89.6% |  |
| Andorra | 20 | 184 | 18 | 91.1% |  |
| Guatemala | 320 | 185 | 17 | 91.6% |  |
| Cyprus | 196 | 186 | 16 | 92.1% |  |
| India | 699 | 188 | 14 | 93.1% |  |
| Rep. of Moldova | 498 | 188 | 14 | 93.1% |  |
| Kazakhstan | 398 | 189 | 13 | 93.6% |  |
| France | 251 | 192 | 10 | 95.0% |  |
| Georgia | 268 | 194 | 8 | 96.0% |  |
| Singapore | 702 | 194 | 8 | 96.0% |  |
| South Africa | 710 | 196 | 6 | 97.0% |  |
| Thailand | 764 | 197 | 5 | 97.5% |  |
| Bulgaria | 100 | 198 | 4 | 98.0% |  |
| Luxembourg | 442 | 198 | 4 | 98.0% |  |
| Belgium | 56 | 199 | 3 | 98.5% |  |
| El Salvador | 222 | 199 | 3 | 98.5% |  |
| Estonia | 233 | 199 | 3 | 98.5% |  |
| Philippines | 608 | 199 | 3 | 98.5% |  |
| Romania | 642 | 199 | 3 | 98.5% |  |
| China, Hong Kong SAR | 344 | 200 | 2 | 99.0% |  |
| Czechia | 203 | 200 | 2 | 99.0% |  |
| Finland | 246 | 200 | 2 | 99.0% |  |
| Italy | 380 | 200 | 2 | 99.0% |  |
| Latvia | 428 | 200 | 2 | 99.0% |  |
| Lithuania | 440 | 200 | 2 | 99.0% |  |
| Mexico | 484 | 200 | 2 | 99.0% |  |
| Slovenia | 705 | 200 | 2 | 99.0% |  |
| Spain | 724 | 200 | 2 | 99.0% |  |
| Sweden | 752 | 200 | 2 | 99.0% |  |
| Türkiye | 792 | 200 | 2 | 99.0% |  |
| USA | 842 | 200 | 2 | 99.0% |  |
| Bosnia Herzegovina | 70 | 201 | 1 | 99.5% |  |
| Brazil | 76 | 201 | 1 | 99.5% |  |
| Canada | 124 | 201 | 1 | 99.5% |  |
| Chile | 152 | 201 | 1 | 99.5% |  |
| Croatia | 191 | 201 | 1 | 99.5% |  |
| Denmark | 208 | 201 | 1 | 99.5% |  |
| Germany | 276 | 201 | 1 | 99.5% |  |
| Hungary | 348 | 201 | 1 | 99.5% |  |
| Ireland | 372 | 201 | 1 | 99.5% |  |
| Israel | 376 | 201 | 1 | 99.5% |  |
| Malaysia | 458 | 201 | 1 | 99.5% |  |
| Netherlands | 528 | 201 | 1 | 99.5% |  |
| Norway | 579 | 201 | 1 | 99.5% |  |
| Poland | 616 | 201 | 1 | 99.5% |  |
| Portugal | 620 | 201 | 1 | 99.5% |  |
| Serbia | 688 | 201 | 1 | 99.5% |  |
| Slovakia | 703 | 201 | 1 | 99.5% |  |
| United Kingdom | 826 | 201 | 1 | 99.5% |  |
| Australia | 36 | 202 | 0 | 100.0% |  |
| Greece | 300 | 202 | 0 | 100.0% |  |
| Japan | 392 | 202 | 0 | 100.0% |  |
| New Zealand | 554 | 202 | 0 | 100.0% |  |
| North Macedonia | 807 | 202 | 0 | 100.0% |  |
| Switzerland | 757 | 202 | 0 | 100.0% |  |

Reporters below 80% coverage: 95 of 156. The table marks each of them.

## Flagged regional labels

Shares use the sum of export values across all retained reporter-month records.

No retained reporter names matched the regional-label rules.

## WSTS moving-average check

The workbook's separate `3MMA` Worldwide figures match a trailing three-month mean of `Monthly Data` in 488 of 488 comparable months. The original monthly figures match the published `3MMA` values in 0 of those months. The sales CSV sums the four regions on `Monthly Data`.
The monthly sales source is unsmoothed.

## Open questions

- Which missing reporter-months reflect no exports, and which reflect absent or delayed reporting?
- Is coverage for the latest available months complete enough for forecast evaluation?
- Should ambiguous reporter labels be mapped or excluded if they appear in a later extract?
- What explains the small differences between the sum of the four WSTS regions and the published Worldwide totals?
- Does the HS 8542 scope remain comparable across the classification revisions represented in the Comtrade data?
