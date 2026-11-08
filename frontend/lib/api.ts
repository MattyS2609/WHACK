export type Position = string;

export type PlayerStats = {
  minutes_played: number | null;
  goals: number | null;
  assists: number | null;
};

export type Forecast = { seasons_ahead: number; median: number; low: number; high: number };
export type Destination = { club: string; compatibility_score: number; score_breakdown: Record<string, number>; reasons: string[] };
export type DestinationWindow = { window: number; status: "ok" | "insufficient_data"; reason?: string; destinations: Destination[] };
export type ForecastResult = {
  status: "ok" | "insufficient_data"; current_value: number | null; forecasts: Forecast[];
  comparables: number; confidence: string; evidence: string[];
};
export type SeasonStat = { season: string; age: number | null; minutes_played: number | null; goals: number | null; assists: number | null; season_value: number | null };

export type Player = {
  id: string;
  name: string;
  initials: string;
  position: Position;
  age: number;
  club: string;
  league: string;
  value: number | null;
  predictedValue: number | null;
  errorBand: { lower: number; upper: number } | null;
  score: number;
  stats: PlayerStats;
  history: { date: string; value: number }[];
  forecasts: Forecast[];
  destinations: Destination[];
  strengths: string[];
  weaknesses: string[];
  seasonStats: SeasonStat[];
  forecastGrowth: number | null;
  model: string | null;
  modelNote: string | null;
  predictionAsOf: string | null;
};

export type CustomAnalysis = { player: Player; forecast: ForecastResult; windows: DestinationWindow[] };

export type RecruitmentRequest = {
  club: string;
  position: Position;
  budget: number;
  maxAge: number;
  attributes: string[];
};

export type { ResearchResult, ResearchReport } from "@/components/ResearchDetail";
export type { Brief, Recommendation } from "./recruitment";
import { toRecommendation, toRequestBody, type Brief, type Recommendation } from "./recruitment";
import type { ResearchReport, ResearchResult } from "@/components/ResearchDetail";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
export type DataMode = "live" | "demo";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || `Request failed (${response.status})`);
  return response.json() as Promise<T>;
}

export async function fetchDataMode(): Promise<DataMode> {
  const status = await request<{ mode: DataMode }>("/status");
  return status.mode;
}

function toPlayer(raw: any): Player {
  const numberOrNull = (value: unknown) => value === null || value === undefined ? null : Number(value);
  const errorBand = raw.historical_error_band;
  return {
    id: String(raw.player_id ?? raw.id), name: raw.name, initials: raw.name.split(/\s+/).map((part: string) => part[0]).join("").slice(0, 2).toUpperCase(),
    position: raw.position ?? "Unknown", age: Number(raw.age ?? 0), club: raw.club ?? "Unknown", league: raw.league ?? "Unknown",
    value: numberOrNull(raw.market_value ?? raw.value), predictedValue: numberOrNull(raw.predicted_value),
    errorBand: errorBand && { lower: Number(errorBand.lower), upper: Number(errorBand.upper) },
    score: Number(raw.suitability_score ?? raw.score ?? 0), stats: raw.stats ?? { minutes_played: null, goals: null, assists: null },
    history: raw.valuation_history ?? [], forecasts: raw.forecasts ?? [], destinations: raw.destinations ?? [],
    strengths: raw.strengths ?? [], weaknesses: raw.weaknesses ?? [],
    seasonStats: raw.season_stats ?? [], forecastGrowth: numberOrNull(raw.forecast_growth_pct),
    model: raw.model ?? null, modelNote: raw.note ?? null, predictionAsOf: raw.prediction_as_of ?? null,
  };
}

export async function searchPlayers(search = ""): Promise<Player[]> {
  return (await request<any[]>(`/players?search=${encodeURIComponent(search)}`)).map(toPlayer);
}

export async function getPlayer(id: string): Promise<Player> {
  return toPlayer(await request(`/players/${encodeURIComponent(id)}`));
}

