# Phase 3: Advanced SQL Analytical Results

Executed directly against PostgreSQL `fraud_intelligence`.

## Q1: Fraud Rate and Transaction Value Share by Product Category (ProductCD)

| product_cd | total_tx | fraud_tx | fraud_rate_pct | total_amount | fraud_amount | tx_share_pct |
| --- | --- | --- | --- | --- | --- | --- |
| C | 68519 | 8008 | 11.69 | 2937570.76 | 391421.4 | 11.6 |
| S | 11628 | 686 | 5.9 | 700813.6 | 43416.0 | 1.97 |
| H | 33024 | 1574 | 4.77 | 2416368.0 | 246632.0 | 5.59 |
| R | 37699 | 1426 | 3.78 | 6344975.0 | 348050.0 | 6.38 |
| W | 439670 | 8969 | 2.04 | 67339221.37 | 2054325.46 | 74.45 |

## Q2: Top 15 High-Risk Proxy Accounts by Fraud Frequency & Exposure

| proxy_account_id | card_network | card_type | p_emaildomain | total_tx | fraud_tx | fraud_rate_pct | total_amt | risk_rank |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 9633_UNK_gmail.com | visa | debit | gmail.com | 1758 | 470 | 26.73 | 77333.43 | 1 |
| 15885_UNK_gmail.com | visa | debit | gmail.com | 3840 | 281 | 7.32 | 146220.17 | 2 |
| 9026_UNK_gmail.com | visa | credit | gmail.com | 716 | 216 | 30.17 | 33941.59 | 3 |
| 9917_UNK_gmail.com | visa | debit | gmail.com | 492 | 200 | 40.65 | 20837.19 | 4 |
| 15063_UNK_anonymous.com | visa | credit | anonymous.com | 183 | 183 | 100.0 | 3815.29 | 5 |
| 5812_UNK_gmail.com | mastercard | debit | gmail.com | 1072 | 179 | 16.7 | 45351.15 | 6 |
| 3154_UNK_gmail.com | mastercard | debit | gmail.com | 1543 | 164 | 10.63 | 54927.39 | 7 |
| 2256_UNK_gmail.com | visa | credit | gmail.com | 476 | 138 | 28.99 | 21363.36 | 8 |
| 14276_UNK_gmail.com | mastercard | credit | gmail.com | 314 | 131 | 41.72 | 10662.97 | 9 |
| 4504_UNK_gmail.com | mastercard | credit | gmail.com | 312 | 125 | 40.06 | 16934.89 | 10 |
| 9633_UNK_hotmail.com | visa | debit | hotmail.com | 1452 | 123 | 8.47 | 60031.7 | 11 |
| 9026_UNK_hotmail.com | visa | credit | hotmail.com | 804 | 122 | 15.17 | 39041.93 | 12 |
| 10568_UNK_gmail.com | visa | credit | gmail.com | 420 | 122 | 29.05 | 16025.77 | 13 |
| 12695_325_gmail.com | visa | debit | gmail.com | 2047 | 119 | 5.81 | 319783.71 | 14 |
| 4461_UNK_gmail.com | mastercard | debit | gmail.com | 954 | 116 | 12.16 | 35897.28 | 15 |

## Q3: Temporal Risk Patterns by Time-of-Day Bucket

| time_bucket | total_tx | fraud_tx | fraud_rate_pct | avg_amount |
| --- | --- | --- | --- | --- |
| 06-11 Morning | 25235 | 1782 | 7.06 | 121.26 |
| 00-05 Late Night | 142666 | 5464 | 3.83 | 113.61 |
| 18-23 Evening | 248265 | 8601 | 3.46 | 140.58 |
| 12-17 Afternoon | 174374 | 4816 | 2.76 | 146.64 |

## Q4: Fraud vs. Non-Fraud Behavioural & Amount Comparison

| tx_class | tx_count | avg_amt | median_amt | p95_amt | avg_c1_count | avg_c13_count | avg_d1_days_since_card |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Non-Fraud | 569877 | 134.51 | 68.5 | 435.0 | 13.31 | 32.81 | 96.36 |
| Fraud | 20663 | 149.24 | 75.0 | 500.0 | 35.54 | 24.97 | 38.71 |

