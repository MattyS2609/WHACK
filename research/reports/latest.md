# Research report: player valuation

Generated 2026-11-08T00:06:56+00:00. Research question: *How accurately can historical player performance and market-value trajectories predict current and future football player valuations?*

Data: 10,191 predictions for 4,515 players. Walk-forward test seasons: 2020/21, 2021/22, 2022/23, 2023/24; final confirmation season: 2024/25.

## Verdicts

| ID | Question | Verdict | Challenger improvement | 95% CI | Seasons won | Adjusted p |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | Does a player's previous valuation predict their next value more accurately than performance statistics alone? | **real** | €5.55m | €5.26m to €5.87m | 4/4 | 0.008 |
| H2 | Does combining previous valuation with performance trends improve predictions over previous valuation alone? | **inconclusive** | -€35k | -€57k to -€15k | 1/4 | 1.000 |
| H3 | Is XGBoost more accurate than Random Forest for predicting player market values? | **real** | €60k | €43k to €77k | 4/4 | 0.008 |
| H4 | Do different player positions need different valuation models? | **inconclusive** | -€38k | -€60k to -€19k | 0/4 | 1.000 |
| H5 | Does knowing a player's age improve predictions of their future market value? | **real** | €97k | €79k to €116k | 4/4 | 0.008 |
| assistant-1 | Do the supplied features improve valuation? | **inconclusive** | -€7.21m | -€7.63m to -€6.82m | 0/4 | 1.000 |
| assistant-xgboost-126a01 | Does the league a player plays in add to the previous valuation? | **inconclusive** | -€120k | -€133k to -€108k | 0/4 | 1.000 |
| assistant-xgboost-1c9fed | Does this configuration improve MAE? | **inconclusive** | -€47k | -€72k to -€25k | 1/4 | 1.000 |
| assistant-xgboost-6b900e | Do current-season minutes, goals and assists add to the previous valuation? | **inconclusive** | -€128k | -€146k to -€112k | 0/4 | 1.000 |
| assistant-xgboost-a031e6 | Find a valuation approach that can beat a simple heuristic. | **real** | €7.12m | €6.67m to €7.61m | 4/4 | 0.008 |
| assistant-xgboost-a4c505 | Find a valuation approach that can beat a simple heuristic. | **real** | €7.11m | €6.66m to €7.60m | 4/4 | 0.008 |
| assistant-xgboost-b0bcee | Do performance statistics alone beat the median heuristic? | **real** | €1.69m | €1.46m to €1.92m | 4/4 | 0.008 |
| assistant-xgboost-cb8d6d | Does how old the last valuation is change its usefulness? | **inconclusive** | -€131k | -€149k to -€115k | 0/4 | 1.000 |
| assistant-xgboost-dca96b | Do season-on-season performance trends add to the previous valuation? | **inconclusive** | -€137k | -€156k to -€121k | 0/4 | 1.000 |
| R1-forecast | Do similar-player forecasts predict value 1 season(s) ahead more accurately than assuming it stays the same? | **real** | €319k | €279k to €360k | 4/4 | 0.008 |
| R2-recommendations | Do recommended players gain more value over the next season than same-position players at a similar price? | **lucky** | €636k | -€907k to €2.28m | 3/4 | 1.000 |

For valuation comparisons, improvement is baseline MAE minus challenger MAE. External value-gain comparisons use challenger gain minus baseline gain. Positive improvement always favours the challenger.

### H1: Does a player's previous valuation predict their next value more accurately than performance statistics alone?

