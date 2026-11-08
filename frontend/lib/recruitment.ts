// Club recruitment: the brief a club submits and the shortlist it gets back.
// Pure functions, unit-tested in recruitment.test.mjs (npm test).

export type ScoreBreakdown = { performance?: number; tactical_fit?: number; value_for_money?: number; age_potential?: number };

export type Recommendation = {
  id: string;
  name: string;
  age: number | null;
  position: string;
  club: string;
  predictedValue: number | null;
  marketValue: number | null;
  forecastGrowth: number | null;
  score: number;
  breakdown: ScoreBreakdown;
  stats: { minutes_played: number | null; goals: number | null; assists: number | null };
  strengths: string[];
  weaknesses: string[];
};

/** What the club asks for. The budget is entered in € millions. */
export type Brief = { club: string; position: string; budgetMillions: number; maxAge: number };

export const AGE_LIMITS = { min: 15, max: 45 };

export const BREAKDOWN_LABELS: Record<keyof ScoreBreakdown, string> = {
  performance: "Performance",
  tactical_fit: "Regular starter",
  value_for_money: "Value for money",
  age_potential: "Age and potential",
};

const numberOrNull = (value: unknown): number | null => {
  if (value === null || value === undefined || value === "") return null;
  const number = Number(value);
  return Number.isFinite(number) ? number : null;
};

/** One item of POST /recommendations' `recommendations` list. The name is in `player_name`. */
export function toRecommendation(raw: any): Recommendation {
  const stats = raw?.stats ?? {};
  return {
    id: String(raw?.player_id ?? ""),
    name: String(raw?.player_name ?? raw?.name ?? "Unknown player"),
    age: numberOrNull(raw?.age),
    position: String(raw?.position ?? "Unknown"),
    club: String(raw?.club ?? "Unknown"),
    predictedValue: numberOrNull(raw?.predicted_value),
    marketValue: numberOrNull(raw?.market_value),
    forecastGrowth: numberOrNull(raw?.forecast_growth_pct),
    score: numberOrNull(raw?.suitability_score) ?? 0,
    breakdown: raw?.score_breakdown ?? {},
    stats: { minutes_played: numberOrNull(stats.minutes_played), goals: numberOrNull(stats.goals), assists: numberOrNull(stats.assists) },
    strengths: Array.isArray(raw?.strengths) ? raw.strengths.map(String) : [],
    weaknesses: Array.isArray(raw?.weaknesses) ? raw.weaknesses.map(String) : [],
  };
}

/** A readable reason the brief cannot be sent, or null when it is valid. */
export function validateBrief(brief: Brief, positions: string[]): string | null {
  if (!brief.club) return "Choose a club.";
  if (positions.length && !positions.includes(brief.position)) return "Choose a position from the list.";
  if (!Number.isFinite(brief.budgetMillions) || brief.budgetMillions <= 0) return "Enter a budget above €0m.";
  if (!Number.isFinite(brief.maxAge) || brief.maxAge < AGE_LIMITS.min || brief.maxAge > AGE_LIMITS.max) {
    return `Enter a maximum age between ${AGE_LIMITS.min} and ${AGE_LIMITS.max}.`;
  }
  return null;
}

/** The JSON body for POST /recommendations (budget in euros). */
export function toRequestBody(brief: Brief) {
  return { club: brief.club, position: brief.position, budget: Math.round(brief.budgetMillions * 1_000_000), max_age: brief.maxAge };
}

/** One line saying which brief a shortlist answers. */
export function briefLabel(brief: Brief): string {
  return `${brief.position} for ${brief.club} · budget up to €${brief.budgetMillions}m · age ${brief.maxAge} or under`;
}
