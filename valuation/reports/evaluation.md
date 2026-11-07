# Valuation evaluation status

Real-data validation completed on 7 November 2026. See
[the evaluation results](../../docs/pipeline-validation.md) for data counts,
chronological splits, candidate comparison and held-out metrics.

XGBoost was selected. Final-test MAE was EUR 7.80m and WAPE 69.49%; the four-feature
model is an evaluated baseline with substantial error, not a reliable pricing tool.

That run used temporary storage and retained no trained model. For a persistent
artifact, run `python -m data.data_pipeline --download` followed by
`python -m valuation.train_model` from the repository root. Review the resulting
`valuation/saved_model.evaluation.json` before using predictions.
