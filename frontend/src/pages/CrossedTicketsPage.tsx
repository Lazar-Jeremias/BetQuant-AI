import React, { useState } from 'react';
import {
  Award,
  CheckCircle2,
  ExternalLink,
  Flame,
  History,
  ShieldCheck,
  Ticket,
} from 'lucide-react';
import type { CrossedMultiTicket, StudiedPick } from '../services/onlineIntelligenceEngine';

interface Props {
  top5: StudiedPick[];
  top10: StudiedPick[];
  safeTickets: CrossedMultiTicket[];
  target1000Tickets: CrossedMultiTicket[];
  onInspectHistory: (home: string, away: string) => void;
}

export const CrossedTicketsPage: React.FC<Props> = ({
  top5,
  top10,
  safeTickets,
  target1000Tickets,
  onInspectHistory,
}) => {
  const [section, setSection] = useState<'TARGET_1000' | 'SAFE_CROSS' | 'TOP_LISTS'>('TARGET_1000');
  const [stakeMt, setStakeMt] = useState<number>(20); // User's exact simulation base: 20 MT (max 200 MT)

  const handleStakeChange = (val: number) => {
    setStakeMt(Math.max(10, Math.min(200, val)));
  };

  const renderTicketCard = (tk: CrossedMultiTicket, idx: number) => {
    const payout = Math.round(stakeMt * tk.combinedOdds);
    const hits1000 = payout >= 1000;

    return (
      <div
        key={tk.id}
        className={`flex flex-col justify-between rounded-2xl border p-5 shadow-lg ${
          hits1000
            ? 'border-emerald-500/45 bg-gradient-to-b from-[#0c1a2c] to-[#091c18]'
            : 'border-slate-800 bg-[#0d1323]'
        }`}
      >
        <div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span className="rounded-lg bg-emerald-500/20 px-2.5 py-1 font-mono text-xs font-extrabold text-emerald-300">
              BILHETE #{idx + 1} • {tk.legsCount} JOGOS CRUZADOS
            </span>
            <span className="rounded-lg bg-amber-500/15 px-2.5 py-1 font-mono text-xs font-black text-amber-300">
              Odd Total: {tk.combinedOdds.toFixed(2)}x
            </span>
          </div>

          <h3 className="mt-2.5 text-base font-extrabold text-white">{tk.title}</h3>
          <p className="mt-0.5 text-xs text-slate-300">{tk.subtitle}</p>
          <p className="mt-1 text-[11px] text-cyan-300">💡 {tk.analysisNote}</p>

          {/* Payout Highlight Box */}
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#00a826]/40 bg-[#071f14] px-3.5 py-2.5">
            <div className="text-xs text-slate-200">
              Com aposta de <strong className="text-white">{stakeMt} MT</strong>:
            </div>
            <div className="font-mono text-base font-black text-[#00e639]">
              Ganho Potencial: {payout.toLocaleString()} MT
            </div>
          </div>

          {/* All Studied Legs */}
          <div className="mt-3.5 space-y-2">
            {tk.legs.map((leg, lIdx) => (
              <div
                key={`${tk.id}-${leg.matchId}`}
                className="rounded-xl border border-slate-800/90 bg-slate-950/75 p-3 text-xs"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-bold text-white">
                    {lIdx + 1}. {leg.homeTeam} vs {leg.awayTeam}
                  </span>
                  <span className="shrink-0 rounded bg-amber-500/15 px-2 py-0.5 font-mono font-bold text-amber-300">
                    @{leg.decimalOdds.toFixed(2)}
                  </span>
                </div>

                <div className="mt-1 flex flex-wrap items-center justify-between gap-2">
                  <span className="font-extrabold text-[#00e639]">
                    👉 Apostar: {leg.betOnLabel}
                  </span>
                  <span className="rounded bg-emerald-500/15 px-2 py-0.5 font-mono text-[11px] font-bold text-emerald-300">
                    Probabilidade: {leg.probabilityPct}%
                  </span>
                </div>

                <p className="mt-1 text-[11px] text-slate-400">{leg.analysisSummary}</p>

                <div className="mt-1.5 flex items-center justify-between text-[10px] text-slate-500">
                  <span>
                    {leg.country} • {leg.competition} •{' '}
                    {new Date(leg.kickoffUtc).toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    })}
                  </span>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onInspectHistory(leg.homeTeam, leg.awayTeam)}
                      className="text-cyan-400 hover:underline"
                    >
                      Ver H2H
                    </button>
                    <a
                      href={leg.deeplinkUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-0.5 font-bold text-emerald-400 hover:underline"
                    >
                      Selecionar na Betway <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-6">
      {/* Friendly Staking Header (20 MT -> >1000 MT, Max 200 MT) */}
      <div className="rounded-2xl border border-emerald-500/35 bg-gradient-to-r from-[#071a13] via-[#0c1f2e] to-[#0d1323] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-emerald-400">
              <Ticket className="h-4 w-4" /> Cruzamento Inteligente de Bilhetes Múltiplos • Teto Máximo 200 MT
            </div>
            <h1 className="mt-1 text-xl font-black text-white">
              Listas Top 5, Top 10 & Múltiplas de 20 MT para Ganhar Acima de 1.000 MT
            </h1>
            <p className="mt-1 text-xs text-slate-300">
              Com <strong>20 MT por bilhete</strong>, podes entrar manualmente na Betway e montar até{' '}
              <strong>8 a 10 bilhetes múltiplos diferentes</strong> gastando no máximo <strong>160 a 200 MT no total</strong>. Basta{' '}
              <strong className="text-[#00e639]">1 único bilhete bater</strong> para receberes mais de <strong>1.000 MT</strong>!
            </p>
          </div>

          {/* Stake Simulator (20 MT to 200 MT max) */}
          <div className="rounded-xl border border-slate-700 bg-slate-950/90 p-3.5">
            <div className="text-[11px] font-bold text-slate-300">
              Simular Valor por Bilhete (Máx. 200 MT):
            </div>
            <div className="mt-2 flex items-center gap-1.5">
              {[20, 50, 100, 200].map((val) => (
                <button
                  key={val}
                  onClick={() => handleStakeChange(val)}
                  className={`rounded-lg px-2.5 py-1.5 font-mono text-xs font-extrabold transition ${
                    stakeMt === val
                      ? 'bg-[#00a826] text-white'
                      : 'bg-slate-800 text-slate-300 hover:bg-slate-700'
                  }`}
                >
                  {val} MT
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Section Switcher */}
      <div className="flex flex-wrap gap-2.5">
        <button
          onClick={() => setSection('TARGET_1000')}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-extrabold transition ${
            section === 'TARGET_1000'
              ? 'bg-[#00a826] text-white shadow-lg'
              : 'border border-slate-800 bg-[#0d1323] text-slate-300 hover:bg-slate-800'
          }`}
        >
          <Flame className="h-4 w-4" /> Múltiplas 20 MT → +1.000 MT ({target1000Tickets.length} Bilhetes Cruzados)
        </button>

        <button
          onClick={() => setSection('SAFE_CROSS')}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-extrabold transition ${
            section === 'SAFE_CROSS'
              ? 'bg-cyan-600 text-white shadow-lg'
              : 'border border-slate-800 bg-[#0d1323] text-slate-300 hover:bg-slate-800'
          }`}
        >
          <ShieldCheck className="h-4 w-4" /> Bilhetes Curtos Mais Seguros ({safeTickets.length} Cruzamentos Top 5)
        </button>

        <button
          onClick={() => setSection('TOP_LISTS')}
          className={`inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-xs font-extrabold transition ${
            section === 'TOP_LISTS'
              ? 'bg-emerald-600 text-white shadow-lg'
              : 'border border-slate-800 bg-[#0d1323] text-slate-300 hover:bg-slate-800'
          }`}
        >
          <Award className="h-4 w-4" /> Lista Individual Top 5 & Top 10 Palpites Estudados
        </button>
      </div>

      {/* SECTION 1: 20 MT -> >1,000 MT MULTI-TICKETS */}
      {section === 'TARGET_1000' && (
        <div className="grid gap-5 lg:grid-cols-2">
          {target1000Tickets.map((tk, idx) => renderTicketCard(tk, idx))}
        </div>
      )}

      {/* SECTION 2: SAFE CROSSED TOP 5 TICKETS */}
      {section === 'SAFE_CROSS' && (
        <div className="grid gap-5 lg:grid-cols-2">
          {safeTickets.map((tk, idx) => renderTicketCard(tk, idx))}
        </div>
      )}

      {/* SECTION 3: TOP 5 & TOP 10 STUDIED PICKS */}
      {section === 'TOP_LISTS' && (
        <div className="space-y-6">
          <div>
            <h2 className="mb-3 text-base font-black text-emerald-400">
              🏆 TOP 5 — Os 5 Palpites de Maior Probabilidade do Dia
            </h2>
            <div className="grid gap-3.5 md:grid-cols-2 xl:grid-cols-5">
              {top5.map((p) => (
                <div
                  key={`t5-${p.matchId}`}
                  className="flex flex-col justify-between rounded-2xl border border-emerald-500/40 bg-[#0c1a27] p-4"
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <span className="rounded bg-emerald-500 px-2 py-0.5 font-mono text-[11px] font-black text-slate-950">
                        TOP #{p.rank}
                      </span>
                      <span className="font-mono text-sm font-black text-amber-300">
                        Odd {p.decimalOdds.toFixed(2)}
                      </span>
                    </div>
                    <div className="mt-2 text-sm font-bold text-white">
                      {p.homeTeam} vs {p.awayTeam}
                    </div>
                    <div className="text-[11px] text-cyan-300">
                      {p.country} • {p.competition}
                    </div>
                    <div className="mt-2 rounded-lg bg-emerald-500/15 p-2 text-xs font-extrabold text-[#00e639]">
                      👉 {p.betOnLabel} ({p.probabilityPct}%)
                    </div>
                    <p className="mt-2 text-[11px] text-slate-300">{p.analysisSummary}</p>
                  </div>
                  <div className="mt-3 flex items-center justify-between border-t border-slate-800 pt-2.5 text-[11px]">
                    <button
                      onClick={() => onInspectHistory(p.homeTeam, p.awayTeam)}
                      className="inline-flex items-center gap-1 font-bold text-cyan-300 hover:underline"
                    >
                      <History className="h-3 w-3" /> H2H
                    </button>
                    <a
                      href={p.deeplinkUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-extrabold text-emerald-400 hover:underline"
                    >
                      Abrir Betway <ExternalLink className="h-3 w-3" />
                    </a>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h2 className="mb-3 text-base font-black text-cyan-400">
              📋 TOP 10 COMPLETO — Lista Estudada (Quem Ganha, Probabilidade & Resumo)
            </h2>
            <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-[#0d1323]">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 bg-slate-900/90 text-[11px] uppercase text-slate-400">
                  <tr>
                    <th className="p-3.5">#</th>
                    <th className="p-3.5">Jogo & Campeonato</th>
                    <th className="p-3.5">Apostar No Quê</th>
                    <th className="p-3.5">Probabilidade</th>
                    <th className="p-3.5">Odd Betway</th>
                    <th className="p-3.5">Resumo da Análise</th>
                    <th className="p-3.5 text-right">Ações</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80">
                  {top10.map((p) => (
                    <tr key={`t10-${p.matchId}`} className="hover:bg-slate-800/35">
                      <td className="p-3.5 font-mono font-black text-emerald-400">#{p.rank}</td>
                      <td className="p-3.5">
                        <div className="font-bold text-white">
                          {p.homeTeam} vs {p.awayTeam}
                        </div>
                        <div className="text-[11px] text-cyan-300">
                          {p.country} • {p.competition}
                        </div>
                      </td>
                      <td className="p-3.5">
                        <div className="inline-flex items-center gap-1 font-extrabold text-[#00e639]">
                          <CheckCircle2 className="h-3.5 w-3.5" /> {p.betOnLabel}
                        </div>
                        <div className="text-[10px] text-slate-400">{p.marketLabel}</div>
                      </td>
                      <td className="p-3.5 font-mono text-sm font-black text-emerald-300">
                        {p.probabilityPct}%
                      </td>
                      <td className="p-3.5 font-mono text-sm font-bold text-amber-300">
                        {p.decimalOdds.toFixed(2)}
                      </td>
                      <td className="p-3.5 max-w-xs text-[11px] text-slate-300">
                        {p.analysisSummary}
                      </td>
                      <td className="p-3.5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <button
                            onClick={() => onInspectHistory(p.homeTeam, p.awayTeam)}
                            className="rounded-lg border border-slate-700 bg-slate-900 px-2.5 py-1.5 text-[11px] font-bold text-cyan-300 hover:bg-slate-800"
                          >
                            Histórico
                          </button>
                          <a
                            href={p.deeplinkUrl}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-lg bg-[#00a826] px-3 py-1.5 text-[11px] font-extrabold text-white hover:bg-[#00c42d]"
                          >
                            Betway <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
