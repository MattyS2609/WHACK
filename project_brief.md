# Football AI Researcher — Player Valuation & Transfer Intelligence

## Project Overview

An autonomous AI-powered football research and recruitment platform that investigates the relationships between player performance, market valuation and potential transfers across Europe's top five football leagues (the Premier League, La Liga, Serie A, Bundesliga and Ligue 1) plus the Eredivisie (see section 6).

The system analyses historical player statistics, previous valuations and performance trajectories to estimate current and future market values. It then identifies potentially suitable transfer destinations based on club finances, positional requirements and player characteristics.

Beyond making predictions, the platform operates as an **AI research assistant**, automatically experimenting with different machine learning models, evaluating predictions against unseen historical data, identifying weaknesses in its predictions and presenting evidence-based conclusions.

## 1. Current Player Market Valuation

The system estimates a player's current market value based on their performance, personal attributes and historical valuation data.

**Input features include:**
- Player age and position.
- Current club and league.
- Goals, assists and other available performance statistics.
- Position-specific attacking, defensive and creative metrics.
- Previous market valuations, where available.
- Historical changes in player performance and valuation.

Three competing prediction approaches are evaluated:

- **XGBoost Regressor:** Learns complex relationships between player characteristics, statistics and market valuations.
- **Random Forest Regressor:** Identifies non-linear patterns across player attributes and performance metrics.
- **Previous Valuation Baseline:** Uses the player's most recent recorded market valuation as a simple benchmark.

The system automatically evaluates these models and selects the best-performing approach using historical validation data.

## 2. Future Market Valuation Forecasting

Rather than attempting to predict a player's exact future statistics, the system estimates their potential future valuation based on their existing trajectory of development.

It analyses:

- Changes in performance across previous seasons.
- Historical market-value growth or decline.
- Age-related valuation patterns.
- Performance trends relative to statistically similar players.
- Historical development patterns of players with comparable profiles.

For example, if a 20-year-old midfielder has demonstrated consistent improvements in performance and market value across recent seasons, the system may identify comparable historical players and use their development patterns to estimate the midfielder's potential value one or two seasons later.

**Forecasting process:**

1. Analyse the player's available historical performance statistics.
2. Measure changes in performance and valuation over previous seasons.
3. Identify historically similar players and their subsequent valuations.
4. Use these historical trajectories to estimate possible market values over the next one to three seasons.
5. Present estimates alongside uncertainty measures and supporting evidence.

The system does not generate predicted future goals, assists or other match statistics. Instead, it predicts future market values directly from currently available information and historical trends.

## 3. Intelligent Transfer Destination Matching

The platform identifies suitable transfer destinations by comparing player characteristics against club requirements and financial constraints.

**Club factors:**
- Estimated transfer budget.
- Positions requiring reinforcement.
- Existing squad composition, where data is available.
- Historical recruitment behaviour.
- Preferred player profiles.

**Player factors:**
- Current market valuation.
- Predicted future valuation.
- Age and position.
- Historical performance statistics.
- Development trajectory.

The platform generates ranked transfer recommendations using a compatibility score combining affordability, positional suitability and player development potential.

Recommendations are based on estimated suitability, not confirmed interest from clubs.

## 4. Current and Future Transfer Opportunities

The system uses its player valuation forecasts to investigate how transfer opportunities could change over multiple transfer windows.

For example:

A 21-year-old forward currently valued at €12 million might be identified as a suitable signing for a mid-table Premier League club.

Based on historical development patterns, the system could estimate a possible valuation of €25 million two seasons later, identifying larger clubs as potential future destinations.

This allows the application to explore:
- Which clubs could afford a player in the next transfer window.
- Which clubs are currently the strongest matches for a player's characteristics.
- How future valuation changes could alter the player's potential transfer market.
- Which players could represent promising long-term recruitment opportunities.

These forecasts are conditional on assumptions about future club needs and finances.

## 5. Autonomous AI Research and Experimentation

The central research component investigates which features, models and historical trends are most useful for estimating player valuations.

Rather than relying on a single manually selected model, the system conducts repeatable experiments.

### Research Stage 1 — Hypothesis Generation

The system defines testable research questions, such as:

- Does a player's previous valuation predict current value more accurately than performance statistics alone?
- Does combining historical valuation and performance trends improve future predictions?
- Is XGBoost more accurate than Random Forest for predicting player market values?
- Do different player positions require different valuation models?
- Does player age significantly influence future valuation growth?

