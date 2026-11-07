export type Position = string;

export type PlayerStats = {
  minutes_played: number | null;
  goals: number | null;
  assists: number | null;
};

export type Forecast = { seasons_ahead: number; median: number; low: number; high: number };
export type Destination = { club: string; window: number; compatibility: number; reason: string };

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
};

export type RecruitmentRequest = {
  club: string;
  position: Position;
  budget: number;
  maxAge: number;
  attributes: string[];
};

export type ResearchResult = {
  id: string;
  question: string;
  baseline_mae: number;
  challenger_mae: number;
  improvement_eur: number;
  ci_95: [number, number];
  seasons_won: string;
  p_adjusted: number;
  verdict: "real" | "lucky" | "inconclusive";
  explanation: string;
  outcome?: string;
};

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
  };
}

export async function searchPlayers(search = ""): Promise<Player[]> {
  return (await request<any[]>(`/players?search=${encodeURIComponent(search)}`)).map(toPlayer);
}

export async function getPlayer(id: string): Promise<Player> {
  return toPlayer(await request(`/players/${encodeURIComponent(id)}`));
}

export async function fetchForecast(id: string): Promise<{ forecasts: Forecast[]; evidence: string[]; confidence: string }> {
  return request(`/players/${encodeURIComponent(id)}/forecast`);
}

export async function fetchDestinations(id: string, window: number): Promise<{ destinations: Destination[] }> {
  return request(`/players/${encodeURIComponent(id)}/destinations?window=${window}`);
}

export async function fetchClubs(): Promise<string[]> {
  return request("/clubs");
}

export async function fetchClubNeeds(club: string): Promise<{ needs: string[]; positions: { position: string; players: number; need_level: string; reasons: string[] }[] }> {
  return request(`/clubs/${encodeURIComponent(club)}/needs`);
}

export async function fetchRecommendations(input: RecruitmentRequest): Promise<Player[]> {
  const body = await request<any>("/recommendations", { method: "POST", body: JSON.stringify({ club: input.club, position: input.position, budget: input.budget, max_age: input.maxAge, preferred_attributes: input.attributes }) });
  return (body.recommendations ?? []).map(toPlayer);
}

export async function analyseCustomPlayer(input: Record<string, unknown>): Promise<Player> {
  return toPlayer(await request("/custom-player/analyse", { method: "POST", body: JSON.stringify(input) }));
}

export async function fetchResearch(): Promise<ResearchResult[]> {
  return request("/research/report").then((body: any) => (body.results ?? body).map((result: any) => ({
    id: result.id, question: result.question, baseline_mae: result.metrics?.baseline_mae ?? result.baseline_mae,
    challenger_mae: result.metrics?.challenger_mae ?? result.challenger_mae,
    improvement_eur: result.metrics?.improvement_eur ?? result.improvement_eur,
    ci_95: result.metrics?.ci_95 ?? result.ci_95, seasons_won: result.seasons_won,
    p_adjusted: result.p_adjusted, verdict: result.verdict, explanation: result.explanation,
    outcome: result.outcome,
  })));
}

export async function proposeHypothesis(data: Record<string, unknown>): Promise<any> {
  return request("/assistant/hypotheses", { method: "POST", body: JSON.stringify({ data }) });
}

export async function runHypothesis(hypothesis: unknown): Promise<any> {
  return request("/research/run", { method: "POST", body: JSON.stringify(hypothesis) });
}

export async function fetchResearchAllowed(): Promise<{ models: string[]; features: string[] }> {
  return request("/research/allowed");
}

export async function summarizeResearch(data: unknown): Promise<string> {
  return request<{ text: string }>("/assistant/summary", { method: "POST", body: JSON.stringify({ data }) }).then((result) => result.text);
}

export async function generateScoutingReport(player: Player, input: RecruitmentRequest): Promise<string> {
  return request<{ text: string }>("/assistant/scouting-report", { method: "POST", body: JSON.stringify({ player, club: input.club }) }).then((result) => result.text);
}

export function formatMoney(value: number): string {
  return value >= 1000000 ? `€${(value / 1000000).toFixed(value % 1000000 === 0 ? 0 : 1)}m` : `€${Math.round(value / 1000)}k`;
}
