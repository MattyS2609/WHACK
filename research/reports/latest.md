# Research report: player valuation

Generated 2026-11-08T10:35:58+00:00. Research question: *How accurately can historical player performance and market-value trajectories predict current and future football player valuations?*

Data: 10,305 predictions for 4,384 players. Walk-forward test seasons: 2020/21, 2021/22, 2022/23, 2023/24; final confirmation season: 2024/25.

## Verdicts

| ID | Question | Verdict | Challenger improvement | 95% CI | Seasons won | Adjusted p |
| --- | --- | --- | --- | --- | --- | --- |
| H1 | Does a player's previous valuation predict their next value more accurately than performance statistics alone? | **real** | €5.15m | €4.87m to €5.43m | 4/4 | 0.011 |
| H2 | Does combining previous valuation with performance trends improve predictions over previous valuation alone? | **rejected** | -€38k | -€60k to -€18k | 1/4 | 1.000 |
| H3 | Is XGBoost more accurate than Random Forest for predicting player market values? | **real** | €72k | €54k to €90k | 4/4 | 0.011 |
| H4 | Do different player positions need different valuation models? | **rejected** | -€43k | -€61k to -€25k | 0/4 | 1.000 |
| H5 | Does knowing a player's age improve predictions of their future market value? | **real** | €99k | €81k to €116k | 4/4 | 0.011 |
| R1-forecast | Do similar-player forecasts predict value 1 season(s) ahead more accurately than assuming it stays the same? | **real** | €342k | €304k to €381k | 4/4 | 0.011 |
| R2-recommendations | Do recommended players gain more value over the next season than same-position players at a similar price? | **lucky** | €178k | -€1.39m to €1.80m | 2/4 | 1.000 |
| assistant-xgboost-1c9fed | Does the player's age at the start of the season add to the previous value? | **rejected** | -€49k | -€73k to -€26k | 1/4 | 1.000 |
| assistant-xgboost-f6b043 | Does the change in assists since last season add to the previous value? | **rejected** | -€131k | -€148k to -€115k | 0/4 | 1.000 |
| assistant-xgboost-b1bb18 | Does the change in minutes played since last season add to the previous value? | **rejected** | -€141k | -€158k to -€124k | 0/4 | 1.000 |
| assistant-xgboost-6b900e | Do current-season minutes, goals and assists add to the previous valuation? | **rejected** | -€134k | -€149k to -€118k | 0/4 | 1.000 |
| assistant-xgboost-dca96b | Do season-on-season performance trends add to the previous valuation? | **rejected** | -€134k | -€152k to -€117k | 0/4 | 1.000 |
| assistant-xgboost-cb8d6d | Does how old the last valuation is change its usefulness? | **rejected** | -€135k | -€151k to -€119k | 0/4 | 1.000 |
| assistant-xgboost-452850 | Does the player's current assists add to their previous market value? | **rejected** | -€117k | -€133k to -€102k | 0/4 | 1.000 |
| assistant-xgboost-c5c76e | Does the player's current goals add to their previous market value? | **rejected** | -€124k | -€138k to -€111k | 0/4 | 1.000 |
| assistant-random_forest-e9f230 | Can a random forest model beat a median heuristic using only the player's age and minutes played? | **real** | €1.03m | €813k to €1.23m | 4/4 | 0.011 |
| assistant-xgboost-126a01 | Does the league a player plays in add to the previous valuation? | **rejected** | -€122k | -€135k to -€109k | 0/4 | 1.000 |
| assistant-random_forest-7e481a | Does Random Forest make better use of age and minutes than the previous valuation alone? | **rejected** | -€163k | -€194k to -€131k | 0/4 | 1.000 |
| assistant-xgboost-b0bcee | Do performance statistics alone beat the median heuristic? | **real** | €2.18m | €1.94m to €2.40m | 4/4 | 0.011 |
| assistant-xgboost-89d2e6 | Can age and minutes played alone beat a basic median heuristic? | **real** | €1.63m | €1.43m to €1.82m | 4/4 | 0.011 |
| assistant-random_forest-a91529 | Can last season's minutes, goals and assists beat a basic median heuristic? | **lucky** | €219k | €7k to €434k | 3/4 | 0.392 |
| assistant-xgboost-669191 | Can league and age alone beat a basic median heuristic? | **real** | €1.13m | €955k to €1.30m | 4/4 | 0.011 |

