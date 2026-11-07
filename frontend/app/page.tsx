"use client";

import { useEffect, useState } from "react";
import { analyseCustomPlayer, fetchRecommendations, fetchResearch, formatMoney, getPlayer, searchPlayers, type Player, type RecruitmentRequest, type ResearchResult } from "@/lib/api";

type View = "valuation" | "recruitment" | "custom" | "research";

const card = "rounded-2xl border border-line bg-white p-5 shadow-sm";

function Money({ value }: { value: number }) { return <>{formatMoney(value)}</>; }

function PlayerCard({ player, onSelect }: { player: Player; onSelect: () => void }) {
  return <button onClick={onSelect} className={`${card} w-full text-left transition hover:-translate-y-0.5 hover:shadow-md`}>
    <div className="flex items-start justify-between"><div><p className="font-bold">{player.name}</p><p className="text-sm text-muted">{player.position} · {player.club}</p></div><span className="rounded-full bg-mint px-2 py-1 text-xs font-bold">{player.score}/100</span></div>
    <div className="mt-5 grid grid-cols-2 gap-3 text-sm"><div><p className="text-xs text-muted">Predicted value</p><p className="font-bold"><Money value={player.predictedValue} /></p></div><div><p className="text-xs text-muted">Age</p><p className="font-bold">{player.age}</p></div></div>
  </button>;
}

function Valuation({ player, setPlayer }: { player: Player | null; setPlayer: (player: Player) => void }) {
  const [query, setQuery] = useState("");
  const [players, setPlayers] = useState<Player[]>([]);
  useEffect(() => { searchPlayers(query).then(setPlayers).catch(() => setPlayers([])); }, [query]);
  return <section><div className="mb-6 flex flex-col justify-between gap-4 md:flex-row md:items-end"><div><p className="eyebrow">Player valuation</p><h1>Know the value behind the name.</h1></div><input aria-label="Search players" value={query} onChange={(event) => setQuery(event.target.value)} placeholder="Search players..." className="rounded-xl border border-line bg-white px-4 py-3 outline-none focus:border-forest" /></div>
    <div className="grid gap-5 lg:grid-cols-[320px_1fr]"><div className="space-y-3">{players.map((item) => <PlayerCard key={item.id} player={item} onSelect={() => setPlayer(item)} />)}</div>{player ? <div className="space-y-5"><div className={card}><p className="eyebrow">Selected profile</p><h2>{player.name}</h2><p className="mt-1 text-muted">{player.age} · {player.position} · {player.club}</p><div className="mt-6 grid gap-4 sm:grid-cols-3"><Metric label="Predicted value" value={<Money value={player.predictedValue} />} /><Metric label="Error band" value={`${formatMoney(player.errorBand.lower)}–${formatMoney(player.errorBand.upper)}`} /><Metric label="Measured output" value={`${player.stats.goals ?? "—"} goals · ${player.stats.assists ?? "—"} assists`} /></div></div><div className={card}><h3>Value history & forecast</h3><div className="mt-5 flex items-end gap-2">{[...player.history.map((point) => point.value), ...player.forecasts.map((point) => point.median)].map((value, index) => <div key={`${value}-${index}`} className="flex-1 text-center text-xs text-muted"><div className="mx-auto w-full rounded-t bg-forest" style={{ height: `${Math.max(18, Math.min(150, value / 400000))}px` }} /><span className="mt-2 block">{index < player.history.length ? "History" : `+${index - player.history.length + 1}y`}</span></div>)}</div></div></div> : <div className={`${card} grid min-h-64 place-items-center text-center text-muted`}>Select a player to inspect their value history and forecast.</div>}</div>
  </section>;
}

function Metric({ label, value }: { label: string; value: React.ReactNode }) { return <div><p className="text-xs text-muted">{label}</p><p className="mt-1 font-bold">{value}</p></div>; }

function Recruitment() {
  const [request, setRequest] = useState<RecruitmentRequest>({ club: "Arsenal", position: "Central Midfield", budget: 35000000, maxAge: 25, attributes: [] });
  const [results, setResults] = useState<Player[]>([]);
  const [loading, setLoading] = useState(false);
  async function submit(event: React.FormEvent) { event.preventDefault(); setLoading(true); try { setResults(await fetchRecommendations(request)); } finally { setLoading(false); } }
  return <section><p className="eyebrow">Club recruitment</p><h1>Turn a squad need into a shortlist.</h1><form onSubmit={submit} className={`${card} mt-6 grid gap-4 md:grid-cols-4`}><label>Club<input value={request.club} onChange={(event) => setRequest({ ...request, club: event.target.value })} /></label><label>Position<input value={request.position} onChange={(event) => setRequest({ ...request, position: event.target.value })} /></label><label>Budget (€)<input type="number" value={request.budget} onChange={(event) => setRequest({ ...request, budget: Number(event.target.value) })} /></label><label>Max age<input type="number" value={request.maxAge} onChange={(event) => setRequest({ ...request, maxAge: Number(event.target.value) })} /></label><button className="rounded-xl bg-forest px-4 py-3 font-bold text-white md:col-span-4" disabled={loading}>{loading ? "Ranking..." : "Rank targets"}</button></form><div className="mt-6 grid gap-4 md:grid-cols-2">{results.map((player) => <PlayerCard key={player.id} player={player} onSelect={() => undefined} />)}{!loading && results.length === 0 && <p className="text-muted">Run a brief to see ranked targets and their reasons.</p>}</div></section>;
}

