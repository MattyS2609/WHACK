"use client";

import { useEffect, useState, type ReactNode } from "react";
import {
  analyseCustomPlayer, fetchClubNeeds, fetchClubs, fetchDataMode, fetchDestinations,
  fetchForecast, fetchRecommendations, fetchResearch, formatMoney, getPlayer,
  fetchResearchAllowed, proposeHypothesis, runHypothesis, searchPlayers, summarizeResearch,
  type DataMode, type Player, type RecruitmentRequest, type ResearchResult,
} from "@/lib/api";

type View = "valuation" | "recruitment" | "custom" | "research";
const card = "rounded-2xl border border-line bg-white p-5 shadow-sm";
const errorText = (error: unknown) => error instanceof Error ? error.message : "Request failed";
function Money({ value }: { value: number | null }) { return <>{value === null ? "Not available" : formatMoney(value)}</>; }
function Metric({ label, value }: { label: string; value: ReactNode }) { return <div><p className="text-xs text-muted">{label}</p><p className="mt-1 font-bold">{value}</p></div>; }

function PlayerCard({ player, onSelect }: { player: Player; onSelect: () => void }) {
  return <button onClick={onSelect} className={`${card} w-full text-left transition hover:-translate-y-0.5 hover:shadow-md`}>
    <p className="font-bold">{player.name}</p><p className="text-sm text-muted">{player.position} · {player.club}</p>
    <div className="mt-5 grid grid-cols-2 gap-3 text-sm"><div><p className="text-xs text-muted">Predicted value</p><p className="font-bold"><Money value={player.predictedValue} /></p></div><div><p className="text-xs text-muted">Age</p><p className="font-bold">{player.age}</p></div></div>
  </button>;
}

function Valuation({ player, setPlayer }: { player: Player | null; setPlayer: (player: Player) => void }) {
  const [query, setQuery] = useState(""); const [players, setPlayers] = useState<Player[]>([]);
  const [forecast, setForecast] = useState<any>(null); const [destinations, setDestinations] = useState<any[]>([]);
  const [window, setWindow] = useState(0); const [error, setError] = useState("");
  useEffect(() => { searchPlayers(query).then(setPlayers).catch((e) => setError(errorText(e))); }, [query]);
  const playerId = player?.id;
  useEffect(() => {
    if (!playerId) return;
    setError(""); setForecast(null); setDestinations([]);
    Promise.all([getPlayer(playerId), fetchForecast(playerId), fetchDestinations(playerId, window)])
      .then(([profile, next, places]) => { setPlayer({ ...profile, forecasts: next.forecasts }); setForecast(next); setDestinations(places.destinations); })
      .catch((e) => setError(errorText(e)));
  }, [playerId, window, setPlayer]);
  return <section><div className="mb-6 flex flex-col justify-between gap-4 md:flex-row md:items-end"><div><p className="eyebrow">Player valuation</p><h1>Know the value behind the name.</h1></div><input aria-label="Search players" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search players..." className="rounded-xl border border-line bg-white px-4 py-3 outline-none focus:border-forest" /></div>
    {error && <p role="alert" className="mb-4 text-red-700">{error}</p>}<div className="grid gap-5 lg:grid-cols-[320px_1fr]"><div className="space-y-3">{players.map((item) => <PlayerCard key={item.id} player={item} onSelect={() => setPlayer(item)} />)}{!players.length && <p className="text-muted">No players found.</p>}</div>
      {player ? <div className="space-y-5"><div className={card}><p className="eyebrow">Selected profile</p><h2>{player.name}</h2><p className="mt-1 text-muted">{player.age} · {player.position} · {player.club}</p><div className="mt-6 grid gap-4 sm:grid-cols-3"><Metric label="Predicted value" value={<Money value={player.predictedValue} />} /><Metric label="Error band" value={player.errorBand ? `${formatMoney(player.errorBand.lower)}–${formatMoney(player.errorBand.upper)}` : "Not available"} /><Metric label="Measured output" value={`${player.stats.goals ?? "—"} goals · ${player.stats.assists ?? "—"} assists`} /></div></div>
        <div className={card}><h3>Value history & forecast</h3>{forecast ? <div className="mt-4 space-y-2">{[...player.history.map((p) => `${p.date}: ${formatMoney(p.value)}`), ...forecast.forecasts.map((p: any) => `${p.seasons_ahead} seasons: ${formatMoney(p.low)}–${formatMoney(p.high)} (median ${formatMoney(p.median)})`)].map((item) => <p key={item} className="text-sm">{item}</p>)}</div> : <p className="mt-4 text-muted">Loading forecast…</p>}</div>
        <div className={card}><div className="flex flex-wrap gap-2">{[0, 1, 2].map((item) => <button key={item} onClick={() => setWindow(item)} className={`rounded-lg px-3 py-2 text-sm ${window === item ? "bg-forest text-white" : "bg-paper"}`}>Window {item}</button>)}</div>{destinations.length ? <div className="mt-4 space-y-3">{destinations.map((destination) => <div key={destination.club}><p className="font-bold">{destination.club}</p><p className="text-sm text-muted">{destination.reasons?.join(" ")}</p></div>)}</div> : <p className="mt-4 text-muted">No destination data available.</p>}</div>
      </div> : <div className={`${card} grid min-h-64 place-items-center text-center text-muted`}>Select a player to inspect their value history and forecast.</div>}</div>
  </section>;
}