For valuation comparisons, improvement is baseline MAE minus challenger MAE. External value-gain comparisons use challenger gain minus baseline gain. Positive improvement always favours the challenger.

### H1: Does a player's previous valuation predict their next value more accurately than performance statistics alone?

- Baseline: XGBoost (4 features), MAE €6.78m, RMSE €12.44m
- Challenger: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Real: the previous-valuation baseline beat XGBoost (4 features) by €5.15m per prediction on average (95% CI €4.87m to €5.43m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €7.39m, challenger €1.85m.

### H2: Does combining previous valuation with performance trends improve predictions over previous valuation alone?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (13 features), MAE €1.67m, RMSE €3.17m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (13 features) by €38k per prediction on average (95% CI -€60k to -€18k), better in 3/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding the other 12 features to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.79m.

### H3: Is XGBoost more accurate than Random Forest for predicting player market values?

- Baseline: Random Forest (13 features), MAE €1.74m, RMSE €3.34m
- Challenger: XGBoost (13 features), MAE €1.67m, RMSE €3.17m
- Real: XGBoost (13 features) beat Random Forest (13 features) by €72k per prediction on average (95% CI €54k to €90k), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €1.82m, challenger €1.79m.

### H4: Do different player positions need different valuation models?

- Baseline: XGBoost (13 features), MAE €1.67m, RMSE €3.17m
- Challenger: XGBoost (13 features, one model per position), MAE €1.71m, RMSE €3.33m
- Rejected: XGBoost (13 features) was more accurate than XGBoost (13 features, one model per position) by €43k per prediction on average (95% CI -€61k to -€25k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: keep XGBoost (13 features); XGBoost (13 features, one model per position) made predictions worse.
- Final season 2024/25 (confirmation only): baseline €1.79m, challenger €1.81m.

### H5: Does knowing a player's age improve predictions of their future market value?

- Baseline: XGBoost (12 features), MAE €1.77m, RMSE €3.38m
- Challenger: XGBoost (13 features), MAE €1.67m, RMSE €3.17m
- Real: XGBoost (13 features) beat XGBoost (12 features) by €99k per prediction on average (95% CI €81k to €116k), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €1.91m, challenger €1.79m.

### R1-forecast: Do similar-player forecasts predict value 1 season(s) ahead more accurately than assuming it stays the same?

- Metric: mae; positive improvement favours the challenger.
- Real: similar-player forecasts beat the unchanged-value baseline by €342k per prediction on average (95% CI €304k to €381k), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Significance method: One-sided paired permutation grouped by player, 2000 draws, seed 42
- External comparison: final-season and shuffled-target evidence not supplied.

### R2-recommendations: Do recommended players gain more value over the next season than same-position players at a similar price?

- Metric: mean_value_change_eur; positive improvement favours the challenger.
- Lucky: recommended players looked better than same-position price peers by €178k on average, but the 95% CI -€1.39m to €1.80m includes zero or less; it won only 2/4 test seasons (needs 3); after correcting for 22 hypotheses it is not significant (adjusted p = 1.000).
- Significance method: One-sided paired permutation grouped by player, 2000 draws, seed 42
- External comparison: final-season and shuffled-target evidence not supplied.

### assistant-xgboost-1c9fed: Does the player's age at the start of the season add to the previous value?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.68m, RMSE €3.17m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €49k per prediction on average (95% CI -€73k to -€26k), better in 3/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding age at season start to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.82m.

### assistant-xgboost-f6b043: Does the change in assists since last season add to the previous value?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.76m, RMSE €3.37m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €131k per prediction on average (95% CI -€148k to -€115k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding assists change to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.93m.

### assistant-xgboost-b1bb18: Does the change in minutes played since last season add to the previous value?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.77m, RMSE €3.35m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €141k per prediction on average (95% CI -€158k to -€124k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding minutes change to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.92m.

### assistant-xgboost-6b900e: Do current-season minutes, goals and assists add to the previous valuation?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (4 features), MAE €1.76m, RMSE €3.38m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (4 features) by €134k per prediction on average (95% CI -€149k to -€118k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding minutes played, goals and assists to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.92m.

### assistant-xgboost-dca96b: Do season-on-season performance trends add to the previous valuation?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (4 features), MAE €1.76m, RMSE €3.35m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (4 features) by €134k per prediction on average (95% CI -€152k to -€117k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding minutes change, goals change and assists change to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.93m.

### assistant-xgboost-cb8d6d: Does how old the last valuation is change its usefulness?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.76m, RMSE €3.40m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €135k per prediction on average (95% CI -€151k to -€119k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding previous valuation age days to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.93m.

### assistant-xgboost-452850: Does the player's current assists add to their previous market value?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.75m, RMSE €3.37m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €117k per prediction on average (95% CI -€133k to -€102k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding assists to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.95m.

### assistant-xgboost-c5c76e: Does the player's current goals add to their previous market value?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.75m, RMSE €3.37m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €124k per prediction on average (95% CI -€138k to -€111k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding goals to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.91m.

### assistant-random_forest-e9f230: Can a random forest model beat a median heuristic using only the player's age and minutes played?

- Baseline: the median baseline, MAE €8.96m, RMSE €17.70m
- Challenger: Random Forest (2 features), MAE €7.93m, RMSE €14.53m
- Real: Random Forest (2 features) beat the median baseline by €1.03m per prediction on average (95% CI €813k to €1.23m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €10.05m, challenger €8.74m.

### assistant-xgboost-126a01: Does the league a player plays in add to the previous valuation?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: XGBoost (2 features), MAE €1.75m, RMSE €3.36m
- Rejected: the previous-valuation baseline was more accurate than XGBoost (2 features) by €122k per prediction on average (95% CI -€135k to -€109k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding historical domestic competition id to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.93m.

### assistant-random_forest-7e481a: Does Random Forest make better use of age and minutes than the previous valuation alone?

- Baseline: the previous-valuation baseline, MAE €1.63m, RMSE €3.25m
- Challenger: Random Forest (3 features), MAE €1.79m, RMSE €3.42m
- Rejected: the previous-valuation baseline was more accurate than Random Forest (3 features) by €163k per prediction on average (95% CI -€194k to -€131k), better in 4/4 test seasons, and the gap is unlikely to be chance (adjusted p = 0.010 across 20 hypotheses). Takeaway: adding age at season start and minutes played to the previous valuation made predictions worse; keep the previous valuation.
- Final season 2024/25 (confirmation only): baseline €1.85m, challenger €1.92m.

### assistant-xgboost-b0bcee: Do performance statistics alone beat the median heuristic?

- Baseline: the median baseline, MAE €8.96m, RMSE €17.70m
- Challenger: XGBoost (4 features), MAE €6.78m, RMSE €12.44m
- Real: XGBoost (4 features) beat the median baseline by €2.18m per prediction on average (95% CI €1.94m to €2.40m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €10.05m, challenger €7.39m.

### assistant-xgboost-89d2e6: Can age and minutes played alone beat a basic median heuristic?

- Baseline: the median baseline, MAE €8.96m, RMSE €17.70m
- Challenger: XGBoost (2 features), MAE €7.33m, RMSE €13.78m
- Real: XGBoost (2 features) beat the median baseline by €1.63m per prediction on average (95% CI €1.43m to €1.82m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €10.05m, challenger €8.08m.

### assistant-random_forest-a91529: Can last season's minutes, goals and assists beat a basic median heuristic?

- Baseline: the median baseline, MAE €8.96m, RMSE €17.70m
- Challenger: Random Forest (3 features), MAE €8.74m, RMSE €15.10m
- Lucky: Random Forest (3 features) looked better than the median baseline by €219k on average, but after correcting for 22 hypotheses it is not significant (adjusted p = 0.392).
- Final season 2024/25 (confirmation only): baseline €10.05m, challenger €9.68m.

### assistant-xgboost-669191: Can league and age alone beat a basic median heuristic?

- Baseline: the median baseline, MAE €8.96m, RMSE €17.70m
- Challenger: XGBoost (2 features), MAE €7.82m, RMSE €14.70m
- Real: XGBoost (2 features) beat the median baseline by €1.13m per prediction on average (95% CI €955k to €1.30m), won 4/4 test seasons, and the gain is unlikely to be chance (adjusted p = 0.011 across 22 hypotheses).
- Final season 2024/25 (confirmation only): baseline €10.05m, challenger €8.36m.

## Most accurate approach

The previous-valuation baseline: walk-forward MAE €1.63m, final season MAE €1.85m. Lowest walk-forward MAE across all experiments; the final season was not used.

### Where it errs

**By position**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| Attack | 2,843 | €2.03m | €304k |
| Defender | 3,647 | €1.34m | €205k |
| Goalkeeper | 747 | €1.00m | €277k |
| Midfield | 3,065 | €1.75m | €199k |
| Missing | 3 | €300k | €300k |

**By value range**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| 0-1m | 1,742 | €177k | €146k |
| 1-5m | 3,860 | €676k | €416k |
| 20m+ | 1,517 | €4.91m | -€786k |
| 5-20m | 3,186 | €2.02m | €553k |

**By age band**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| 22-25 | 3,466 | €1.92m | -€2k |
| 26-30 | 3,755 | €1.41m | €926k |
| 31+ | 1,571 | €584k | €549k |
| unknown | 2 | €162k | €162k |
| up to 21 | 1,511 | €2.60m | -€1.26m |

**By league**

| Group | Rows | MAE | Mean error (bias) |
| --- | --- | --- | --- |
| ES1 | 1,771 | €1.78m | €533k |
| FR1 | 1,554 | €1.40m | €141k |
| GB1 | 1,780 | €2.58m | €364k |
| IT1 | 1,788 | €1.60m | €359k |
| L1 | 1,483 | €1.69m | €62k |
| NL1 | 1,268 | €715k | -€234k |
| unknown | 661 | €901k | €276k |

### Feature importance (MAE increase when shuffled)

| Feature | MAE increase |
| --- | --- |
| previous_market_value_in_eur | €13.85m |

## Consistency across hypotheses

All checks passed.

| Check | Result | Detail |
| --- | --- | --- |
| standard test seasons | pass | All 20 model hypotheses use 2020/21, 2021/22, 2022/23, 2023/24. |
| no duplicate configurations | pass | Every configuration was tested once. |
| outcomes match errors | pass | Every outcome agrees with its baseline and challenger MAEs. |
| shared experiments agree | pass | 21 distinct configurations, each with one walk-forward error across hypotheses. |
| same data snapshot | pass | Every model hypothesis used the same data snapshot. |
| single holm correction | pass | All 22 p-values are adjusted together (Holm). |

## Systematic errors

Where the best model's walk-forward errors concentrate (groups under 100 predictions are skipped).

- Errors are largest for value range 20m+: MAE €4.91m against €1.63m across all value ranges (1,517 predictions).
- The best model undervalued value range 20m+ by €786k on average (1,517 predictions).
- Errors are largest for age band up to 21: MAE €2.60m against €1.63m across all age bands (1,511 predictions).
- The best model undervalued age band up to 21 by €1.26m on average (1,511 predictions).
- Errors are largest for league GB1: MAE €2.58m against €1.68m across all leagues (1,780 predictions).
- The best model overvalued league ES1 by €533k on average (1,771 predictions).

## Limitations

- The target is the next recorded Transfermarkt valuation within 365 days of a season's cutoff: a crowd-sourced estimate, not a transfer fee.
- Domestic leagues: Premier League (GB1), La Liga (ES1), Serie A (IT1), Bundesliga (L1), Ligue 1 (FR1), Eredivisie (NL1). Continental and international games are kept for context only; players without a domestic league that season are grouped as 'unknown'.
- Position is the player's listed profile position, used to group errors and split H4's models; it may differ from the role they played in older seasons.
- Repeated observations of one player are correlated, so confidence intervals and the permutation test resample or swap whole players. The shuffled-target chance baseline shuffles within seasons and is descriptive only.
- Holm correction spans every hypothesis in this report, so adding hypotheses can change earlier verdicts.
- Model settings are fixed defaults, not tuned. A losing XGBoost or Random Forest result means these settings did not help, not that no model could.
- The final season is reported for confirmation only and was never used for any choice or verdict.