function Custom() {
  const [player, setPlayer] = useState<Player | null>(null);
  async function submit(event: React.FormEvent<HTMLFormElement>) { event.preventDefault(); const values = Object.fromEntries(new FormData(event.currentTarget)); setPlayer(await analyseCustomPlayer({ ...values, age: Number(values.age), minutes_played: Number(values.minutes_played), goals: Number(values.goals), assists: Number(values.assists) })); }
  return <section><p className="eyebrow">Custom player analysis</p><h1>Test a profile before you scout it.</h1><form onSubmit={submit} className={`${card} mt-6 grid gap-4 md:grid-cols-2`}>{["name", "age", "position", "minutes_played", "goals", "assists"].map((field) => <label key={field}>{field.replaceAll("_", " ")}<input name={field} required={field !== "position"} defaultValue={field === "position" ? "Central Midfield" : ""} /></label>)}<button className="rounded-xl bg-forest px-4 py-3 font-bold text-white md:col-span-2">Analyse profile</button></form>{player && <div className={`${card} mt-6`}><h2>{player.name}</h2><div className="mt-4 grid gap-4 sm:grid-cols-3"><Metric label="Predicted value" value={<Money value={player.predictedValue} />} /><Metric label="Error band" value={`${formatMoney(player.errorBand.lower)}–${formatMoney(player.errorBand.upper)}`} /><Metric label="Forecast" value={player.forecasts.length ? `${formatMoney(player.forecasts[0].median)} in 1 season` : "Not available"} /></div></div>}</section>;
}

function Research() {
  const [results, setResults] = useState<ResearchResult[]>([]);
  useEffect(() => { fetchResearch().then(setResults).catch(() => setResults([])); }, []);
  return <section><p className="eyebrow">AI research</p><h1>Evidence, not just predictions.</h1><div className="mt-6 space-y-4">{results.map((result) => <article key={result.id} className={card}><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-xs font-bold text-muted">{result.id}</p><h2 className="text-xl">{result.question}</h2></div><span className={`rounded-full px-3 py-1 text-xs font-bold ${result.verdict === "real" ? "bg-mint text-forest" : result.verdict === "lucky" ? "bg-[#fff0c7] text-[#815b00]" : "bg-paper text-muted"}`}>{result.verdict}</span></div><div className="mt-5 grid gap-4 sm:grid-cols-4"><Metric label="Baseline MAE" value={<Money value={result.baseline_mae} />} /><Metric label="Challenger MAE" value={<Money value={result.challenger_mae} />} /><Metric label="95% interval" value={`${formatMoney(result.ci_95[0])} to ${formatMoney(result.ci_95[1])}`} /><Metric label="Adjusted p" value={result.p_adjusted} /></div><p className="mt-4 text-sm text-muted">{result.explanation}</p></article>)}</div></section>;
}

export default function Home() {
  const [view, setView] = useState<View>("valuation");
  const [player, setPlayer] = useState<Player | null>(null);
  return <main className="min-h-screen"><header className="border-b border-line bg-white"><div className="mx-auto flex max-w-7xl items-center justify-between px-5 py-5"><strong className="text-xl tracking-tight text-forest">scoutly</strong><span className="text-sm text-muted">Football valuation research</span></div></header><div className="mx-auto flex max-w-7xl gap-8 px-5 py-8"><nav className="hidden w-48 shrink-0 space-y-2 md:block">{([["valuation", "Player valuation"], ["recruitment", "Club recruitment"], ["custom", "Custom analysis"], ["research", "AI research"]] as [View, string][]).map(([id, label]) => <button key={id} onClick={() => setView(id)} className={`w-full rounded-xl px-3 py-3 text-left text-sm font-bold ${view === id ? "bg-forest text-white" : "text-muted hover:bg-white"}`}>{label}</button>)}</nav><div className="min-w-0 flex-1">{view === "valuation" && <Valuation player={player} setPlayer={setPlayer} />}{view === "recruitment" && <Recruitment />}{view === "custom" && <Custom />}{view === "research" && <Research />}</div></div></main>;
}