function Recruitment() {
  const [clubs, setClubs] = useState<string[]>([]); const [results, setResults] = useState<Player[]>([]); const [needs, setNeeds] = useState<any>(null); const [error, setError] = useState(""); const [loading, setLoading] = useState(false);
  const [request, setRequest] = useState<RecruitmentRequest>({ club: "", position: "Central Midfield", budget: 35000000, maxAge: 25, attributes: [] });
  useEffect(() => { fetchClubs().then((items) => { setClubs(items); if (items[0]) setRequest((old) => ({ ...old, club: items[0] })); }).catch((e) => setError(errorText(e))); }, []);
  useEffect(() => { if (request.club) fetchClubNeeds(request.club).then(setNeeds).catch((e) => setError(errorText(e))); }, [request.club]);
  async function submit(event: React.FormEvent) { event.preventDefault(); setLoading(true); setError(""); try { setResults(await fetchRecommendations(request)); } catch (e) { setError(errorText(e)); } finally { setLoading(false); } }
  return <section><p className="eyebrow">Club recruitment</p><h1>Turn a squad need into a shortlist.</h1>{error && <p role="alert" className="mt-4 text-red-700">{error}</p>}<form onSubmit={submit} className={`${card} mt-6 grid gap-4 md:grid-cols-4`}><label>Club<select value={request.club} onChange={(e) => setRequest({ ...request, club: e.target.value })}>{clubs.map((club) => <option key={club}>{club}</option>)}</select></label><label>Position<input value={request.position} onChange={(e) => setRequest({ ...request, position: e.target.value })} /></label><label>Budget (€)<input type="number" value={request.budget} onChange={(e) => setRequest({ ...request, budget: Number(e.target.value) })} /></label><label>Max age<input type="number" value={request.maxAge} onChange={(e) => setRequest({ ...request, maxAge: Number(e.target.value) })} /></label><button className="rounded-xl bg-forest px-4 py-3 font-bold text-white md:col-span-4" disabled={loading}>{loading ? "Ranking… this can take a minute" : "Rank targets"}</button></form>
    {needs && <div className={`${card} mt-6`}><h2>Squad needs</h2><p className="mt-2">{needs.needs?.join(", ") || "No urgent needs."}</p>{needs.positions?.filter((item: any) => item.need_level !== "none").map((item: any) => <p key={item.position} className="mt-2 text-sm"><strong>{item.position}</strong>: {item.reasons.join(" ")}</p>)}</div>}
    <div className="mt-6 grid gap-4 md:grid-cols-2">{results.map((item) => <div key={item.id} className={card}><PlayerCard player={item} onSelect={() => undefined} />{item.strengths.concat(item.weaknesses).map((reason) => <p key={reason} className="mt-2 text-sm text-muted">{reason}</p>)}</div>)}{!loading && !results.length && <p className="text-muted">Run a brief to see ranked targets and their reasons.</p>}</div></section>;
}

