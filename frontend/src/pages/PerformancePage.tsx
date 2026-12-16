import React, { useEffect, useState } from 'react';
import { Award, CheckCircle, XCircle } from 'lucide-react';
import { api } from '../services/apiClient';

type PerfResponse = Awaited<ReturnType<typeof api.getPerformance>>;

export const PerformancePage: React.FC = () => {
  const [data, setData] = useState<PerfResponse | null>(null);

  useEffect(() => {
    api.getPerformance().then(setData);
  }, []);

  if (!data) {
    return (
      <div className="py-12 text-center text-xs text-slate-400">
        A carregar histórico de auditoria estatística...
      </div>
    );
  }

  const m = data.metrics;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white">
          Historical Performance & Auditor Report
        </h1>
        <p className="text-xs text-slate-400">
          Avaliação contínua pelo Performance Auditor Agent comparando previsões anteriores com resultados finais verificados.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-6">
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Jogos Auditados</div>
          <div className="mt-1 font-mono text-xl font-bold text-white">
            {m.audited_predictions_count}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Precisão Top Outcome</div>
          <div className="mt-1 font-mono text-xl font-bold text-emerald-400">
            {m.top_outcome_accuracy_pct !== null ? `${m.top_outcome_accuracy_pct}%` : '—'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Brier Score</div>
          <div className="mt-1 font-mono text-xl font-bold text-cyan-300">
            {m.avg_brier_score ?? '—'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Log Loss</div>
          <div className="mt-1 font-mono text-xl font-bold text-indigo-300">
            {m.avg_log_loss ?? '—'}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Ordens Liquidadas</div>
          <div className="mt-1 font-mono text-xl font-bold text-white">
            {m.settled_orders_count}
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">P&L Realizado / ROI</div>
          <div
            className={`mt-1 font-mono text-lg font-bold ${
              m.realized_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {m.realized_pnl >= 0 ? '+' : ''}
            {m.realized_pnl.toLocaleString()} {m.currency} ({m.roi_pct}%)
          </div>
        </div>
      </div>

      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-[#0d1323]">
        <div className="flex items-center gap-2 border-b border-slate-800 px-5 py-3.5 text-sm font-semibold text-white">
          <Award className="h-4 w-4 text-emerald-400" /> Histórico de Previsões Auditadas
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/80 text-[11px] uppercase text-slate-400">
            <tr>
              <th className="p-3.5">Data</th>
              <th className="p-3.5">Competição</th>
              <th className="p-3.5">Jogo</th>
              <th className="p-3.5">Resultado Real</th>
              <th className="p-3.5">Brier Score</th>
              <th className="p-3.5">Log Loss</th>
              <th className="p-3.5">Top Pick</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {data.audited_predictions.map((p) => (
              <tr key={p.match_id} className="hover:bg-slate-800/35">
                <td className="p-3.5 text-slate-400">
                  {new Date(p.kickoff_utc).toLocaleDateString()}
                </td>
                <td className="p-3.5 text-cyan-300">{p.competition}</td>
                <td className="p-3.5 font-semibold text-white">
                  {p.home_team} vs {p.away_team}
                </td>
                <td className="p-3.5 font-mono font-bold text-amber-300">{p.actual_outcome}</td>
                <td className="p-3.5 font-mono text-slate-200">{p.brier_score?.toFixed(4)}</td>
                <td className="p-3.5 font-mono text-slate-200">{p.log_loss?.toFixed(4)}</td>
                <td className="p-3.5">
                  {p.top_pick_correct ? (
                    <span className="inline-flex items-center gap-1 text-emerald-400">
                      <CheckCircle className="h-3.5 w-3.5" /> Correto
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 text-slate-400">
                      <XCircle className="h-3.5 w-3.5" /> Divergente
                    </span>
                  )}
                </td>
              </tr>
            ))}
            {data.audited_predictions.length === 0 && (
              <tr>
                <td colSpan={7} className="py-10 text-center text-slate-500">
                  Nenhum jogo terminado auditado ainda neste ciclo.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