- Baseline: XGBoost (4 features), MAE €7.09m, RMSE €13.02m
- Challenger: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Real: the previous-valuation baseline beat XGBoost (4 features) by €5.55m per prediction on average (95% CI €5.26m to €5.87m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Final season 2024/25 (confirmation only): baseline €7.74m, challenger €1.73m.

### H2: Does combining previous valuation with performance trends improve predictions over previous valuation alone?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: XGBoost (13 features), MAE €1.57m, RMSE €3.09m
- Not supported: the previous-valuation baseline was more accurate than XGBoost (13 features) by €35k per prediction (95% CI -€57k to -€15k); XGBoost (13 features) won 1/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.69m.

### H3: Is XGBoost more accurate than Random Forest for predicting player market values?

- Baseline: Random Forest (13 features), MAE €1.63m, RMSE €3.24m
- Challenger: XGBoost (13 features), MAE €1.57m, RMSE €3.09m
- Real: XGBoost (13 features) beat Random Forest (13 features) by €60k per prediction on average (95% CI €43k to €77k), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.69m.

### H4: Do different player positions need different valuation models?

- Baseline: XGBoost (13 features), MAE €1.57m, RMSE €3.09m
- Challenger: XGBoost (13 features, one model per position), MAE €1.61m, RMSE €3.25m
- Not supported: XGBoost (13 features) was more accurate than XGBoost (13 features, one model per position) by €38k per prediction (95% CI -€60k to -€19k); XGBoost (13 features, one model per position) won 0/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.69m, challenger €1.69m.

### H5: Does knowing a player's age improve predictions of their future market value?

- Baseline: XGBoost (12 features), MAE €1.67m, RMSE €3.31m
- Challenger: XGBoost (13 features), MAE €1.57m, RMSE €3.09m
- Real: XGBoost (13 features) beat XGBoost (12 features) by €97k per prediction on average (95% CI €79k to €116k), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Final season 2024/25 (confirmation only): baseline €1.79m, challenger €1.69m.

### assistant-1: Do the supplied features improve valuation?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: Random Forest (1 features), MAE €8.75m, RMSE €15.78m
- Not supported: the previous-valuation baseline was more accurate than Random Forest (1 features) by €7.21m per prediction (95% CI -€7.63m to -€6.82m); Random Forest (1 features) won 0/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €9.65m.

### assistant-xgboost-126a01: Does the league a player plays in add to the previous valuation?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: XGBoost (2 features), MAE €1.66m, RMSE €3.29m
- Not supported: the previous-valuation baseline was more accurate than XGBoost (2 features) by €120k per prediction (95% CI -€133k to -€108k); XGBoost (2 features) won 0/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.82m.

### assistant-xgboost-1c9fed: Does this configuration improve MAE?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: XGBoost (2 features), MAE €1.59m, RMSE €3.10m
- Not supported: the previous-valuation baseline was more accurate than XGBoost (2 features) by €47k per prediction (95% CI -€72k to -€25k); XGBoost (2 features) won 1/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.71m.

### assistant-xgboost-6b900e: Do current-season minutes, goals and assists add to the previous valuation?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: XGBoost (4 features), MAE €1.67m, RMSE €3.31m
- Not supported: the previous-valuation baseline was more accurate than XGBoost (4 features) by €128k per prediction (95% CI -€146k to -€112k); XGBoost (4 features) won 0/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.79m.

### assistant-xgboost-a031e6: Find a valuation approach that can beat a simple heuristic.

- Baseline: the median baseline, MAE €8.78m, RMSE €17.68m
- Challenger: XGBoost (1 features), MAE €1.65m, RMSE €3.28m
- Real: XGBoost (1 features) beat the median baseline by €7.12m per prediction on average (95% CI €6.67m to €7.61m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Final season 2024/25 (confirmation only): baseline €9.93m, challenger €1.80m.

### assistant-xgboost-a4c505: Find a valuation approach that can beat a simple heuristic.

- Baseline: the median baseline, MAE €8.78m, RMSE €17.68m
- Challenger: XGBoost (4 features), MAE €1.67m, RMSE €3.31m
- Real: XGBoost (4 features) beat the median baseline by €7.11m per prediction on average (95% CI €6.66m to €7.60m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Final season 2024/25 (confirmation only): baseline €9.93m, challenger €1.79m.

### assistant-xgboost-b0bcee: Do performance statistics alone beat the median heuristic?

- Baseline: the median baseline, MAE €8.78m, RMSE €17.68m
- Challenger: XGBoost (4 features), MAE €7.09m, RMSE €13.02m
- Real: XGBoost (4 features) beat the median baseline by €1.69m per prediction on average (95% CI €1.46m to €1.92m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Final season 2024/25 (confirmation only): baseline €9.93m, challenger €7.74m.

### assistant-xgboost-cb8d6d: Does how old the last valuation is change its usefulness?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: XGBoost (2 features), MAE €1.67m, RMSE €3.34m
- Not supported: the previous-valuation baseline was more accurate than XGBoost (2 features) by €131k per prediction (95% CI -€149k to -€115k); XGBoost (2 features) won 0/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.81m.

### assistant-xgboost-dca96b: Do season-on-season performance trends add to the previous valuation?

- Baseline: the previous-valuation baseline, MAE €1.54m, RMSE €3.19m
- Challenger: XGBoost (4 features), MAE €1.68m, RMSE €3.29m
- Not supported: the previous-valuation baseline was more accurate than XGBoost (4 features) by €137k per prediction (95% CI -€156k to -€121k); XGBoost (4 features) won 0/4 test seasons.
- Final season 2024/25 (confirmation only): baseline €1.73m, challenger €1.81m.

### R1-forecast: Do similar-player forecasts predict value 1 season(s) ahead more accurately than assuming it stays the same?

- Metric: mae; positive improvement favours the challenger.
- Real: similar-player forecasts beat the unchanged-value baseline by €319k per prediction on average (95% CI €279k to €360k), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.008 across 16 hypotheses).
- Significance method: One-sided paired permutation grouped by player, 2000 draws, seed 42
- External comparison: final-season and shuffled-target evidence not supplied.

### R2-recommendations: Do recommended players gain more value over the next season than same-position players at a similar price?

- Metric: mean_value_change_eur; positive improvement favours the challenger.
- Lucky: recommended players looked better than same-position price peers by €636k on average, but the 95% CI -€907k to €2.28m includes zero or less; after correcting for 16 hypotheses it is not significant (adjusted p = 1.000).
- Significance method: One-sided paired permutation grouped by player, 2000 draws, seed 42
- External comparison: final-season and shuffled-target evidence not supplied.

## Most accurate approach

The previous-valuation baseline: walk-forward MAE €1.54m, final season MAE €1.73m. Lowest walk-forward MAE across all experiments; the final season was not used.

### Where it errs

**By position**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| Attack | 2,896 | €1.90m | €240k |
| Defender | 3,595 | €1.25m | €222k |
| Goalkeeper | 726 | €946k | €247k |
| Midfield | 2,971 | €1.68m | €145k |
| Missing | 3 | €300k | €300k |

**By value range**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| 0-1m | 2,256 | €154k | €110k |
| 1-5m | 3,599 | €662k | €366k |
| 20m+ | 1,440 | €4.92m | -€781k |
| 5-20m | 2,896 | €2.03m | €573k |

**By age band**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| 22-25 | 3,494 | €1.74m | -€7k |
| 26-30 | 3,678 | €1.35m | €881k |
| 31+ | 1,515 | €568k | €537k |
| unknown | 2 | €162k | €162k |
| up to 21 | 1,502 | €2.50m | -€1.28m |

**By league**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| ES1 | 1,776 | €1.79m | €532k |
| FR1 | 1,561 | €1.40m | €138k |
| GB1 | 1,779 | €2.59m | €365k |
| L1 | 1,497 | €1.70m | €65k |
| NL1 | 1,271 | €723k | -€238k |
| PO1 | 1,416 | €618k | -€115k |
| unknown | 891 | €1.57m | €742k |

### Feature importance (MAE increase when shuffled)

| Feature | MAE increase |
| --- | --- |
| previous_market_value_in_eur | €13.64m |

## Consistency across hypotheses

All checks passed.

| Check | Result | Detail |
| --- | --- | --- |
| standard test seasons | pass | All 14 model hypotheses use 2020/21, 2021/22, 2022/23, 2023/24. |
| no duplicate configurations | pass | Every configuration was tested once. |
| outcomes match errors | pass | Every outcome agrees with its baseline and challenger MAEs. |
| shared experiments agree | pass | 14 distinct configurations, each with one walk-forward error across hypotheses. |
| same data snapshot | pass | Every model hypothesis used the same data snapshot. |
| single holm correction | pass | All 16 p-values are adjusted together (Holm). |

## Systematic errors

Where the best model's walk-forward errors concentrate (groups under 100 predictions are skipped).

- Errors are largest for value range 20m+: MAE €4.92m against €1.54m across all value ranges (1,440 predictions).
- The best model undervalued value range 20m+ by €781k on average (1,440 predictions).
- Errors are largest for age band up to 21: MAE €2.50m against €1.54m across all age bands (1,502 predictions).
- The best model undervalued age band up to 21 by €1.28m on average (1,502 predictions).
- Errors are largest for league GB1: MAE €2.59m against €1.54m across all leagues (1,779 predictions).
- The best model overvalued league ES1 by €532k on average (1,776 predictions).

## Limitations

- The target is the next recorded Transfermarkt valuation within 365 days of a season's cutoff: a crowd-sourced estimate, not a transfer fee.
- Leagues are those produced by the data pipeline (GB1, ES1, L1, FR1, NL1, PO1); Serie A is not included.
- Position is the player's listed profile position, used to group errors and split H4's models; it may differ from the role they played in older seasons.
- Repeated observations of one player are correlated, so confidence intervals and the permutation test resample or swap whole players. The shuffled-target chance baseline shuffles within seasons and is descriptive only.
- Holm correction spans every hypothesis in this report, so adding hypotheses can change earlier verdicts.
- Model settings are fixed defaults, not tuned. A losing XGBoost or Random Forest result means these settings did not help, not that no model could.
- The final season is reported for confirmation only and was never used for any choice or verdict.