## Q5: Identity Coverage & Device Type Risk Profile

| identity_segment | total_tx | fraud_tx | fraud_rate_pct | avg_amt |
| --- | --- | --- | --- | --- |
| mobile | 55645 | 5657 | 10.17 | 69.5 |
| desktop | 85165 | 5554 | 6.52 | 92.6 |
| identity_unknown_device | 3423 | 107 | 3.13 | 86.9 |
| No Identity Record | 446307 | 9345 | 2.09 | 151.66 |

## Q6: Shared Device Investigation (Devices Linked to Multiple Proxy Accounts)

| device_info | device_type | distinct_accounts | total_tx | fraud_tx | fraud_rate_pct | fraud_volume_rank |
| --- | --- | --- | --- | --- | --- | --- |
| VS5012 Build/NRD90M | mobile | 20 | 34 | 34 | 100.0 | 16 |
| CHC-U03 Build/HuaweiCHC-U03 | desktop | 15 | 28 | 28 | 100.0 | 22 |
| Z835 Build/NMF26V | mobile | 15 | 25 | 25 | 100.0 | 25 |
| SM-N920A Build/MMB29K | mobile | 16 | 21 | 21 | 100.0 | 28 |
| LG-D320 Build/KOT49I.V10a | desktop | 44 | 63 | 61 | 96.83 | 9 |
| hi6210sft Build/MRA58K | mobile | 12 | 190 | 180 | 94.74 | 4 |
| SM-A300H Build/LRX22G | desktop | 16 | 22 | 20 | 90.91 | 29 |
| TA-1039 Build/NMF26F | mobile | 18 | 32 | 27 | 84.38 | 23 |
| Moto Z2 Play Build/NPSS26.118-19-11 | mobile | 11 | 12 | 10 | 83.33 | 38 |
| MYA-L03 Build/HUAWEIMYA-L03 | mobile | 10 | 17 | 14 | 82.35 | 34 |
| SM-A300H Build/LRX22G | mobile | 60 | 181 | 149 | 82.32 | 5 |
| VS425PP Build/LMY47V | mobile | 22 | 28 | 23 | 82.14 | 26 |
| KFFOWI Build/LVY48F | mobile | 20 | 63 | 51 | 80.95 | 12 |
| SAMSUNG SM-J120H Build/LMY47V | mobile | 16 | 31 | 25 | 80.65 | 25 |
| SM-A510M Build/MMB29K | mobile | 24 | 56 | 45 | 80.36 | 13 |

## Q7: Account-Level Velocity & Amount Spike Detection via Window Functions

| behavioural_flag | tx_count | fraud_tx | fraud_rate_pct |
| --- | --- | --- | --- |
| Rapid + 3x Amount Spike | 1125 | 121 | 10.76 |
| Rapid Repeat (<=5 min) | 38329 | 3152 | 8.22 |
| Normal Cadence | 551086 | 17390 | 3.16 |

## Q8: Rolling 7-Day Fraud Trend Over the 182-Day Observation Window

| tx_day | daily_tx | daily_fraud | daily_fraud_rate_pct | rolling_7d_fraud_rate_pct |
| --- | --- | --- | --- | --- |
| 59 | 2402 | 168 | 6.994 | 4.179 |
| 117 | 3042 | 194 | 6.377 | 5.03 |
| 73 | 2304 | 135 | 5.859 | 4.275 |
| 65 | 3209 | 183 | 5.703 | 4.985 |
| 56 | 2789 | 158 | 5.665 | 4.357 |
| 115 | 2461 | 139 | 5.648 | 4.527 |
| 129 | 2348 | 130 | 5.537 | 3.473 |
| 114 | 2758 | 150 | 5.439 | 4.32 |
| 64 | 4317 | 234 | 5.42 | 4.714 |
| 62 | 3057 | 165 | 5.397 | 4.639 |