function Custom() {
  const [player, setPlayer] = useState<Player | null>(null); const [error, setError] = useState(""); const [loading, setLoading] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) { event.preventDefault(); setLoading(true); setError(""); const values = Object.fromEntries(new FormData(event.currentTarget)); try { setPlayer(await analyseCustomPlayer({ ...values, age: Number(values.age), minutes_played: Number(values.minutes_played), goals: Number(values.goals), assists: Number(values.assists) })); } catch (e) { setError(errorText(e)); } finally { setLoading(false); } }
  return <section><p className="eyebrow">Custom player analysis</p><h1>Test a profile before you scout it.</h1>{error && <p role="alert" className="mt-4 text-red-700">{error}</p>}<form onSubmit={submit} className={`${card} mt-6 grid gap-4 md:grid-cols-2`}>{["name", "age", "position", "minutes_played", "goals", "assists"].map((field) => <label key={field}>{field.replaceAll("_", " ")}<input name={field} required={field !== "position"} defaultValue={field === "position" ? "Central Midfield" : ""} /></label>)}<button disabled={loading} className="rounded-xl bg-forest px-4 py-3 font-bold text-white md:col-span-2">{loading ? "Analysing…" : "Analyse profile"}</button></form>{player && <div className={`${card} mt-6`}><h2>{player.name}</h2><div className="mt-4 grid gap-4 sm:grid-cols-2"><Metric label="Predicted value" value={<Money value={player.predictedValue} />} /><Metric label="Error band" value={player.errorBand ? `${formatMoney(player.errorBand.lower)}–${formatMoney(player.errorBand.upper)}` : "Not available"} /></div></div>}</section>;
}

function Research() {
  const [results, setResults] = useState<ResearchResult[]>([]); const [error, setError] = useState(""); const [summary, setSummary] = useState(""); const [running, setRunning] = useState(false);
  useEffect(() => { fetchResearch().then(setResults).catch((e) => setError(errorText(e))); }, []);
  async function runAssistant() { setRunning(true); setError(""); try { const allowed = await fetchResearchAllowed(); const features = ["previous_value", "age_at_season_start"].filter((item) => allowed.features.includes(item)); const model = Math.random() < 0.1 ? "random_forest" : "xgboost"; if (!allowed.models.includes(model)) throw new Error(`${model === "xgboost" ? "XGBoost" : "Random Forest"} is not available in the backend environment.`); const proposed = await proposeHypothesis({ question: "Do the supplied features improve valuation?", model, features }); const hypothesis = proposed.hypotheses[0]; const result = await runHypothesis(hypothesis); setResults((old) => [...old, result]); setSummary(await summarizeResearch(result)); } catch (e) { setError(errorText(e)); } finally { setRunning(false); } }
  return <section><p className="eyebrow">AI research</p><h1>Evidence, not just predictions.</h1>{error && <p role="alert" className="mt-4 text-red-700">{error}</p>}<div className="mt-6 space-y-4">{results.map((result) => <article key={result.id} className={card}><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-xs font-bold text-muted">{result.id}</p><h2 className="text-xl">{result.question}</h2></div><span className="rounded-full bg-mint px-3 py-1 text-xs font-bold">{result.verdict}</span></div><div className="mt-5 grid gap-4 sm:grid-cols-4"><Metric label="Baseline MAE" value={<Money value={result.baseline_mae} />} /><Metric label="Challenger MAE" value={<Money value={result.challenger_mae} />} /><Metric label="Seasons won" value={result.seasons_won} /><Metric label="Outcome" value={result.outcome ?? "Not reported"} /></div><p className="mt-4 text-sm text-muted">{result.explanation}</p></article>)}</div><button onClick={runAssistant} disabled={running} className="mt-6 rounded-xl bg-forest px-4 py-3 font-bold text-white">{running ? "Running research…" : "Ask the assistant to test a hypothesis"}</button>{summary && <div className={`${card} mt-5`}><h2>Assistant summary</h2><p className="mt-2">{summary}</p></div>}</section>;
}

export default function Home() {
  const [view, setView] = useState<View>("valuation"); const [player, setPlayer] = useState<Player | null>(null); const [dataMode, setDataMode] = useState<DataMode>("demo");
  useEffect(() => { fetchDataMode().then(setDataMode).catch(() => undefined); }, []);
  return <main className="min-h-screen"><header className="border-b border-line bg-white"><div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5"><strong className="text-xl tracking-tight text-forest">scoutly</strong><span className="text-sm text-muted">{dataMode === "live" ? "Live data" : "Demo data"}</span></div></header><div className="mx-auto flex max-w-7xl gap-8 px-5 py-8"><nav className="hidden w-48 shrink-0 space-y-2 md:block">{([["valuation", "Player valuation"], ["recruitment", "Club recruitment"], ["custom", "Custom analysis"], ["research", "AI research"]] as [View, string][]).map(([id, label]) => <button key={id} onClick={() => setView(id)} className={`w-full rounded-xl px-3 py-3 text-left text-sm font-bold ${view === id ? "bg-forest text-white" : "text-muted hover:bg-white"}`}>{label}</button>)}</nav><div className="min-w-0 flex-1">{view === "valuation" && <Valuation player={player} setPlayer={setPlayer} />}{view === "recruitment" && <Recruitment />}{view === "custom" && <Custom />}{view === "research" && <Research />}</div></div></main>;
}
