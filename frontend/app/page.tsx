"use client";

import { useEffect, useState, type ReactNode } from "react";
import ResearchDetail from "@/components/ResearchDetail";
import { BREAKDOWN_LABELS, briefLabel, validateBrief } from "@/lib/recruitment";
import {
  analyseCustomPlayer, combineHypotheses, fetchClubNeeds, fetchClubs, fetchDataMode, fetchDestinations,
  fetchForecast, fetchPositions, fetchRecommendations, fetchResearchReport, formatMoney, getPlayer,
  fetchResearchAllowed, proposeHypothesis, resetResearch, runHypothesisBatch, searchPlayers, summarizeResearch,
  type Combination, type CustomAnalysis, type DataMode, type DestinationWindow, type ForecastResult, type Player,
  type Brief, type Recommendation, type ResearchReport, type ResearchResult,
} from "@/lib/api";

type View = "valuation" | "recruitment" | "custom" | "research";
const card = "rounded-2xl border border-line bg-white p-5 shadow-sm";
const errorText = (error: unknown) => error instanceof Error ? error.message : "Request failed";
function Money({ value }: { value: number | null | undefined }) { return <>{value === null || value === undefined ? "Not available" : formatMoney(value)}</>; }
function Metric({ label, value }: { label: string; value: ReactNode }) { return <div><p className="text-xs text-muted">{label}</p><p className="mt-1 font-bold">{value}</p></div>; }
function AssistantSummary({ text }: { text: string }) {
  const lines = text.replace(/^Here is a concise evidence summary based on the provided JSON measurements:\s*/i, "").split(/\r?\n/);
  const blocks: ReactNode[] = [];
  let bullets: string[] = [];
  const flush = () => {
    if (!bullets.length) return;
    blocks.push(<ul key={`bullets-${blocks.length}`} className="list-disc space-y-1 pl-5 text-muted">{bullets.map((item, index) => <li key={`${item}-${index}`}>{item.replace(/\*\*/g, "")}</li>)}</ul>);
    bullets = [];
  };
  lines.forEach((line) => {
    const value = line.trim();
    if (!value) { flush(); return; }
    if (value.startsWith("* ")) { bullets.push(value.slice(2)); return; }
    flush();
    if (/^#{1,3}\s+/.test(value)) {
      blocks.push(<h3 key={`heading-${blocks.length}`} className="pt-2 font-bold text-forest">{value.replace(/^#{1,3}\s+/, "").replace(/\*\*/g, "")}</h3>);
    } else {
      blocks.push(<p key={`paragraph-${blocks.length}`} className="leading-7 text-muted">{value.replace(/\*\*/g, "")}</p>);
    }
  });
  flush();
  return <div className="space-y-3">{blocks}</div>;
}
const band = (player: Player) => player.errorBand ? `${formatMoney(player.errorBand.lower)}–${formatMoney(player.errorBand.upper)}` : "Not available";
const modelLabel = (model: string | null) => ({ PreviousValueBaseline: "Previous-valuation baseline", StatisticsOnlyXGBoost: "Statistics-only XGBoost" } as Record<string, string>)[model ?? ""] ?? model ?? "Not available";
const show = (value: number | null | undefined) => value === null || value === undefined ? "—" : value.toLocaleString("en-GB");

function usePositions() {
  const [positions, setPositions] = useState<string[]>([]);
  useEffect(() => { fetchPositions().then(setPositions).catch(() => setPositions([])); }, []);
  return positions;
}

function PositionSelect({ name, value, onChange, positions }: { name?: string; value?: string; onChange?: (value: string) => void; positions: string[] }) {
  return <select name={name} value={value} defaultValue={value === undefined ? "Central Midfield" : undefined} onChange={(e) => onChange?.(e.target.value)} required>
    {positions.map((position) => <option key={position}>{position}</option>)}
  </select>;
}

function PlayerCard({ player, onSelect, selected = false }: { player: Player; onSelect: () => void; selected?: boolean }) {
  return <button onClick={onSelect} aria-pressed={selected} className={`${card} w-full text-left transition hover:-translate-y-0.5 hover:shadow-md ${selected ? "border-forest ring-2 ring-forest/30" : ""}`}>
    <p className="font-bold">{player.name}</p><p className="text-sm text-muted">{player.position} · {player.club}</p>
    <div className="mt-5 grid grid-cols-2 gap-3 text-sm"><div><p className="text-xs text-muted">Predicted value</p><p className="font-bold"><Money value={player.predictedValue} /></p></div><div><p className="text-xs text-muted">Age</p><p className="font-bold">{player.age}</p></div></div>
  </button>;
}

function ForecastPanel({ forecast }: { forecast: ForecastResult | null }) {
  if (!forecast) return <p className="mt-4 text-muted">Loading forecast…</p>;
  if (forecast.status === "insufficient_data") return <p className="mt-4 text-muted">{forecast.evidence.join(" ")}</p>;
  return <div className="mt-4 space-y-3">
    <div className="overflow-x-auto"><table className="w-full text-left text-sm"><caption className="sr-only">Forecast value range by seasons ahead</caption>
      <thead><tr><th scope="col" className="py-2">Seasons ahead</th><th scope="col">Low (10%)</th><th scope="col">Median</th><th scope="col">High (90%)</th></tr></thead>
      <tbody>{forecast.forecasts.map((row) => <tr key={row.seasons_ahead}><th scope="row" className="py-1">{row.seasons_ahead}</th><td>{formatMoney(row.low)}</td><td className="font-bold">{formatMoney(row.median)}</td><td>{formatMoney(row.high)}</td></tr>)}</tbody>
    </table></div>
    <p className="text-sm">Confidence: <strong>{forecast.confidence}</strong> · {forecast.comparables} comparable players</p>
    {forecast.evidence.map((line) => <p key={line} className="text-sm text-muted">{line}</p>)}
  </div>;
}

function DestinationList({ result, limit = 8 }: { result: DestinationWindow | null; limit?: number }) {
  if (!result) return <p className="mt-4 text-muted">Loading destinations…</p>;
  if (result.status === "insufficient_data") return <p className="mt-4 text-muted">{result.reason}</p>;
  if (!result.destinations.length) return <p className="mt-4 text-muted">No destination data available.</p>;
  return <ol className="mt-4 space-y-3">{result.destinations.slice(0, limit).map((destination) => <li key={destination.club}>
    <p className="font-bold">{destination.club} <span className="ml-2 rounded-full bg-mint px-2 py-0.5 text-xs text-forest">{destination.compatibility_score}/100</span></p>
    <p className="text-sm text-muted">{destination.reasons.join(" · ")}</p>
  </li>)}</ol>;
}

function WindowTabs({ window, setWindow }: { window: number; setWindow: (value: number) => void }) {
  const labels = ["Next window", "In one season", "In two seasons"];
  return <div role="tablist" aria-label="Transfer window" className="flex flex-wrap gap-2">{labels.map((label, item) => <button key={label} role="tab" aria-selected={window === item} onClick={() => setWindow(item)} className={`rounded-lg px-3 py-2 text-sm ${window === item ? "bg-forest text-white" : "bg-paper"}`}>{label}</button>)}</div>;
}

/** `value`, updated only after it has stopped changing for `delay` ms. */
function useDebounced<T>(value: T, delay = 250): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => { const timer = setTimeout(() => setSettled(value), delay); return () => clearTimeout(timer); }, [value, delay]);
  return settled;
}

function Valuation({ player, setPlayer }: { player: Player | null; setPlayer: (player: Player) => void }) {
  const [query, setQuery] = useState(""); const [players, setPlayers] = useState<Player[]>([]);
  const [forecast, setForecast] = useState<ForecastResult | null>(null); const [destinations, setDestinations] = useState<DestinationWindow | null>(null);
  const [window, setWindow] = useState(0); const [error, setError] = useState(""); const [searching, setSearching] = useState(true);
  const search = useDebounced(query.trim());
  // Each effect ignores responses that arrive after its inputs have changed (the cleanup sets `stale`),
  // so a slow, older request can never overwrite the latest search or the selected player.
  useEffect(() => {
    let stale = false; setSearching(true); setError("");
    searchPlayers(search).then((found) => { if (!stale) setPlayers(found); })
      .catch((e) => { if (!stale) setError(errorText(e)); })
      .finally(() => { if (!stale) setSearching(false); });
    return () => { stale = true; };
  }, [search]);
  const playerId = player?.id;
  useEffect(() => {
    if (!playerId) return;
    let stale = false; setError(""); setForecast(null);
    Promise.all([getPlayer(playerId), fetchForecast(playerId)])
      .then(([profile, next]) => { if (!stale) { setPlayer({ ...profile, forecasts: next.forecasts }); setForecast(next); } })
      .catch((e) => { if (!stale) setError(errorText(e)); });
    return () => { stale = true; };
  }, [playerId, setPlayer]);
  useEffect(() => {
    if (!playerId) return;
    let stale = false; setDestinations(null);
    fetchDestinations(playerId, window).then((next) => { if (!stale) setDestinations(next); })
      .catch((e) => { if (!stale) setError(errorText(e)); });
    return () => { stale = true; };
  }, [playerId, window]);
  const pending = searching || search !== query.trim();
  const caption = search
    ? `${players.length === 50 ? "Top 50" : players.length} ${players.length === 1 ? "player" : "players"} matching “${search}”, best name match first`
    : "The 50 most valuable players at clubs in the six leagues";
  return <section><div className="mb-6 flex flex-col justify-between gap-4 md:flex-row md:items-end"><div><p className="eyebrow">Player valuation</p><h1>Know the value behind the name.</h1></div>
    <div className="flex gap-2"><input type="search" aria-label="Search players by name" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Search players, e.g. Saka" className="w-full rounded-xl border border-line bg-white px-4 py-3 outline-none focus:border-forest md:w-72" />{query && <button type="button" onClick={() => setQuery("")} className="rounded-xl border border-line bg-white px-3 text-sm text-muted hover:text-forest">Clear</button>}</div></div>
    {error && <p role="alert" className="mb-4 text-red-700">{error}</p>}
    <div className="grid gap-5 lg:grid-cols-[320px_1fr]"><div className="space-y-3">
      <p className="text-xs text-muted" aria-live="polite">{pending ? "Searching…" : caption}</p>
      {players.map((item) => <PlayerCard key={item.id} player={item} selected={item.id === playerId} onSelect={() => setPlayer(item)} />)}
      {!pending && !players.length && <p className="text-muted">No players at clubs in the six leagues match “{search}”.</p>}
    </div>
      {player ? <div className="space-y-5">
        <div className={card}><p className="eyebrow">Selected profile</p><h2>{player.name}</h2><p className="mt-1 text-muted">{player.age} · {player.position} · {player.club} · {player.league}</p>
          <div className="mt-6 grid gap-4 sm:grid-cols-4"><Metric label="Predicted value" value={<Money value={player.predictedValue} />} /><Metric label="Error band (validation)" value={band(player)} /><Metric label="Current market value" value={<Money value={player.value} />} /><Metric label="Model" value={modelLabel(player.model)} /></div>
          {player.predictionAsOf && <p className="mt-3 text-xs text-muted">Prediction uses information available on {player.predictionAsOf}.</p>}
        </div>
        <div className={card}><h3>Performance and valuation trajectory</h3>{player.seasonStats.length ? <div className="mt-4 overflow-x-auto"><table className="w-full text-left text-sm"><caption className="sr-only">Season-by-season statistics</caption>
          <thead><tr><th scope="col" className="py-2">Season</th><th scope="col">Minutes</th><th scope="col">Goals</th><th scope="col">Assists</th><th scope="col">Value at season end</th></tr></thead>
          <tbody>{player.seasonStats.map((row) => <tr key={row.season}><th scope="row" className="py-1">{row.season}</th><td>{show(row.minutes_played)}</td><td>{show(row.goals)}</td><td>{show(row.assists)}</td><td><Money value={row.season_value} /></td></tr>)}</tbody></table></div> : <p className="mt-4 text-muted">Loading season statistics…</p>}
          {player.history.length > 0 && <p className="mt-3 text-sm text-muted">{player.history.length} recorded valuations, latest {formatMoney(player.history[player.history.length - 1].value)} on {player.history[player.history.length - 1].date}.</p>}
        </div>
        <div className={card}><h3>Forecast: next one to three seasons</h3><ForecastPanel forecast={forecast} /></div>
        <div className={card}><h3 className="mb-3">Potential destinations</h3><WindowTabs window={window} setWindow={setWindow} /><DestinationList result={destinations} /><p className="mt-3 text-xs text-muted">Estimated suitability from estimated budgets and squad needs, not confirmed club interest.</p></div>
      </div> : <div className={`${card} grid min-h-64 place-items-center text-center text-muted`}>Select a player to see their predicted value, history, forecast and destinations.</div>}</div>
  </section>;
}

type ClubNeeds = { needs: string[]; positions: { position: string; players: number; need_level: string; reasons: string[] }[] };

function ScoreBars({ breakdown }: { breakdown: Recommendation["breakdown"] }) {
  const parts = (Object.keys(BREAKDOWN_LABELS) as (keyof typeof BREAKDOWN_LABELS)[]).filter((key) => typeof breakdown[key] === "number");
  if (!parts.length) return null;
  return <dl className="mt-4 space-y-1.5 text-xs">{parts.map((key) => <div key={key} className="grid grid-cols-[120px_1fr_32px] items-center gap-2">
    <dt className="text-muted">{BREAKDOWN_LABELS[key]}</dt>
    <dd className="h-2 overflow-hidden rounded-full bg-paper" aria-hidden="true"><div className="h-full rounded-full bg-forest" style={{ width: `${breakdown[key]}%` }} /></dd>
    <dd className="text-right font-bold">{breakdown[key]}</dd>
  </div>)}</dl>;
}

function Recruitment() {
  const positions = usePositions();
  const [clubs, setClubs] = useState<string[]>([]); const [needs, setNeeds] = useState<ClubNeeds | null>(null);
  const [results, setResults] = useState<Recommendation[]>([]); const [shortlistFor, setShortlistFor] = useState<Brief | null>(null);
  const [error, setError] = useState(""); const [loading, setLoading] = useState(false);
  const [brief, setBrief] = useState<Brief>({ club: "", position: "Central Midfield", budgetMillions: 35, maxAge: 25 });
  useEffect(() => { fetchClubs().then((items) => { setClubs(items); if (items[0]) setBrief((old) => ({ ...old, club: old.club || items[0] })); }).catch((e) => setError(errorText(e))); }, []);
  // Ignore needs that arrive after the club has changed again (the cleanup marks them stale).
  useEffect(() => {
    if (!brief.club) return;
    let stale = false; setNeeds(null);
    fetchClubNeeds(brief.club).then((next) => { if (!stale) setNeeds(next); }).catch((e) => { if (!stale) setError(errorText(e)); });
    return () => { stale = true; };
  }, [brief.club]);
  // A shortlist answers one club and position; clear it when either changes.
  useEffect(() => { setResults([]); setShortlistFor(null); }, [brief.club, brief.position]);
  async function submit(event: React.FormEvent) {
    event.preventDefault();
    const problem = validateBrief(brief, positions);
    if (problem) { setError(problem); return; }
    const asked = { ...brief }; setLoading(true); setError("");
    try { setResults(await fetchRecommendations(asked)); setShortlistFor(asked); } catch (e) { setError(errorText(e)); } finally { setLoading(false); }
  }
  const neededPositions = needs?.positions.filter((item) => item.need_level !== "none") ?? [];
  return <section><p className="eyebrow">Club recruitment</p><h1>Turn a squad need into a shortlist.</h1>{error && <p role="alert" className="mt-4 text-red-700">{error}</p>}
    <form onSubmit={submit} noValidate className={`${card} mt-6 grid gap-4 md:grid-cols-4`}>
      <label>Club<select value={brief.club} onChange={(e) => setBrief({ ...brief, club: e.target.value })} disabled={!clubs.length}>{clubs.length ? clubs.map((club) => <option key={club}>{club}</option>) : <option>Loading clubs…</option>}</select></label>
      <label>Position<PositionSelect value={brief.position} positions={positions} onChange={(position) => setBrief({ ...brief, position })} /></label>
      <label>Budget (€m)<input type="number" min={0.1} step={0.1} required value={Number.isFinite(brief.budgetMillions) ? brief.budgetMillions : ""} onChange={(e) => setBrief({ ...brief, budgetMillions: e.target.valueAsNumber })} /></label>
      <label>Max age<input type="number" min={15} max={45} required value={Number.isFinite(brief.maxAge) ? brief.maxAge : ""} onChange={(e) => setBrief({ ...brief, maxAge: e.target.valueAsNumber })} /></label>
      <button className="rounded-xl bg-forest px-4 py-3 font-bold text-white md:col-span-4" disabled={loading || !brief.club}>{loading ? "Ranking…" : "Rank targets"}</button>
    </form>
    <div className={`${card} mt-6`}><h2>Squad needs{brief.club ? `: ${brief.club}` : ""}</h2>
      {!needs ? <p className="mt-2 text-muted">{brief.club ? "Loading squad needs…" : "Choose a club."}</p>
        : !neededPositions.length ? <p className="mt-2">No urgent needs.</p>
        : <ul className="mt-3 space-y-2 text-sm">{neededPositions.map((item) => <li key={item.position}>
            <button type="button" onClick={() => setBrief({ ...brief, position: item.position })} className={`mr-2 rounded-lg px-2 py-1 text-xs font-bold ${brief.position === item.position ? "bg-forest text-white" : "bg-paper text-forest hover:bg-mint"}`} aria-pressed={brief.position === item.position}>{item.position}</button>
            <span className={item.need_level === "high" ? "font-bold" : ""}>{item.need_level} need</span><span className="text-muted">: {item.reasons.join(" ")}</span>
          </li>)}<li className="text-xs text-muted">Click a position to use it in the brief.</li></ul>}
    </div>
    {shortlistFor && <p className="mt-6 text-sm text-muted" aria-live="polite">{results.length} {results.length === 1 ? "target" : "targets"} for {briefLabel(shortlistFor)}. Scores are percentiles against every player in that position at clubs in the six leagues.</p>}
    <div className="mt-3 grid gap-4 md:grid-cols-2">{results.map((item) => <article key={item.id} className={card}>
      <div className="flex items-start justify-between gap-3"><div><p className="font-bold">{item.name}</p><p className="text-sm text-muted">{item.position} · {item.club} · age {item.age ?? "unknown"}</p></div><span className="rounded-full bg-mint px-2 py-1 text-xs font-bold text-forest" title="Suitability score out of 100">{item.score}/100</span></div>
      <div className="mt-4 grid grid-cols-3 gap-3 text-sm"><Metric label="Predicted value" value={<Money value={item.predictedValue} />} /><Metric label="Market value" value={<Money value={item.marketValue} />} /><Metric label="Forecast, 1 season" value={item.forecastGrowth === null ? "—" : `${item.forecastGrowth > 0 ? "+" : ""}${item.forecastGrowth}%`} /></div>
      <ScoreBars breakdown={item.breakdown} />
      <p className="mt-3 text-xs text-muted">{show(item.stats.minutes_played)} minutes · {show(item.stats.goals)} goals · {show(item.stats.assists)} assists</p>
      {item.strengths.map((reason) => <p key={reason} className="mt-2 text-sm"><span className="font-bold text-forest">Strength: </span><span className="text-muted">{reason}</span></p>)}
      {item.weaknesses.map((reason) => <p key={reason} className="mt-2 text-sm"><span className="font-bold text-[#815b00]">Watch: </span><span className="text-muted">{reason}</span></p>)}
    </article>)}</div>
    {!loading && !results.length && <p className="mt-3 text-muted">{shortlistFor ? "No players match this brief. Try a higher budget or age limit." : "Choose a position and budget, then rank targets."}</p>}
  </section>;
}

function Custom() {
  const positions = usePositions();
  const [analysis, setAnalysis] = useState<CustomAnalysis | null>(null); const [error, setError] = useState(""); const [loading, setLoading] = useState(false); const [window, setWindow] = useState(0);
  const optional = (value: FormDataEntryValue | undefined) => value === undefined || value === "" ? null : Number(value);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setLoading(true); setError("");
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      setAnalysis(await analyseCustomPlayer({ name: values.name, position: values.position, age: Number(values.age),
        minutes_played: optional(values.minutes_played), goals: optional(values.goals), assists: optional(values.assists),
        previous_value: optional(values.previous_value) }));
      setWindow(0);
    } catch (e) { setError(errorText(e)); } finally { setLoading(false); }
  }
  const player = analysis?.player;
  return <section><p className="eyebrow">Custom player analysis</p><h1>Test a profile before you scout it.</h1>{error && <p role="alert" className="mt-4 text-red-700">{error}</p>}
    <form onSubmit={submit} className={`${card} mt-6 grid gap-4 md:grid-cols-2`}>
      <label>Name<input name="name" required /></label>
      <label>Position<PositionSelect name="position" positions={positions} /></label>
      <label>Age<input name="age" type="number" min={15} max={45} step="0.1" required /></label>
      <label>Minutes played (optional)<input name="minutes_played" type="number" min={0} /></label>
      <label>Goals (optional)<input name="goals" type="number" min={0} /></label>
      <label>Assists (optional)<input name="assists" type="number" min={0} /></label>
      <label className="md:col-span-2">Previous market value in € (optional; much more accurate when known)<input name="previous_value" type="number" min={0} /></label>
      <button disabled={loading} className="rounded-xl bg-forest px-4 py-3 font-bold text-white md:col-span-2">{loading ? "Analysing…" : "Analyse profile"}</button>
    </form>
    {player && analysis && <div className="mt-6 space-y-5">
      <div className={card}><h2>{player.name}</h2><div className="mt-4 grid gap-4 sm:grid-cols-3"><Metric label="1. Current value estimate" value={<Money value={player.predictedValue} />} /><Metric label="Error band (validation)" value={band(player)} /><Metric label="Model" value={modelLabel(player.model)} /></div>{player.modelNote && <p className="mt-3 text-sm text-muted">{player.modelNote}</p>}</div>
      <div className={card}><h3>2. Future value</h3><ForecastPanel forecast={analysis.forecast} /></div>
      <div className={card}><h3 className="mb-3">3–4. Suitable clubs now and in later windows</h3><WindowTabs window={window} setWindow={setWindow} /><DestinationList result={analysis.windows[window] ?? null} /></div>
    </div>}</section>;
}