### Research Stage 2 — Model Experimentation

The research engine trains and evaluates multiple candidate models and configurations.

Experiments may vary:
- Machine learning algorithm.
- Selected input features.
- Historical seasons considered.
- Hyperparameters.
- Player-position-specific models.
- Whether previous valuations are included.

Each experiment records its configuration and predictive performance.

### Research Stage 3 — Testing Against Unseen Data

The system evaluates predictions using historical data that was not used to train the models.

For example:

A model trained using data available up to the end of the 2022/23 season could be tested against player valuations from 2023/24, using only information available at the original prediction date.

The model makes predictions without access to the true target valuations. Once those predictions are generated, the research engine compares them against the recorded historical values.

Evaluation metrics include:
- Mean Absolute Error (MAE).
- Root Mean Squared Error (RMSE).
- Error by player position.
- Error by valuation range.
- Model performance relative to the previous-valuation baseline.

This provides measurable evidence of how reliably each model performs on previously unseen historical examples.

### Research Stage 4 — Error Analysis

The system examines where predictions were inaccurate and attempts to identify systematic weaknesses.

For example, it might discover:
- Significant overvaluation of older players.
- Large prediction errors for particularly expensive players.
- Poorer accuracy for defenders than attackers.
- Limited improvements from adding certain performance features.

These findings can guide additional experiments, such as changing feature selection, adjusting hyperparameters or training specialised models.

### Research Stage 5 — Research Conclusions

The system produces a research report containing:
- The hypotheses investigated.
- Models and configurations tested.
- Comparative evaluation results.
- The best-performing approach.
- Common prediction errors.
- Feature importance and relevant historical trends.
- Limitations and potential improvements.

This turns the application from a simple valuation tool into an experimental research platform capable of investigating its own predictive performance.

## 6. Data Scope and Quality

The dataset is restricted to players from Europe's top five leagues plus the
Eredivisie:

- Premier League
- La Liga
- Serie A
- Bundesliga
- Ligue 1
- Eredivisie

The dataset also retains the agreed continental and international competitions
CL, EL, USC, FIWC and EURO for cross-competition context. For FIWC and EURO,
only quarter-finals, semi-finals and finals are included.

The system uses only statistics and attributes actually available in the dataset.

The dataset includes minutes played where the source provides it. Missing or
invalid minutes remain unknown; the system does not infer them or treat them as
observed zeroes.

Data preprocessing includes:
- Handling missing statistical values.
- Maintaining consistent feature definitions.
- Identifying incomplete or unreliable records.
- Separating training and evaluation data chronologically.
- Preventing future information from leaking into historical predictions.
- Tracking player performance and valuations across seasons.

If the dataset does not contain sufficient historical records for a player, the application should report reduced confidence rather than fabricate missing performance information.

## 7. Web Application

The user interacts with the research system through a web-based dashboard.

### Player Valuation Dashboard

Search for players and view:
- Current predicted market value.
- Historical valuations.
- Available historical performance statistics.
- Performance and valuation trajectories.
- Predicted market values over the next one to three seasons.
- Potential transfer destinations.

### Club Recruitment Dashboard

Select a club and explore potential transfer targets based on:
- Transfer budget.
- Position.
- Age.
- Market valuation.
- Historical performance.
- Predicted development in market value.

### Custom Player Analysis

Enter the available statistics of a player not included in the training dataset.

The system estimates:
1. Current market valuation.
2. Potential future valuations based on historical trajectory.
3. Suitable clubs for the next transfer window.
4. Potential transfer destinations in subsequent windows.

### AI Research Dashboard

Displays the experiments conducted by the research engine, including:
- Competing model performance.
- Research hypotheses.
- Experiment configurations.
- Evaluation metrics.
- Common prediction errors.
- Feature importance.
- Research findings and conclusions.

## 8. Intended Outcome

The final system combines football recruitment analytics with automated machine learning experimentation.

Its primary research question is:

**"How accurately can historical player performance and market-value trajectories predict current and future football player valuations, and how can these predictions inform realistic transfer recommendations?"**

The platform addresses this question by training competing models, testing hypotheses, evaluating predictions on unseen historical data, analysing mistakes and presenting evidence-based findings.

The result is an AI researcher that both generates football market predictions and investigates the reliability of the methods producing them.
