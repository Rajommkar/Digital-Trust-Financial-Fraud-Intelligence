# Platform Limitations & Responsible Data Notes

1. **Relative Timestamps (`TransactionDT`):** IEEE-CIS provides relative seconds (`86,400` to `15,811,131`, ~182 days) rather than wall-clock calendar dates or timezones. Hourly patterns represent relative 24-hour cycles.
2. **Proxy Account Construction:** Because the dataset has no explicit `customer_id`, accounts are approximated via `proxy_account_id = card1 + addr1 + P_emaildomain`. Multiple individuals sharing a card bin, billing ZIP, and email domain (or missing `addr1`) may be grouped together.
3. **Exclusion of Anonymized `V1`–`V339` Features:** Dropping anonymized `V`-columns improves human-readable explainability for investigators at the cost of some raw predictive ceiling.
4. **Uncalibrated Probabilities:** Supervised models were trained with `class_weight="balanced"` to address the 3.5% fraud rate; predicted probabilities and composite `0–100` scores are **analytical prioritisation signals**, not calibrated probabilities or proof of fraud.
5. **Partial Identity Coverage:** Only `24.42%` (`144,233 / 590,540`) of transactions include `transaction_identity` records; device-sharing graph analysis only covers that subset, and high degree centrality on generic OS strings (`Windows`, `iOS Device`) does not indicate fraud.
6. **Decision-Support Scope:** All flagged transactions require human analyst review. This system is not an autonomous blocking engine.