function Research() {
  const [report, setReport] = useState<ResearchReport | null>(null); const [error, setError] = useState(""); const [summary, setSummary] = useState(""); const [running, setRunning] = useState(false); const [resetting, setResetting] = useState(false); const [open, setOpen] = useState<string | null>(null);
  const load = () => fetchResearchReport().then(setReport).catch((e) => setError(errorText(e)));
  useEffect(() => { load(); }, []);
  const [batch, setBatch] = useState<ResearchResult[]>([]); const [combination, setCombination] = useState<Combination | null>(null);
  async function runAssistant() {
    setRunning(true); setError(""); setSummary(""); setBatch([]); setCombination(null);
    try {
      const allowed = await fetchResearchAllowed();
      const model = allowed.models.includes("xgboost") ? "xgboost" : allowed.models[0];
      const proposed = await proposeHypothesis({ count: 3, question: "Find valuation approaches that beat a simple heuristic.", model, features: ["previous_value", "age_at_season_start"], baseline_options: ["median", "previous_value"], instruction: "Propose distinct ideas: each should test a different baseline heuristic or feature group." });
      const results = await runHypothesisBatch(proposed.hypotheses);
      setBatch(results);
      const combined = await combineHypotheses(); setCombination(combined);
      const tested = combined.result ? [...results, combined.result] : results;
      await load(); setOpen(tested[0]?.id ?? null);
      setSummary(await summarizeResearch({ results: tested }));
    } catch (e) { setError(errorText(e)); } finally { setRunning(false); }
  }
  async function resetHypotheses() {
    if (!window.confirm("Archive the submitted hypotheses and clear the active research results?")) return;
    setResetting(true); setError(""); setSummary(""); setBatch([]); setCombination(null); setOpen(null);
    try {
      const reset = await resetResearch();
      setReport(reset.report);
    } catch (e) { setError(errorText(e)); } finally { setResetting(false); }
  }
  const results = report?.results ?? [];
  return <section className="space-y-8"><div className="relative overflow-hidden rounded-[2rem] bg-forest p-7 text-white shadow-2xl shadow-forest/20 md:p-11"><div className="absolute -right-20 -top-24 h-72 w-72 rounded-full bg-lime opacity-20 blur-3xl" /><div className="relative max-w-3xl"><div className="mb-8 flex items-center gap-3 text-xs font-bold uppercase tracking-[.18em] text-lime"><span className="pulse-dot h-2 w-2 rounded-full bg-lime" /> Research studio</div><p className="eyebrow !text-lime/70">AI research lead</p><h1 className="mt-3 max-w-2xl text-white">Turn a question into evidence.</h1><p className="mt-5 max-w-xl text-base leading-7 text-white/70">Ask the assistant to propose several valuation hypotheses, test them together against unseen seasons, and explain which results are real, lucky, rejected or inconclusive.</p><div className="mt-8 flex flex-wrap items-center gap-4"><button onClick={runAssistant} disabled={running || resetting} className="rounded-xl bg-lime px-5 py-3.5 font-bold text-forest shadow-lg shadow-black/10 hover:-translate-y-0.5">{running ? "Testing hypotheses…" : "Ask the assistant to test new hypotheses"}</button></div></div></div>
    {error && <p role="alert" className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-red-700">{error}</p>}
    {batch.length > 0 && <div className={card}><p className="eyebrow">Latest batch</p><h2 className="mt-1">{batch.length} hypotheses tested together</h2><ul className="mt-4 space-y-2 text-sm">{batch.map((result) => <li key={result.id} className="flex flex-wrap items-baseline gap-2"><span className={`rounded-full px-2 py-0.5 text-xs font-bold ${result.verdict === "real" ? "bg-mint text-forest" : result.verdict === "lucky" ? "bg-[#fff0c7] text-[#815b00]" : result.verdict === "rejected" ? "bg-red-50 text-red-800" : "bg-paper text-muted"}`}>{result.verdict}</span><button className="font-bold text-forest underline" onClick={() => setOpen(result.id)}>{result.id}</button><span className="text-muted">{result.duplicate_of ? `Already tested as ${result.duplicate_of}; not rerun.` : result.question}</span></li>)}</ul></div>}
    {combination && <div className={card}><p className="eyebrow">Combination</p><h2 className="mt-1">{combination.result ? (combination.beats_best_parent ? "The combination beat its best parent" : "The combination did not beat its best parent") : "No combination tested"}</h2><p className="mt-3 text-sm text-muted">{combination.reason}</p>{combination.result && <p className="mt-2 text-sm"><button className="font-bold text-forest underline" onClick={() => setOpen(combination.result!.id)}>{combination.result.id}</button> ({combination.result.verdict}): {combination.result.explanation}</p>}</div>}
    {summary && <div className={`${card} border-lime/50 bg-[#f7fbe9]`}><p className="eyebrow">Assistant readout</p><h2 className="mt-1">What the evidence says</h2><div className="mt-4 max-w-3xl"><AssistantSummary text={summary} /></div></div>}
    {report?.consistency && <div className={card}><div className="flex flex-wrap items-center justify-between gap-3"><div><p className="eyebrow">Consistency</p><h2 className="mt-1">Are the hypotheses comparable?</h2></div><span className={`rounded-full px-3 py-1 text-xs font-bold ${report.consistency.ok ? "bg-mint text-forest" : "bg-red-50 text-red-700"}`}>{report.consistency.ok ? "All checks pass" : "Check failed"}</span></div><ul className="mt-4 space-y-2 text-sm">{report.consistency.checks.map((item) => <li key={item.name}><span className={item.passed ? "text-forest" : "font-bold text-red-700"}>{item.passed ? "✓" : "✗"}</span> <strong>{item.name.replaceAll("_", " ")}</strong>: <span className="text-muted">{item.detail}</span></li>)}</ul></div>}
    {report?.error_findings?.length ? <div className={card}><p className="eyebrow">Error analysis</p><h2 className="mt-1">Where the best model goes wrong</h2><ul className="mt-4 list-disc space-y-2 pl-5 text-sm">{report.error_findings.map((finding) => <li key={finding.text}>{finding.text}</li>)}</ul></div> : null}
    <div><div className="mb-4 flex flex-wrap items-end justify-between gap-4"><div><p className="eyebrow">Research archive</p><h2 className="mt-1 text-2xl">Evidence ledger</h2></div><div className="flex items-center gap-3"><span className="text-sm text-muted">{report ? `${results.length} hypotheses` : "Loading…"}</span><button onClick={resetHypotheses} disabled={running || resetting} className="rounded-lg border border-line bg-white px-3 py-2 text-sm font-bold text-forest hover:bg-paper">{resetting ? "Archiving…" : "Reset & archive"}</button></div></div>
      <div className="space-y-4">{results.map((result) => <article key={result.id} className={card}><div className="flex flex-wrap items-start justify-between gap-4"><div><p className="text-xs font-bold uppercase tracking-widest text-muted">{result.id}</p><h2 className="mt-1 text-xl">{result.question}</h2></div><span className={`rounded-full px-3 py-1 text-xs font-bold ${result.verdict === "real" ? "bg-mint text-forest" : result.verdict === "lucky" ? "bg-[#fff0c7] text-[#815b00]" : result.verdict === "rejected" ? "bg-red-50 text-red-800" : "bg-paper text-muted"}`}>{result.verdict}</span></div>
        <div className="mt-6 grid gap-4 sm:grid-cols-4"><Metric label="Improvement" value={<Money value={result.improvement_eur} />} /><Metric label="95% interval" value={result.ci_95 ? `${formatMoney(result.ci_95[0])} to ${formatMoney(result.ci_95[1])}` : "—"} /><Metric label="Seasons won" value={result.seasons_won} /><Metric label="Adjusted p" value={result.p_adjusted?.toFixed(3) ?? "—"} /></div>
        <p className="mt-4 text-sm leading-6 text-muted">{result.explanation}</p>
        <button aria-expanded={open === result.id} onClick={() => setOpen(open === result.id ? null : result.id)} className="mt-4 text-sm font-bold text-forest underline">{open === result.id ? "Hide evidence" : "Show evidence"}</button>
        {open === result.id && <div className="mt-4"><ResearchDetail result={result} bestModel={report?.best_model} limitations={report?.limitations} /></div>}
      </article>)}{report && !results.length && <p className="text-muted">No research results yet. Run python -m research.run.</p>}</div></div></section>;
}

export default function Home() {
  const [view, setView] = useState<View>("research"); const [player, setPlayer] = useState<Player | null>(null); const [dataMode, setDataMode] = useState<DataMode>("demo");
  useEffect(() => { fetchDataMode().then(setDataMode).catch(() => undefined); }, []);
  return <main className="min-h-screen"><header className="border-b border-line/80 bg-white/80 backdrop-blur"><div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-5 py-5"><div><strong className="text-xl tracking-tight text-forest">scoutly<span className="text-lime">.</span></strong><span className="ml-4 hidden text-sm text-muted sm:inline">Football intelligence workspace</span></div><span className={`rounded-full px-3 py-1.5 text-xs font-bold ${dataMode === "live" ? "bg-mint text-forest" : "bg-[#fff0c7] text-[#815b00]"}`}>{dataMode === "live" ? "Assistant: Ollama" : "Assistant: offline templates"}</span></div></header><div className="mx-auto flex max-w-7xl gap-8 px-5 py-8 md:py-10"><nav className="hidden w-48 shrink-0 space-y-2 md:block"><p className="mb-4 px-3 text-xs font-bold uppercase tracking-widest text-muted">Workspace</p>{([["research", "AI research"], ["valuation", "Player valuation"], ["recruitment", "Club recruitment"], ["custom", "Custom analysis"]] as [View, string][]).map(([id, label]) => <button key={id} onClick={() => setView(id)} className={`w-full rounded-xl px-3 py-3 text-left text-sm font-bold ${view === id ? "bg-forest text-white shadow-lg shadow-forest/15" : "text-muted hover:bg-white hover:text-forest"}`}>{label}</button>)}</nav>
    <div className="min-w-0 flex-1"><nav className="mb-6 flex gap-2 overflow-x-auto md:hidden" aria-label="Workspace">{([["research", "Research"], ["valuation", "Players"], ["recruitment", "Clubs"], ["custom", "Custom"]] as [View, string][]).map(([id, label]) => <button key={id} onClick={() => setView(id)} className={`shrink-0 rounded-lg px-3 py-2 text-sm font-bold ${view === id ? "bg-forest text-white" : "bg-white text-muted"}`}>{label}</button>)}</nav>{view === "valuation" && <Valuation player={player} setPlayer={setPlayer} />}{view === "recruitment" && <Recruitment />}{view === "custom" && <Custom />}{view === "research" && <Research />}</div></div></main>;
}
