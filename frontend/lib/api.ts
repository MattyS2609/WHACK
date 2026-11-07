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
  value: number;
  predictedValue: number;
  errorBand: { lower: number; upper: number };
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
};

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const MOCK = process.env.NEXT_PUBLIC_MOCK_MODE !== "false";

const mockPlayers: Player[] = [
  {
    id: "1", name: "Arthur Vermeeren", initials: "AV", position: "Central Midfield", age: 19, club: "Atlético Madrid", league: "La Liga",
    value: 28500000, predictedValue: 30100000, errorBand: { lower: 22000000, upper: 38000000 }, score: 92,
    stats: { minutes_played: 2410, goals: 4, assists: 7 }, history: [{ date: "2022-08-01", value: 7000000 }, { date: "2023-08-01", value: 28500000 }],
    forecasts: [{ seasons_ahead: 1, median: 36000000, low: 25000000, high: 49000000 }, { seasons_ahead: 2, median: 42000000, low: 26000000, high: 61000000 }, { seasons_ahead: 3, median: 45000000, low: 24000000, high: 72000000 }],
    destinations: [{ club: "Arsenal", window: 0, compatibility: 88, reason: "Fits the central midfield need and estimated budget." }, { club: "Brighton", window: 1, compatibility: 81, reason: "Strong development fit at the next window." }],
    strengths: ["Young age profile", "Strong measured output"], weaknesses: ["Forecast uncertainty is material"],
  },
  {
    id: "2", name: "Morten Frendrup", initials: "MF", position: "Defensive Midfield", age: 23, club: "Genoa", league: "Serie A",
    value: 19500000, predictedValue: 21000000, errorBand: { lower: 15000000, upper: 28000000 }, score: 87,
    stats: { minutes_played: 2760, goals: 3, assists: 5 }, history: [{ date: "2023-08-01", value: 12000000 }, { date: "2024-08-01", value: 19500000 }],
    forecasts: [{ seasons_ahead: 1, median: 23000000, low: 16000000, high: 33000000 }, { seasons_ahead: 2, median: 25000000, low: 15000000, high: 39000000 }, { seasons_ahead: 3, median: 26000000, low: 13000000, high: 44000000 }],
    destinations: [{ club: "Brentford", window: 0, compatibility: 84, reason: "Affordable defensive midfield target." }],
    strengths: ["High minutes sample", "Defensive midfield fit"], weaknesses: ["Limited historical valuations"],
  },
];

export const clubs = ["Arsenal", "Brentford", "Brighton", "Crystal Palace"];

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_URL}${path}`, { ...init, headers: { "Content-Type": "application/json", ...init?.headers } });
  if (!response.ok) throw new Error((await response.json().catch(() => null))?.detail || `Request failed (${response.status})`);
  return response.json() as Promise<T>;
}

function toPlayer(raw: any): Player {
  return {
    id: String(raw.player_id ?? raw.id), name: raw.name, initials: raw.name.split(/\s+/).map((part: string) => part[0]).join("").slice(0, 2).toUpperCase(),
    position: raw.position ?? "Unknown", age: Number(raw.age ?? 0), club: raw.club ?? "Unknown", league: raw.league ?? "Unknown",
    value: Number(raw.market_value ?? raw.value ?? 0), predictedValue: Number(raw.predicted_value ?? raw.market_value ?? 0),
    errorBand: raw.historical_error_band ?? { lower: Number(raw.market_value ?? 0), upper: Number(raw.market_value ?? 0) },
    score: Number(raw.suitability_score ?? raw.score ?? 0), stats: raw.stats ?? { minutes_played: null, goals: null, assists: null },
    history: raw.valuation_history ?? [], forecasts: raw.forecasts ?? [], destinations: raw.destinations ?? [],
    strengths: raw.strengths ?? [], weaknesses: raw.weaknesses ?? [],
  };
}

export async function searchPlayers(search = ""): Promise<Player[]> {
  if (MOCK) return mockPlayers.filter((player) => player.name.toLowerCase().includes(search.toLowerCase()));
  return (await request<any[]>(`/players?search=${encodeURIComponent(search)}`)).map(toPlayer);
}

export async function getPlayer(id: string): Promise<Player> {
  if (MOCK) return mockPlayers.find((player) => player.id === id) ?? mockPlayers[0];
  return toPlayer(await request(`/players/${encodeURIComponent(id)}`));
}

export async function fetchRecommendations(input: RecruitmentRequest): Promise<Player[]> {
  if (MOCK) return mockPlayers.filter((player) => player.position === input.position && player.age <= input.maxAge && player.value <= input.budget);
  const body = await request<any>("/recommendations", { method: "POST", body: JSON.stringify({ club: input.club, position: input.position, budget: input.budget, max_age: input.maxAge, preferred_attributes: input.attributes }) });
  return (body.recommendations ?? []).map(toPlayer);
}

export async function analyseCustomPlayer(input: Record<string, unknown>): Promise<Player> {
  if (MOCK) return { ...mockPlayers[0], id: "custom", name: String(input.name || "Custom player"), age: Number(input.age || 21) };
  return toPlayer(await request("/custom-player/analyse", { method: "POST", body: JSON.stringify(input) }));
}

export async function fetchResearch(): Promise<ResearchResult[]> {
  if (MOCK) return [{ id: "H3", question: "Is XGBoost more accurate than Random Forest?", baseline_mae: 2100000, challenger_mae: 1950000, improvement_eur: 150000, ci_95: [-40000, 330000], seasons_won: "2/3", p_adjusted: 0.16, verdict: "lucky", explanation: "Better on average, but the confidence interval crosses zero after correction." }];
  return request("/research/report").then((body: any) => body.results ?? body);
}

export async function generateScoutingReport(player: Player, input: RecruitmentRequest): Promise<string> {
  if (MOCK) return `${player.name} is a ${player.position} option for ${input.club}. Measured output: ${player.stats.minutes_played ?? "unknown"} minutes, ${player.stats.goals ?? "unknown"} goals and ${player.stats.assists ?? "unknown"} assists. Opinion: the profile merits further role-fit scouting.`;
  return request<{ text: string }>("/assistant/scouting-report", { method: "POST", body: JSON.stringify({ player, club: input.club }) }).then((result) => result.text);
}

export function formatMoney(value: number): string {
  return value >= 1000000 ? `€${(value / 1000000).toFixed(value % 1000000 === 0 ? 0 : 1)}m` : `€${Math.round(value / 1000)}k`;
}
