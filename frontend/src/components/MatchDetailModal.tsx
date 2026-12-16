import React, { useEffect, useState } from 'react';
import { X, ExternalLink, AlertTriangle, CheckCircle2, Cpu, ShieldAlert } from 'lucide-react';
import { api } from '../services/apiClient';
import type { FixtureItem, PredictionReport } from '../types/api';

interface Props {
  matchId: string | null;
  onClose: () => void;
}

export const MatchDetailModal: React.FC<Props> = ({ matchId, onClose }) => {
  const [loading, setLoading] = useState(false);
  const [data, setData] = useState<
    (FixtureItem & { full_decision_report: PredictionReport | null }) | null
  >(null);

  useEffect(() => {
    if (!matchId) return;
    setLoading(true);
    api
      .getFixtureDetail(matchId)
      .then((res) => setData(res))
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [matchId]);

  if (!matchId) return null;

  const rep = data?.full_decision_report;
  const mp = rep?.math_prediction;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
      <div className="max-h-[90vh] w-full max-w-5xl overflow-y-auto rounded-2xl border border-slate-800 bg-[#0d1323] p-6 shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-800 pb-4">
          <div>
            <span className="rounded bg-cyan-500/15 px-2.5 py-0.5 text-xs font-semibold text-cyan-400">
              {data?.competition || 'Carregando...'} • {data?.country}
            </span>
            <h2 className="mt-2 text-2xl font-bold text-white">
              {data ? `${data.home_team} vs ${data.away_team}` : 'A carregar relatório...'}
            </h2>
            {data && (
              <p className="mt-1 text-xs text-slate-400">
                Kickoff: {new Date(data.kickoff_utc).toLocaleString()} • Fonte: {data.provenance.source} ({data.provenance.quality_status})
              </p>
            )}
          </div>
          <button
            onClick={onClose}
            className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {loading && (
          <div className="py-16 text-center text-sm text-slate-400">
            A carregar análise multi-agente e matrizes matemáticas...
          </div>
        )}

        {!loading && data && rep && mp && (
          <div className="mt-5 space-y-6">
            {/* Final Decision Banner */}
            <div
              className={`rounded-xl border p-4 ${
                rep.recommendation_code === 'VALUE_OPPORTUNITY'
                  ? 'border-emerald-500/40 bg-emerald-500/10'
                  : 'border-slate-700 bg-slate-900/70'
              }`}
            >
              <div className="flex flex-wrap items-center justify-between gap-4">
                <div>
                  <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
                    {rep.recommendation_code === 'VALUE_OPPORTUNITY' ? (
                      <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                    ) : (
                      <ShieldAlert className="h-4 w-4 text-amber-400" />
                    )}
                    Decisão Final do Consenso Multi-Agente
                  </div>
                  <p className="mt-1 text-lg font-bold text-white">{rep.headline}</p>
                  <p className="mt-0.5 text-xs text-slate-300">
                    Confiança de Consenso: {(rep.consensus_confidence * 100).toFixed(1)}% • Modelo xG/Score Esperado:{' '}
                    {mp.expected_home_score} - {mp.expected_away_score} (Total {mp.expected_total_score})
                  </p>
                </div>
                {data.bookmaker_target_url && (
                  <a
                    href={data.bookmaker_target_url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
                  >
                    Rever na Betway Moçambique <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </div>

            {/* Probabilities Grid */}
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
              {[
                { label: 'Casa (1)', val: mp.p_home_win },
                { label: 'Empate (X)', val: mp.p_draw },
                { label: 'Fora (2)', val: mp.p_away_win },
                { label: 'Over 1.5', val: mp.p_over_15 },
                { label: 'Over 2.5', val: mp.p_over_25 },
                { label: 'Under 3.5', val: mp.p_under_35 },
                { label: 'BTTS (Sim)', val: mp.p_btts_yes },
              ].map((item) => (
                <div
                  key={item.label}
                  className="rounded-xl border border-slate-800 bg-[#11192e] p-3 text-center"
                >
                  <div className="text-[11px] text-slate-400">{item.label}</div>
                  <div className="mt-1 text-lg font-bold text-cyan-300">
                    {(item.val * 100).toFixed(1)}%
                  </div>
                </div>
              ))}
            </div>

            {/* Evaluated Market Pricing vs Model */}
            {rep.evaluated_markets.length > 0 && (
              <div>
                <h3 className="mb-2 text-sm font-semibold text-slate-200">
                  Comparação de Odds vs Probabilidade Matemática (Remoção de Margem)
                </h3>
                <div className="overflow-x-auto rounded-xl border border-slate-800">
                  <table className="w-full text-left text-xs">
                    <thead className="bg-slate-900/90 text-slate-400">
                      <tr>
                        <th className="p-2.5">Mercado</th>
                        <th className="p-2.5">Seleção</th>
                        <th className="p-2.5">Fonte / Casa</th>
                        <th className="p-2.5">Odd</th>
                        <th className="p-2.5">Prob. Implícita</th>
                        <th className="p-2.5">Prob. Modelo</th>
                        <th className="p-2.5">Expected Value</th>
                        <th className="p-2.5">Stake Kelly</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-800/80">
                      {rep.evaluated_markets.map((m, idx) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="p-2.5 font-medium text-slate-200">{m.market}</td>
                          <td className="p-2.5 font-semibold text-white">{m.selection}</td>
                          <td className="p-2.5 text-slate-400">{m.bookmaker}</td>
                          <td className="p-2.5 font-mono text-amber-300">{m.decimal_odds.toFixed(2)}</td>
                          <td className="p-2.5 font-mono">{(m.implied_probability * 100).toFixed(1)}%</td>
                          <td className="p-2.5 font-mono text-cyan-300">{(m.model_probability * 100).toFixed(1)}%</td>
                          <td
                            className={`p-2.5 font-mono font-bold ${
                              m.expected_value > 0 ? 'text-emerald-400' : 'text-rose-400'
                            }`}
                          >
                            {m.expected_value >= 0 ? '+' : ''}
                            {(m.expected_value * 100).toFixed(2)}%
                          </td>
                          <td className="p-2.5 font-mono text-slate-300">
                            {m.recommended_stake_amount > 0
                              ? `${m.recommended_stake_amount.toFixed(0)} (${(m.recommended_stake_pct * 100).toFixed(2)}%)`
                              : '—'}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Conflicts & Missing Info */}
            {(rep.conflicts_identified.length > 0 || rep.missing_information.length > 0) && (
              <div className="grid gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-3.5">
                  <div className="flex items-center gap-2 text-xs font-semibold text-amber-400">
                    <AlertTriangle className="h-4 w-4" /> Conflitos / Alertas entre Agentes
                  </div>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-300">
                    {rep.conflicts_identified.length > 0 ? (
                      rep.conflicts_identified.map((c, i) => <li key={i}>{c}</li>)
                    ) : (
                      <li>Nenhum conflito analítico detetado entre os modelos.</li>
                    )}
                  </ul>
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5">
                  <div className="text-xs font-semibold text-slate-300">
                    Limitações / Informação Pendente
                  </div>
                  <ul className="mt-2 list-disc space-y-1 pl-4 text-xs text-slate-400">
                    {rep.missing_information.map((mi, i) => (
                      <li key={i}>{mi}</li>
                    ))}
                  </ul>
                </div>
              </div>
            )}

            {/* All Specialist Agent Execution Trace */}
            <div>
              <h3 className="mb-2 flex items-center gap-2 text-sm font-semibold text-slate-200">
                <Cpu className="h-4 w-4 text-emerald-400" /> Relatórios Individuais dos Agentes Especializados ({rep.agent_reports.length})
              </h3>
              <div className="grid gap-2.5 md:grid-cols-2">
                {rep.agent_reports.map((ag) => (
                  <div
                    key={ag.agent_id}
                    className="rounded-xl border border-slate-800 bg-[#11192e] p-3"
                  >
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-bold text-emerald-300">{ag.agent_name}</span>
                      <span className="font-mono text-[10px] text-slate-400">
                        {ag.status} • {ag.execution_ms.toFixed(1)} ms
                      </span>
                    </div>
                    <p className="mt-1.5 text-xs leading-relaxed text-slate-300">{ag.summary}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
};
