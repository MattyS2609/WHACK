import type { ReactNode } from "react";

export type ResearchSeason = {
  season: string;
  baseline_mae?: number;
  challenger_mae?: number;
  improvement_eur?: number;
  challenger_won: boolean;
  observations?: number;
};

export type ResearchResult = {
  id: string;
  question: string;
  metric?: "mae" | "mean_value_change_eur";
  baseline_mae?: number;
  challenger_mae?: number;
  improvement_eur: number;
  ci_95: [number, number];
  seasons_won: string;
  seasons_won_count?: number;
  test_seasons_count?: number;
  p_value?: number;
  p_adjusted: number;
  verdict: "real" | "lucky" | "rejected" | "inconclusive";
  outcome?: "challenger_better" | "baseline_better" | "no_clear_difference";
  explanation: string;
  per_season?: ResearchSeason[];
  chance_baseline?: { mean_eur: number; p95_eur: number; note: string } | null;
  final_holdout?: { season: string; baseline_mae: number; challenger_mae: number; improvement_eur: number; note: string } | null;
  p_value_method?: string;
  duplicate_of?: string;
  requested_id?: string;
};

export type ResearchBestModel = {
  label: string;
  selected_by: string;
  breakdowns: Record<string, Record<string, { rows: number; mae_eur: number; mean_error_eur: number }>>;
  feature_importance: { feature: string; mae_increase_eur: number }[];
};

export type ConsistencyCheck = { name: string; passed: boolean; detail: string };

export type ErrorFinding = { dimension: string; group: string; kind: string; rows: number; value_eur: number; text: string };

export type ResearchReport = {
  results: ResearchResult[];
  best_model: ResearchBestModel | null;
  limitations: string[];
  error_findings?: ErrorFinding[];
  consistency?: { ok: boolean; checks: ConsistencyCheck[] } | null;
};

export type ResearchDetailProps = {
  result?: ResearchResult | null;
  bestModel?: ResearchBestModel | null;
  limitations?: string[];
  loading?: boolean;
  error?: string | null;
};

const euro = (value: number | undefined) => value === undefined || !Number.isFinite(value)
  ? "Not supplied" : new Intl.NumberFormat("en-GB", { style: "currency", currency: "EUR", maximumFractionDigits: 0 }).format(value);

function EvidenceTable({ caption, columns, children }: { caption: string; columns: string[]; children: ReactNode }) {
  return <div className="overflow-x-auto"><table className="w-full text-left text-sm">
    <caption className="py-3 text-left font-medium text-forest">{caption}</caption>
    <thead><tr>{columns.map(column => <th className="border-b border-line px-3 py-2" scope="col" key={column}>{column}</th>)}</tr></thead>
    <tbody className="[&_td]:px-3 [&_td]:py-2 [&_th]:px-3 [&_th]:py-2">{children}</tbody>
  </table></div>;
}

/** Developer 4 mounts this with one result and the report's best_model/limitations. */
export default function ResearchDetail({ result, bestModel, limitations = [], loading = false, error }: ResearchDetailProps) {
  if (loading) return <p role="status" className="py-4 text-muted">Loading research evidence…</p>;
  if (error) return <p role="alert" className="py-4 text-red-800">Research evidence could not be loaded: {error}</p>;
  if (!result) return <p className="py-4 text-muted">No research evidence available yet.</p>;
  const outcome = { challenger_better: "Challenger better", baseline_better: "Baseline better", no_clear_difference: "No clear difference" };
  return <section aria-label={`Evidence for ${result.id}`} className="space-y-5 rounded-xl border border-line bg-white p-5 text-sm">
    <div><h3>Evidence for {result.id}</h3><p className="mt-2">Outcome: {result.outcome ? outcome[result.outcome] : "Not supplied"}. Seasons won: {result.seasons_won}.</p>
      <p className="mt-2 text-muted">{result.explanation}</p>
      <p className="mt-2">Positive improvement favours the challenger. Metric: {result.metric === "mean_value_change_eur" ? "mean value gain" : "mean absolute error reduction"}.</p>
    </div>
    {result.per_season?.length ? <EvidenceTable caption="Walk-forward test seasons" columns={["Season", "Baseline MAE", "Challenger MAE", "Improvement", "Challenger won"]}>
      {result.per_season.map(row => <tr key={row.season}><th scope="row">{row.season}</th><td>{euro(row.baseline_mae)}</td><td>{euro(row.challenger_mae)}</td><td>{euro(row.improvement_eur ?? (row.baseline_mae !== undefined && row.challenger_mae !== undefined ? row.baseline_mae - row.challenger_mae : undefined))}</td><td>{row.challenger_won ? "Yes" : "No"}</td></tr>)}
    </EvidenceTable> : <p>Per-season evidence not supplied.</p>}
    <div><h4 className="font-medium">Chance baseline</h4>{result.chance_baseline ? <><p>Shuffled-target mean: {euro(result.chance_baseline.mean_eur)}; 95th percentile: {euro(result.chance_baseline.p95_eur)}.</p><p className="text-muted">{result.chance_baseline.note}</p></> : <p>Shuffled-target comparison not supplied.</p>}
      {result.p_value_method && <p>Significance method: {result.p_value_method}</p>}
    </div>
    <div><h4 className="font-medium">Final season — confirmation only</h4>{result.final_holdout ? <><p>{result.final_holdout.season}: baseline MAE {euro(result.final_holdout.baseline_mae)}, challenger MAE {euro(result.final_holdout.challenger_mae)}, improvement {euro(result.final_holdout.improvement_eur)}.</p><p className="text-muted">{result.final_holdout.note}</p></> : <p>Final-season evidence not supplied.</p>}</div>
    {bestModel ? <div className="space-y-4"><h4 className="font-medium">Report’s best valuation model: {bestModel.label}</h4><p className="text-muted">{bestModel.selected_by}</p>
      {Object.entries(bestModel.breakdowns).length ? Object.entries(bestModel.breakdowns).map(([group, rows]) => <EvidenceTable key={group} caption={`Errors by ${group.replaceAll("_", " ")}`} columns={["Group", "Predictions", "MAE", "Mean error (bias)"]}>
        {Object.entries(rows).map(([label, row]) => <tr key={label}><th scope="row">{label}</th><td>{row.rows.toLocaleString("en-GB")}</td><td>{euro(row.mae_eur)}</td><td>{euro(row.mean_error_eur)}</td></tr>)}
      </EvidenceTable>) : <p>Error breakdowns not supplied.</p>}
      {bestModel.feature_importance.length ? <EvidenceTable caption="Feature importance: MAE increase when shuffled" columns={["Feature", "MAE increase"]}>{bestModel.feature_importance.map(row => <tr key={row.feature}><th scope="row">{row.feature.replaceAll("_", " ")}</th><td>{euro(row.mae_increase_eur)}</td></tr>)}</EvidenceTable> : <p>Permutation feature importance is not available for this model.</p>}
    </div> : <p>Best-model details not supplied.</p>}
    {limitations.length > 0 && <div><h4 className="font-medium">Limitations</h4><ul className="mt-2 list-disc space-y-1 pl-5 text-muted">{limitations.map(item => <li key={item}>{item}</li>)}</ul></div>}
  </section>;
}
