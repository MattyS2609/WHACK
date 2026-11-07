export type Position = "CM" | "CB" | "ST" | "LW" | "RB";

export type PlayerStats = {
  appearances: number;
  goals: number;
  assists: number;
  progressivePasses: number;
  duelsWon: number;
  xG: number;
};

export type Player = {
  id: string;
  name: string;
  initials: string;
  position: Position;
  age: number;
  club: string;
  league: string;
  value: number;
  score: number;
  trend: "up" | "steady";
  accent: string;
  stats: PlayerStats;
  strengths: string[];
  weaknesses: string[];
  risks: string[];
};

export type RecruitmentRequest = {
  club: string;
  position: Position;
  budget: number;
  maxAge: number;
  attributes: string[];
};

export const clubs = [
  { name: "Arsenal", short: "ARS", color: "#e34a4a", weakness: "Centre midfield" },
  { name: "Brentford", short: "BRE", color: "#ef8354", weakness: "Right back" },
  { name: "Brighton", short: "BHA", color: "#4b8fd7", weakness: "Striker" },
  { name: "Crystal Palace", short: "CRY", color: "#5b72b5", weakness: "Centre back" }
];

export const players: Player[] = [
  {
    id: "p1", name: "Arthur Vermeeren", initials: "AV", position: "CM", age: 19, club: "Atlético Madrid", league: "La Liga", value: 28500000, score: 92, trend: "up", accent: "#d7f0e2",
    stats: { appearances: 31, goals: 4, assists: 7, progressivePasses: 9.8, duelsWon: 62, xG: 3.2 },
    strengths: ["Progressive passing", "Scanning & awareness", "Press resistance"], weaknesses: ["Aerial duels", "Final-third output"], risks: ["Adaptation to Premier League tempo"]
  },
  {
    id: "p2", name: "Morten Frendrup", initials: "MF", position: "CM", age: 23, club: "Genoa", league: "Serie A", value: 19500000, score: 87, trend: "up", accent: "#e1e6fb",
    stats: { appearances: 34, goals: 3, assists: 5, progressivePasses: 7.4, duelsWon: 68, xG: 2.8 },
    strengths: ["Ball winning", "Counter-pressing", "Engine"], weaknesses: ["Long-range passing", "Creative volume"], risks: ["Limited Champions League experience"]
  },
  {
    id: "p3", name: "João Neves", initials: "JN", position: "CM", age: 20, club: "Paris Saint-Germain", league: "Ligue 1", value: 52000000, score: 85, trend: "steady", accent: "#fae7bc",
    stats: { appearances: 30, goals: 5, assists: 8, progressivePasses: 10.1, duelsWon: 65, xG: 4.1 },
    strengths: ["Technical security", "Defensive IQ", "Composure"], weaknesses: ["Physical ceiling", "Price premium"], risks: ["High acquisition cost"]
  },
  {
    id: "p4", name: "Lucas Bergvall", initials: "LB", position: "CM", age: 18, club: "Tottenham Hotspur", league: "Premier League", value: 18000000, score: 82, trend: "up", accent: "#f2dccf",
    stats: { appearances: 26, goals: 6, assists: 6, progressivePasses: 8.6, duelsWon: 54, xG: 4.8 },
    strengths: ["Carrying", "Chance creation", "Age profile"], weaknesses: ["Defensive positioning", "Consistency"], risks: ["Development timeline"]
  },
  {
    id: "p5", name: "Khephren Thuram", initials: "KT", position: "CM", age: 23, club: "Juventus", league: "Serie A", value: 32000000, score: 79, trend: "steady", accent: "#eadcf7",
    stats: { appearances: 29, goals: 6, assists: 4, progressivePasses: 8.1, duelsWon: 71, xG: 5.3 },
    strengths: ["Ball carrying", "Physicality", "Transition play"], weaknesses: ["Decision speed", "Tactical discipline"], risks: ["Role fit needs validation"]
  }
];

export async function fetchRecommendations(request: RecruitmentRequest): Promise<Player[]> {
  await new Promise((resolve) => setTimeout(resolve, 450));
  return players.filter((player) => player.position === request.position && player.age <= request.maxAge && player.value <= request.budget).sort((a, b) => b.score - a.score);
}

export async function generateScoutingReport(player: Player, request: RecruitmentRequest): Promise<string> {
  await new Promise((resolve) => setTimeout(resolve, 700));
  const statLine = `${player.stats.appearances} appearances, ${player.stats.goals} goals, ${player.stats.assists} assists, ${player.stats.progressivePasses} progressive passes per 90 and ${player.stats.duelsWon}% duels won`;
  return `${player.name} profiles as a ${player.position} who fits ${request.club}'s need for a high-impact ${request.position}. The recommendation is grounded in a ${player.score}/100 suitability score and this season's measured output: ${statLine}. Their estimated market value is ${formatMoney(player.value)}, which sits ${player.value <= request.budget ? "within" : "above"} the stated ${formatMoney(request.budget)} budget.\n\nThe clearest strengths are ${player.strengths.join(", ").toLowerCase()}. The main limitations to validate are ${player.weaknesses.join(", ").toLowerCase()}. Recruitment risk centres on ${player.risks.join(" and ").toLowerCase()}. At this price and age, the player could represent good value if the club is comfortable with those trade-offs and the role-specific fit is confirmed in live scouting.`;
}

export function formatMoney(value: number): string {
  return value >= 1000000 ? `€${(value / 1000000).toFixed(value % 1000000 === 0 ? 0 : 1)}m` : `€${Math.round(value / 1000)}k`;
}
