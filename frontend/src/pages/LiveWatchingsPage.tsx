import React, { useMemo, useState } from 'react';
import {
  CheckCircle2,
  ExternalLink,
  Flame,
  History,
  Radio,
  RefreshCw,
  Search,
  Star,
  Zap,
} from 'lucide-react';
import type { WatchedMatch } from '../services/onlineIntelligenceEngine';

interface Props {
  matches: WatchedMatch[];
  loading: boolean;
  onRefresh: () => void;
  onInspectHistory: (home: string, away: string) => void;
}

export const LiveWatchingsPage: React.FC<Props> = ({
  matches,
  loading,
  onRefresh,
  onInspectHistory,
}) => {
  const [filterMode, setFilterMode] = useState<'ALL' | 'LIVE' | 'MAJOR' | 'HIGH_PROB'>('ALL');
  const [leagueFilter, setLeagueFilter] = useState('');
  const [search, setSearch] = useState('');

  const liveMatches = useMemo(() => matches.filter((m) => m.isLive), [matches]);
  const majorMatches = useMemo(() => matches.filter((m) => m.isMajorLeague), [matches]);
  const highProbMatches = useMemo(
    () => matches.filter((m) => m.verdictTier === 'HIGH_CERTAINTY'),
    [matches]
  );

  const leagues = useMemo(() => {
    const map = new Map<string, number>();
    matches.forEach((m) => map.set(m.competition, (map.get(m.competition) || 0) + 1));
    return Array.from(map.entries())
      .map(([name, count]) => ({ name, count }))
      .sort((a, b) => b.count - a.count);
  }, [matches]);

  const filtered = useMemo(() => {
    return matches.filter((m) => {
      if (filterMode === 'LIVE' && !m.isLive) return false;
      if (filterMode === 'MAJOR' && !m.isMajorLeague) return false;
      if (filterMode === 'HIGH_PROB' && m.verdictTier !== 'HIGH_CERTAINTY') return false;
      if (leagueFilter && m.competition !== leagueFilter) return false;
      if (search) {
        const s = search.toLowerCase();
        if (
          !m.homeTeam.toLowerCase().includes(s) &&
          !m.awayTeam.toLowerCase().includes(s) &&
          !m.competition.toLowerCase().includes(s) &&
          !m.country.toLowerCase().includes(s)
        )
          return false;
      }
      return true;
    });
  }, [matches, filterMode, leagueFilter, search]);

  const verdictStyle = (tier: WatchedMatch['verdictTier']) => {
    if (tier === 'HIGH_CERTAINTY') {
      return 'border-emerald-500/50 bg-emerald-500/15 text-emerald-300';
    }
    if (tier === 'GOOD_CHANCE') {
      return 'border-cyan-500/40 bg-cyan-500/15 text-cyan-300';
    }
    return 'border-amber-500/40 bg-amber-500/15 text-amber-300';
  };

  return (
    <div className="space-y-5">
      {/* Friendly Hero Banner */}
      <div className="rounded-2xl border border-emerald-500/30 bg-gradient-to-r from-[#071a12] via-[#0b2219] to-[#0d1527] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-[#00e639]">
              <Radio className="h-4 w-4 animate-pulse" /> Watchings em Tempo Real • Futebol Betway Moçambique
            </div>
            <h1 className="mt-1 text-xl font-black text-white">
              Jogos do Dia, Ao Vivo & Quem Tem Maior Probabilidade de Ganhar
            </h1>
            <p className="mt-1 text-xs text-slate-300">
              Cada jogo está marcado com cores claras: <strong className="text-emerald-300">Verde = Forte Favorito (≥66%)</strong>,{' '}
              <strong className="text-cyan-300">Azul = Boa Chance de Ganhar</strong>,{' '}
              <strong className="text-amber-300">Amarelo = Risco de Empate</strong>. Nos jogos ao vivo, o sistema sugere novas entradas conforme o resultado muda!
            </p>
          </div>
          <button
            onClick={onRefresh}
            className="inline-flex items-center gap-2 rounded-xl bg-[#00a826] px-4 py-2.5 text-xs font-extrabold text-white shadow hover:bg-[#00c42d]"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            Atualizar Jogos Agora
          </button>
        </div>
      </div>

      {/* Live In-Play Dynamic Suggestions Strip (whenever matches are live) */}
      {liveMatches.some((m) => m.liveSuggestion) && (
        <div className="rounded-2xl border border-rose-500/35 bg-gradient-to-r from-[#1f0d18] to-[#0f172a] p-4">
          <div className="mb-2.5 flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-rose-400">
            <Zap className="h-4 w-4 animate-pulse text-amber-400" /> Sugestões Dinâmicas nos Jogos que Estão a Decorrer Agora ({liveMatches.filter((m) => m.liveSuggestion).length})
          </div>
          <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
            {liveMatches
              .filter((m) => m.liveSuggestion)
              .slice(0, 6)
              .map((m) => (
                <div
                  key={`live-sug-${m.matchId}`}
                  className="rounded-xl border border-slate-800 bg-slate-950/80 p-3.5 text-xs"
                >
                  <div className="flex items-center justify-between text-[11px]">
                    <span className="font-bold text-rose-400">
                      ● {m.liveClock} • {m.competition}
                    </span>
                    <span className="rounded bg-slate-800 px-2 py-0.5 font-mono font-bold text-amber-300">
                      {m.homeScore ?? 0} - {m.awayScore ?? 0}
                    </span>
                  </div>
                  <div className="mt-1 font-bold text-white">
                    {m.homeTeam} vs {m.awayTeam}
                  </div>
                  <div className="mt-1.5 rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-2">
                    <div className="font-extrabold text-emerald-300">
                      👉 Sugestão: {m.liveSuggestion!.actionLabel} ({m.liveSuggestion!.probabilityPct}%)
                    </div>
                    <div className="mt-0.5 text-[11px] text-slate-300">
                      {m.liveSuggestion!.reason}
                    </div>
                  </div>
                  <div className="mt-2 flex items-center justify-between">
                    <span className="font-mono font-bold text-amber-300">
                      Odd Betway: {m.liveSuggestion!.odd.toFixed(2)}
                    </span>
                    <a
                      href={m.liveSuggestion!.deeplinkUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 rounded-lg bg-[#00a826] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-[#00c42d]"
                    >
                      Abrir na Betway <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Quick Filter Buttons */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => setFilterMode('ALL')}
            className={`rounded-xl px-4 py-2 text-xs font-extrabold transition ${
              filterMode === 'ALL'
                ? 'bg-[#00a826] text-white shadow'
                : 'border border-slate-800 bg-[#0d1323] text-slate-300 hover:bg-slate-800'
            }`}
          >
            📅 Todos os Jogos ({matches.length})
          </button>
          <button
            onClick={() => setFilterMode('LIVE')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
              filterMode === 'LIVE'
                ? 'bg-rose-600 text-white shadow'
                : 'border border-slate-800 bg-[#0d1323] text-rose-300 hover:bg-slate-800'
            }`}
          >
            🔴 Ao Vivo Agora ({liveMatches.length})
          </button>
          <button
            onClick={() => setFilterMode('MAJOR')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
              filterMode === 'MAJOR'
                ? 'bg-cyan-600 text-white shadow'
                : 'border border-slate-800 bg-[#0d1323] text-cyan-300 hover:bg-slate-800'
            }`}
          >
            <Star className="h-3.5 w-3.5" /> Principais Campeonatos ({majorMatches.length})
          </button>
          <button
            onClick={() => setFilterMode('HIGH_PROB')}
            className={`inline-flex items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
              filterMode === 'HIGH_PROB'
                ? 'bg-emerald-600 text-white shadow'
                : 'border border-slate-800 bg-[#0d1323] text-emerald-300 hover:bg-slate-800'
            }`}
          >
            <Flame className="h-3.5 w-3.5" /> Fortes Favoritos ≥66% ({highProbMatches.length})
          </button>
        </div>

        {/* Search & League Selector */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[210px]">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Procurar equipa ou país..."
              className="w-full rounded-xl border border-slate-700 bg-slate-900 py-2 pl-9 pr-3 text-xs text-white placeholder-slate-500 focus:border-[#00a826] focus:outline-none"
            />
          </div>
          <select
            value={leagueFilter}
            onChange={(e) => setLeagueFilter(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200"
          >
            <option value="">Todos os Campeonatos ({leagues.length})</option>
            {leagues.map((lg) => (
              <option key={lg.name} value={lg.name}>
                {lg.name} ({lg.count})
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Match Cards Grid */}
      <div className="grid gap-4 lg:grid-cols-2">
        {filtered.map((m) => {
          const qH = m.quotes.find((q) => q.selection === 'HOME');
          const qD = m.quotes.find((q) => q.selection === 'DRAW');
          const qA = m.quotes.find((q) => q.selection === 'AWAY');
          const q1X = m.quotes.find((q) => q.selection === '1X');
          const qX2 = m.quotes.find((q) => q.selection === 'X2');
          const qBtts = m.quotes.find((q) => q.selection === 'BTTS_YES');

          return (
            <div
              key={m.matchId}
              className={`rounded-2xl border p-4 transition ${
                m.verdictTier === 'HIGH_CERTAINTY'
                  ? 'border-emerald-500/45 bg-gradient-to-br from-[#0c1829] to-[#091f1a]'
                  : 'border-slate-800 bg-[#0d1323] hover:border-slate-700'
              }`}
            >
              {/* Top League & Time Row */}
              <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-center gap-2">
                  {m.isLive ? (
                    <span className="rounded-md bg-rose-500/20 px-2 py-0.5 font-bold text-rose-400 animate-pulse">
                      ● AO VIVO • {m.liveClock}
                    </span>
                  ) : (
                    <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-slate-300">
                      {new Date(m.kickoffUtc).toLocaleDateString()}{' '}
                      {new Date(m.kickoffUtc).toLocaleTimeString([], {
                        hour: '2-digit',
                        minute: '2-digit',
                      })}
                    </span>
                  )}
                  <span className="font-bold text-cyan-300">
                    {m.country} • {m.competition}
                  </span>
                  {m.isMajorLeague && (
                    <span className="rounded bg-amber-500/20 px-1.5 py-0.5 text-[10px] font-extrabold text-amber-300">
                      ★ LIGA PRINCIPAL
                    </span>
                  )}
                </div>

                <button
                  onClick={() => onInspectHistory(m.homeTeam, m.awayTeam)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1 text-[11px] font-bold text-cyan-300 hover:bg-slate-800"
                >
                  <History className="h-3.5 w-3.5" /> Histórico H2H
                </button>
              </div>

              {/* Teams & Live Score */}
              <div className="mt-3 flex items-center justify-between gap-4">
                <div className="text-base font-extrabold text-white">
                  {m.homeTeam}{' '}
                  <span className="mx-1.5 font-normal text-slate-500">vs</span>{' '}
                  {m.awayTeam}
                </div>
                {m.homeScore !== null && m.awayScore !== null && (
                  <div className="rounded-xl border border-amber-500/40 bg-slate-900 px-3 py-1 font-mono text-base font-black text-amber-300">
                    {m.homeScore} - {m.awayScore}
                  </div>
                )}
              </div>

              {/* VISIBLY MARKED PROBABILITY VERDICT BANNER */}
              <div className={`mt-3 rounded-xl border px-3.5 py-2.5 ${verdictStyle(m.verdictTier)}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5 text-xs font-black">
                    <CheckCircle2 className="h-4 w-4 shrink-0" />
                    <span>{m.verdictText}</span>
                  </div>
                  <a
                    href={m.bestPickUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 rounded-lg bg-[#00a826] px-2.5 py-1 text-[11px] font-extrabold text-white hover:bg-[#00c42d]"
                  >
                    {m.bestPickLabel} @{m.bestPickOdd.toFixed(2)} <ExternalLink className="h-3 w-3" />
                  </a>
                </div>
                <p className="mt-1 text-[11px] text-slate-200">{m.analysisSummary}</p>
              </div>

              {/* Visual 1X2 Probability Bar */}
              <div className="mt-3">
                <div className="flex justify-between text-[11px] font-bold">
                  <span className="text-emerald-300">
                    {m.homeTeam}: {m.pHomePct}%
                  </span>
                  <span className="text-amber-300">Empate: {m.pDrawPct}%</span>
                  <span className="text-cyan-300">
                    {m.awayTeam}: {m.pAwayPct}%
                  </span>
                </div>
                <div className="mt-1 flex h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
                  <div
                    style={{ width: `${m.pHomePct}%` }}
                    className="bg-emerald-500"
                    title={`Casa ${m.pHomePct}%`}
                  />
                  <div
                    style={{ width: `${m.pDrawPct}%` }}
                    className="bg-amber-400"
                    title={`Empate ${m.pDrawPct}%`}
                  />
                  <div
                    style={{ width: `${m.pAwayPct}%` }}
                    className="bg-cyan-500"
                    title={`Fora ${m.pAwayPct}%`}
                  />
                </div>
              </div>

              {/* Direct Betway MZ Clickable Market Odds */}
              <div className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-6">
                {[
                  { lbl: '1 (Casa)', q: qH },
                  { lbl: 'X (Empate)', q: qD },
                  { lbl: '2 (Fora)', q: qA },
                  { lbl: '1X (Casa/Emp)', q: q1X },
                  { lbl: 'X2 (Fora/Emp)', q: qX2 },
                  { lbl: 'Ambas Marcam', q: qBtts },
                ].map((slot) =>
                  slot.q ? (
                    <a
                      key={slot.lbl}
                      href={slot.q.deeplinkUrl}
                      target="_blank"
                      rel="noreferrer"
                      className={`flex flex-col items-center justify-center rounded-xl border p-2 text-center transition ${
                        slot.q.probabilityPct >= 66
                          ? 'border-emerald-500/50 bg-emerald-500/10 hover:bg-emerald-500/20'
                          : 'border-slate-800 bg-slate-900/80 hover:border-slate-600'
                      }`}
                    >
                      <span className="text-[10px] text-slate-400">{slot.lbl}</span>
                      <span className="font-mono text-xs font-extrabold text-white">
                        {slot.q.decimalOdds.toFixed(2)}
                      </span>
                      <span className="text-[10px] font-bold text-emerald-400">
                        {slot.q.probabilityPct}%
                      </span>
                    </a>
                  ) : (
                    <div
                      key={slot.lbl}
                      className="flex flex-col items-center justify-center rounded-xl border border-slate-800/50 bg-slate-950/40 p-2 text-[10px] text-slate-600"
                    >
                      <span>{slot.lbl}</span>
                      <span>—</span>
                    </div>
                  )
                )}
              </div>

              {/* Dynamic In-Play Suggestion inside Card if Live */}
              {m.liveSuggestion && (
                <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3 py-2 text-xs">
                  <div>
                    <span className="font-extrabold text-amber-300">
                      {m.liveSuggestion.badge}:
                    </span>{' '}
                    <strong className="text-white">{m.liveSuggestion.actionLabel}</strong> (
                    {m.liveSuggestion.probabilityPct}%)
                  </div>
                  <a
                    href={m.liveSuggestion.deeplinkUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="font-extrabold text-[#00e639] hover:underline"
                  >
                    Odd {m.liveSuggestion.odd.toFixed(2)} • Abrir Betway ↗
                  </a>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {!loading && filtered.length === 0 && (
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-12 text-center text-xs text-slate-400">
          Nenhum jogo encontrado para este filtro neste momento. Clica em "Atualizar Jogos Agora" ou muda para "Todos os Jogos".
        </div>
      )}
    </div>
  );
};