export async function fetchForecast(id: string): Promise<ForecastResult> {
  return request(`/players/${encodeURIComponent(id)}/forecast`);
}

export async function fetchDestinations(id: string, window: number): Promise<DestinationWindow> {
  return request(`/players/${encodeURIComponent(id)}/destinations?window=${window}`);
}

export async function fetchPositions(): Promise<string[]> {
  return request("/positions");
}

export async function fetchClubs(): Promise<string[]> {
  return request("/clubs");
}

export async function fetchClubNeeds(club: string): Promise<{ needs: string[]; positions: { position: string; players: number; need_level: string; reasons: string[] }[] }> {
  return request(`/clubs/${encodeURIComponent(club)}/needs`);
}

/** Ranked targets for a club's brief. Recommendations have their own shape (`player_name`, score breakdown). */
export async function fetchRecommendations(brief: Brief): Promise<Recommendation[]> {
  const body = await request<any>("/recommendations", { method: "POST", body: JSON.stringify(toRequestBody(brief)) });
  return (body.recommendations ?? []).map(toRecommendation);
}

export async function analyseCustomPlayer(input: Record<string, unknown>): Promise<CustomAnalysis> {
  const raw = await request<any>("/custom-player/analyse", { method: "POST", body: JSON.stringify(input) });
  return { player: toPlayer(raw), forecast: raw.forecast, windows: raw.destination_windows ?? [] };
}

export async function fetchResearchReport(): Promise<ResearchReport> {
  const body = await request<any>("/research/report");
  return { results: body.results ?? [], best_model: body.best_model ?? null, limitations: body.limitations ?? [],
           error_findings: body.error_findings ?? [], consistency: body.consistency ?? null };
}

export async function fetchResearch(): Promise<ResearchResult[]> {
  return (await fetchResearchReport()).results;
}

export async function proposeHypothesis(data: Record<string, unknown>): Promise<any> {
  return request("/assistant/hypotheses", { method: "POST", body: JSON.stringify({ data }) });
}

export async function runHypothesis(hypothesis: unknown): Promise<any> {
  return request("/research/run", { method: "POST", body: JSON.stringify(hypothesis) });
}

export async function runHypothesisBatch(hypotheses: unknown[]): Promise<ResearchResult[]> {
  const body = await request<{ results: ResearchResult[] }>("/research/run-batch", { method: "POST", body: JSON.stringify({ hypotheses }) });
  return body.results;
}

export async function resetResearch(): Promise<{ archived_count: number; history_path: string | null; report: ResearchReport }> {
  const body = await request<{ archived_count: number; history_path: string | null; report: any }>("/research/reset", { method: "POST" });
  return { archived_count: body.archived_count, history_path: body.history_path, report: {
    results: body.report.results ?? [], best_model: body.report.best_model ?? null,
    limitations: body.report.limitations ?? [], error_findings: body.report.error_findings ?? [],
    consistency: body.report.consistency ?? null,
  } };
}

export type Combination = { parents: string[]; reason: string; result: ResearchResult | null; beats_best_parent: boolean };

export async function combineHypotheses(): Promise<Combination> {
  return request("/research/combine", { method: "POST" });
}

export async function fetchResearchAllowed(): Promise<{ models: string[]; features: string[] }> {
  return request("/research/allowed");
}

export async function summarizeResearch(data: unknown): Promise<string> {
  return request<{ text: string }>("/assistant/summary", { method: "POST", body: JSON.stringify({ data }) }).then((result) => result.text);
}

export async function generateScoutingReport(player: Player, input: RecruitmentRequest): Promise<string> {
  return request<{ text: string }>("/assistant/scouting-report", { method: "POST", body: JSON.stringify({ data: { player, club: input.club } }) }).then((result) => result.text);
}

export function formatMoney(value: number): string {
  return value >= 1000000 ? `€${(value / 1000000).toFixed(value % 1000000 === 0 ? 0 : 1)}m` : `€${Math.round(value / 1000)}k`;
}
