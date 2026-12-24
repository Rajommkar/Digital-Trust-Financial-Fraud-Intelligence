# Phase 5: Entity Relationship & Graph Analysis Report

## 1. Global Bipartite Graph Statistics (`proxy_account_id` <-> `device_info`)
- **Total Nodes:** 37,389 (35,603 proxy accounts, 1,786 devices)
- **Total Edges (unique account-device pairs):** 57,820
- **Network Density:** 8.272e-05
- **Connected Components:** 166
- **Largest Component Size:** 35,404 accounts (driven by generic OS labels like `Windows` / `iOS Device`)

## 2. Top Specific Shared-Device Hubs (>= 5 Accounts, Excluding Generic OS Strings)
| Device Info | Distinct Accounts | Total Tx | Fraud Tx | Fraud Rate % | Avg Risk Score |
|---|---|---|---|---|---|
| `hi6210sft Build/MRA58K` | 12 | 190 | 180 | 94.74% | 71.83 |
| `SM-A300H Build/LRX22G` | 66 | 203 | 169 | 83.25% | 71.7 |
| `rv:57.0` | 713 | 962 | 103 | 10.71% | 27.21 |
| `rv:11.0` | 1346 | 1901 | 76 | 4.0% | 25.91 |
| `LG-D320 Build/KOT49I.V10a` | 47 | 71 | 61 | 85.92% | 78.36 |
| `SM-J700M Build/MMB29K` | 136 | 549 | 60 | 10.93% | 36.53 |
| `SM-J320M Build/LMY47V` | 44 | 171 | 57 | 33.33% | 47.13 |
| `KFFOWI Build/LVY48F` | 22 | 65 | 51 | 78.46% | 69.87 |
| `CRO-L03 Build/HUAWEICRO-L03` | 19 | 68 | 51 | 75.0% | 42.95 |
| `rv:58.0` | 188 | 269 | 49 | 18.22% | 36.15 |

## 3. Visualisation: Top High-Risk Shared-Device Cluster
![Suspicious Device Cluster](figures/06_suspicious_device_cluster.png)

## 4. Metric Relevance & Limitations
- **Degree Centrality:** Identifies devices shared across many accounts. However, high centrality alone does **not** prove fraud—generic labels (`Windows`, `iOS Device`, `MacOS`) naturally have high degree across legitimate users.
- **Connected Components:** Reveals isolated device-sharing rings vs. giant platform components.
- **Coverage Limitation:** Only ~24.4% of IEEE-CIS transactions include `transaction_identity` records; transactions without `device_info` cannot be linked via device edges.