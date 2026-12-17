import React, { useEffect, useState } from 'react';
import { History, Search, Swords } from 'lucide-react';
import {
  fetchRealPairHistory,
  type PairHistoryReport,
  type TeamRecentProfile,
  type WatchedMatch,
} from '../services/onlineIntelligenceEngine';

interface Props {
  matches: WatchedMatch[];
  initialHome: string;
  initialAway: string;
}

export const TeamHistoryH2HPage: React.FC<Props> = ({
  matches,
  initialHome,
  initialAway,
}) => {
  const [homeInput, setHomeInput] = useState(initialHome || matches[0]?.homeTeam || 'Arsenal');
  const [awayInput, setAwayInput] = useState(initialAway || matches[0]?.awayTeam || 'Chelsea');
  const [loading, setLoading] = useState(false);
  const [report, setReport] = useState<PairHistoryReport | null>(null);

  const runSearch = async (h: string, a: string) => {
    if (!h.trim() || !a.trim()) return;
    setLoading(true);
    try {
      const res = await fetchRealPairHistory(h.trim(), a.trim());
      setReport(res);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (initialHome && initialAway) {
      setHomeInput(initialHome);
      setAwayInput(initialAway);
      runSearch(initialHome, initialAway);
    } else if (!report) {
      runSearch(homeInput, awayInput);
    }
  }, [initialHome, initialAway]);

  const badgeColor = (b: 'V' | 'E' | 'D') => {
    if (b === 'V') return 'bg-emerald-500 text-slate-950';
    if (b === 'E') return 'bg-amber-400 text-slate-950';
    return 'bg-rose-500 text-white';
  };

  const renderTeamCard = (prof: TeamRecentProfile, label: string) => (
    <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
        <div>
          <span className="text-[11px] font-bold uppercase text-cyan-400">{label}</span>
          <h3 className="text-lg font-black text-white">{prof.resolvedName}</h3>
        </div>
        <div className="flex gap-1">
          {prof.formBadges.map((b, i) => (
            <span
              key={i}
              className={`flex h-6 w-6 items-center justify-center rounded-md font-mono text-xs font-black ${badgeColor(
                b
              )}`}
            >
              {b}
            </span>
          ))}
        </div>
      </div>

      {prof.played > 0 ? (
        <>
          <div className="mt-3 grid grid-cols-4 gap-2 text-center text-xs">
            <div className="rounded-xl bg-slate-900 p-2.5">
              <div className="text-[10px] text-slate-400">V / E / D</div>
              <div className="mt-0.5 font-mono font-bold text-white">
                {prof.wins}/{prof.draws}/{prof.losses}
              </div>
            </div>
            <div className="rounded-xl bg-slate-900 p-2.5">
              <div className="text-[10px] text-slate-400">Golos Marcados</div>
              <div className="mt-0.5 font-mono font-bold text-emerald-400">
                {prof.avgGoalsFor}/jogo
              </div>
            </div>
            <div className="rounded-xl bg-slate-900 p-2.5">
              <div className="text-[10px] text-slate-400">Golos Sofridos</div>
              <div className="mt-0.5 font-mono font-bold text-rose-400">
                {prof.avgGoalsAgainst}/jogo
              </div>
            </div>
            <div className="rounded-xl bg-slate-900 p-2.5">
              <div className="text-[10px] text-slate-400">+2.5 Golos / BTTS</div>
              <div className="mt-0.5 font-mono font-bold text-amber-300">
                {prof.over25RatePct}% / {prof.bttsRatePct}%
              </div>
            </div>
          </div>

          <div className="mt-4 space-y-1.5">
            <div className="text-xs font-bold text-slate-300">
              Últimos Jogos Oficiais Verificados:
            </div>
            {prof.recentMatches.map((m, idx) => (
              <div
                key={idx}
                className="flex items-center justify-between rounded-lg border border-slate-800/80 bg-slate-950/60 px-3 py-2 text-xs"
              >
                <span className="font-mono text-[11px] text-slate-400">{m.date}</span>
                <span className="truncate px-2 font-medium text-slate-200">
                  {m.homeTeam}{' '}
                  <strong className="mx-1 rounded bg-slate-800 px-1.5 py-0.5 font-mono text-amber-300">
                    {m.homeScore} - {m.awayScore}
                  </strong>{' '}
                  {m.awayTeam}
                </span>
              </div>
            ))}
          </div>
        </>
      ) : (
        <p className="py-8 text-center text-xs text-slate-400">
          Sem arquivo de época disponível nos registos públicos da ESPN para "{prof.teamName}" (nenhum dado falso é inventado).
        </p>
      )}
    </div>
  );

  return (
    <div className="space-y-6">
      {/* Header & Pair Selector */}
      <div className="rounded-2xl border border-cyan-500/30 bg-gradient-to-r from-[#091528] to-[#0d1323] p-5">
        <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-cyan-400">
          <Swords className="h-4 w-4" /> Histórico Real entre Pares de Equipas & Forma Recente
        </div>
        <h1 className="mt-1 text-xl font-black text-white">
          Consultar Confrontos Diretos (H2H) e Últimos Resultados Oficiais
        </h1>
        <p className="mt-1 text-xs text-slate-300">
          Escolhe qualquer jogo da lista da Betway Moçambique abaixo ou escreve o nome de duas equipas para estudar o histórico real antes de apostares.
        </p>

        {/* Quick Select from Active Betway MZ Matches */}
        <div className="mt-4 grid gap-3 lg:grid-cols-12">
          <div className="lg:col-span-5">
            <label className="block text-[11px] font-semibold text-slate-400">
              Escolher Jogo Direto da Lista Betway MZ:
            </label>
            <select
              onChange={(e) => {
                const found = matches.find((m) => m.matchId === e.target.value);
                if (found) {
                  setHomeInput(found.homeTeam);
                  setAwayInput(found.awayTeam);
                  runSearch(found.homeTeam, found.awayTeam);
                }
              }}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
            >
              <option value="">-- Selecionar um jogo de hoje da Betway --</option>
              {matches.map((m) => (
                <option key={m.matchId} value={m.matchId}>
                  [{m.competition}] {m.homeTeam} vs {m.awayTeam}
                </option>
              ))}
            </select>
          </div>

          <div className="lg:col-span-3">
            <label className="block text-[11px] font-semibold text-slate-400">Equipa Casa:</label>
            <input
              value={homeInput}
              onChange={(e) => setHomeInput(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
              placeholder="Ex: Arsenal"
            />
          </div>

          <div className="lg:col-span-3">
            <label className="block text-[11px] font-semibold text-slate-400">
              Equipa Visitante:
            </label>
            <input
              value={awayInput}
              onChange={(e) => setAwayInput(e.target.value)}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
              placeholder="Ex: Chelsea"
            />
          </div>

          <div className="flex items-end lg:col-span-1">
            <button
              onClick={() => runSearch(homeInput, awayInput)}
              disabled={loading}
              className="inline-flex w-full items-center justify-center gap-1 rounded-xl bg-cyan-600 px-3 py-2 text-xs font-extrabold text-white hover:bg-cyan-500"
            >
              <Search className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {loading && (
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-12 text-center text-xs text-slate-300">
          A consultar arquivos históricos oficiais online para <strong>{homeInput}</strong> vs{' '}
          <strong>{awayInput}</strong>...
        </div>
      )}

      {!loading && report && (
        <div className="space-y-6">
          {/* Analytical Summary Box */}
          <div className="rounded-2xl border border-emerald-500/35 bg-[#0b1922] p-5">
            <h2 className="flex items-center gap-2 text-sm font-black text-emerald-400">
              <History className="h-4 w-4" /> Resumo da Análise Histórica ({report.homeTeam} vs{' '}
              {report.awayTeam})
            </h2>
            <ul className="mt-2.5 space-y-1.5 text-xs text-slate-200">
              {report.analyticalConclusion.map((line, i) => (
                <li key={i}>• {line}</li>
              ))}
            </ul>
          </div>

          {/* Direct Head-to-Head Encounters */}
          <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
              <h3 className="text-sm font-black text-white">
                Confrontos Diretos Anteriores (H2H Verificados: {report.h2hSummary.total})
              </h3>
              {report.h2hSummary.total > 0 && (
                <div className="flex gap-3 font-mono text-xs">
                  <span className="text-emerald-400">
                    {report.homeTeam}: {report.h2hSummary.homeWins}V
                  </span>
                  <span className="text-amber-300">Empates: {report.h2hSummary.draws}</span>
                  <span className="text-cyan-300">
                    {report.awayTeam}: {report.h2hSummary.awayWins}V
                  </span>
                  <span className="text-slate-400">
                    Média {report.h2hSummary.avgTotalGoals} golos
                  </span>
                </div>
              )}
            </div>

            {report.h2hMatches.length > 0 ? (
              <div className="mt-3 divide-y divide-slate-800/70">
                {report.h2hMatches.map((m, idx) => (
                  <div
                    key={idx}
                    className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-xs"
                  >
                    <span className="font-mono text-slate-400">
                      {m.date} • <span className="text-cyan-300">{m.competition}</span>
                    </span>
                    <span className="font-bold text-white">
                      {m.homeTeam}{' '}
                      <span className="mx-2 rounded bg-slate-800 px-2 py-0.5 font-mono text-amber-300">
                        {m.homeScore} - {m.awayScore}
                      </span>{' '}
                      {m.awayTeam}
                    </span>
                    <span className="text-[10px] text-slate-500">{m.source}</span>
                  </div>
                ))}
              </div>
            ) : (
              <p className="py-6 text-center text-xs text-slate-400">
                Sem confrontos diretos recentes encontrados nos arquivos abertos — consulta abaixo o desempenho individual recente de cada equipa!
              </p>
            )}
          </div>

          {/* Side-by-Side Recent Form & Matches */}
          <div className="grid gap-5 lg:grid-cols-2">
            {renderTeamCard(report.homeProfile, 'Desempenho Recente • Equipa Casa')}
            {renderTeamCard(report.awayProfile, 'Desempenho Recente • Equipa Visitante')}
          </div>
        </div>
      )}
    </div>
  );
};
