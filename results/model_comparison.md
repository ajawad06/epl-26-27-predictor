# Match-outcome model comparison (test = 2024/25 + 2025/26, 760 matches)

| Model | Val log-loss | Accuracy | Macro-F1 | Log-loss | RPS | Draws predicted |
|---|---|---|---|---|---|---|
| Baseline: base rates |  | 0.417 | 0.196 | 1.0823 | 0.2317 | 0 |
| Logistic Regression **(chosen)** | 0.9459 | 0.492 | 0.367 | 1.0104 | 0.2067 | 0 |
| Decision Tree | 0.9645 | 0.501 | 0.369 | 1.0369 | 0.2133 | 0 |
| Random Forest | 0.9538 | 0.500 | 0.371 | 1.0176 | 0.2085 | 0 |
| XGBoost | 0.9538 | 0.496 | 0.369 | 1.0191 | 0.2085 | 1 |
| LightGBM | 0.9556 | 0.496 | 0.369 | 1.0203 | 0.2087 | 1 |
| Benchmark: Bet365 odds |  | 0.514 | 0.385 | 0.9947 | 0.2015 | 0 |

Lower is better for log-loss and RPS; higher for accuracy and macro-F1.
The model is chosen on validation log-loss, because the season simulation
needs well-calibrated probabilities, not just the most likely outcome.
