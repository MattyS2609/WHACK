import { test } from "node:test";
import assert from "node:assert/strict";
import { briefLabel, toRecommendation, toRequestBody, validateBrief } from "../.unit-build/recruitment.mjs";

// The shape POST /recommendations returns (copied from the real API).
const RAW = {
  player_id: 571149, player_name: "Gjivai Zechiël", age: 21, position: "Central Midfield", club: "FC Utrecht",
  predicted_value: 10000000, market_value: 10000000, forecast_growth_pct: 30.0, suitability_score: 89,
  score_breakdown: { performance: 95, tactical_fit: 97, value_for_money: 65, age_potential: 90 },
  stats: { minutes_played: 3327, goals: 8, assists: 8 },
  strengths: ["Regular starter: 3,327 minutes played"], weaknesses: ["Small sample"],
};
const POSITIONS = ["Goalkeeper", "Central Midfield"];
const BRIEF = { club: "Arsenal FC", position: "Central Midfield", budgetMillions: 40, maxAge: 28 };

test("maps a recommendation, reading the player's name from player_name", () => {
  const item = toRecommendation(RAW);
  assert.equal(item.name, "Gjivai Zechiël");
  assert.equal(item.id, "571149");
  assert.equal(item.score, 89);
  assert.deepEqual(item.breakdown, RAW.score_breakdown);
  assert.equal(item.forecastGrowth, 30);
  assert.deepEqual(item.strengths, RAW.strengths);
  assert.deepEqual(item.weaknesses, RAW.weaknesses);
});

test("missing optional fields become null or empty instead of crashing", () => {
  const item = toRecommendation({ player_id: 1, player_name: "Only Name" });
  assert.equal(item.predictedValue, null);
  assert.equal(item.forecastGrowth, null);
  assert.deepEqual(item.strengths, []);
  assert.deepEqual(item.stats, { minutes_played: null, goals: null, assists: null });
  assert.equal(toRecommendation({ player_id: 2 }).name, "Unknown player");
});

test("validates the brief before it is sent", () => {
  assert.equal(validateBrief(BRIEF, POSITIONS), null);
  assert.match(validateBrief({ ...BRIEF, club: "" }, POSITIONS), /club/i);
  assert.match(validateBrief({ ...BRIEF, position: "Sweeper" }, POSITIONS), /position/i);
  assert.match(validateBrief({ ...BRIEF, budgetMillions: 0 }, POSITIONS), /budget/i);
  assert.match(validateBrief({ ...BRIEF, budgetMillions: Number.NaN }, POSITIONS), /budget/i);
  assert.match(validateBrief({ ...BRIEF, maxAge: 0 }, POSITIONS), /age/i);
  assert.match(validateBrief({ ...BRIEF, maxAge: 60 }, POSITIONS), /age/i);
});

test("sends the budget in euros and labels the brief", () => {
  assert.deepEqual(toRequestBody(BRIEF), { club: "Arsenal FC", position: "Central Midfield", budget: 40000000, max_age: 28 });
  assert.equal(briefLabel(BRIEF), "Central Midfield for Arsenal FC · budget up to €40m · age 28 or under");
});
