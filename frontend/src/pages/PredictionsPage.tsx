import React, { useEffect, useState } from 'react';
import { BrainCircuit, CheckCircle2, Eye, ShieldAlert } from 'lucide-react';
import { api } from '../services/apiClient';
import type { PredictionReport } from '../types/api';

interface Props {
  onSelectMatch: (matchId: string) => void;
}

export const PredictionsPage: React.FC<Props> = ({ onSelectMatch }) => {
  const [predictions, setPredictions] = useState<PredictionReport[]>([]);
  const [filterMode, setFilterMode] = useState<'ALL' | 'VALUE'>('ALL');
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    setLoading(true);
    api
      .getPredictions(true)
      .then((res) => setPredictions(res.predictions))
      .finally(() => setLoading(false));
  }, []);

  const visible =
    filterMode === 'VALUE'
      ? predictions.filter((p) => p.recommendation_code === 'VALUE_OPPORTUNITY')
      : predictions;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">
            AI Betting Intelligence — Match Decision Reports
          </h1>
          <p className="text-xs text-slate-400">
            Relatórios transparentes gerados pelos 12 agentes especializados (inclui decisões NO BET quando a evidência estatística é insuficiente).
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setFilterMode('ALL')}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold ${
              filterMode === 'ALL' ? 'bg-cyan-600 text-white' : 'border border-slate-800 bg-[#0d1323] text-slate-300'
            }`}
          >
            Todos ({predictions.length})
          </button>
          <button
            onClick={() => setFilterMode('VALUE')}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold ${
              filterMode === 'VALUE'
                ? 'bg-emerald-600 text-white'
                : 'border border-slate-800 bg-[#0d1323] text-slate-300'
            }`}
          >
            Apenas +EV Recomendados (
            {predictions.filter((p) => p.recommendation_code === 'VALUE_OPPORTUNITY').length})
          </button>
        </div>
      </div>

      {loading && (
        <div className="py-12 text-center text-xs text-slate-400">A carregar relatórios multi-agente...</div>
      )}

      <div className="grid gap-4 lg:grid-cols-2">
        {visible.map((p) => {
          const mp = p.math_prediction;
          const isValue = p.recommendation_code === 'VALUE_OPPORTUNITY';

          return (
            <div
              key={p.match_id}
              className={`rounded-2xl border p-5 transition ${
                isValue
                  ? 'border-emerald-500/40 bg-gradient-to-br from-[#0d192b] to-[#0b1f22]'
                  : 'border-slate-800 bg-[#0d1323]'
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div>
                  <span className="text-[11px] font-semibold text-cyan-400">{p.competition}</span>
                  <h3 className="mt-0.5 text-base font-bold text-white">
                    {p.home_team} vs {p.away_team}
                  </h3>
                  <p className="text-[11px] text-slate-400">
                    {new Date(p.kickoff_utc).toLocaleString()} • Confiança Consenso:{' '}
                    <span className="font-mono text-slate-200">
                      {(p.consensus_confidence * 100).toFixed(1)}%
                    </span>
                  </p>
                </div>
                <span
                  className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold ${
                    isValue
                      ? 'bg-emerald-500/20 text-emerald-300'
                      : 'bg-slate-800 text-slate-400'
                  }`}
                >
                  {isValue ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : (
                    <ShieldAlert className="h-3.5 w-3.5" />
                  )}
                  {isValue ? 'VALUE DETECTED' : 'NO BET'}
                </span>
              </div>

              <div className="mt-3 rounded-xl border border-slate-800/90 bg-slate-950/60 p-3 text-xs font-semibold text-slate-200">
                {p.headline}
              </div>

              {/* Key Model Indicators */}
              <div className="mt-3 grid grid-cols-4 gap-2 text-center text-xs">
                <div className="rounded-lg bg-slate-900/80 p-2">
                  <div className="text-[10px] text-slate-400">Casa</div>
                  <div className="font-mono font-bold text-cyan-300">
                    {(mp.p_home_win * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="rounded-lg bg-slate-900/80 p-2">
                  <div className="text-[10px] text-slate-400">Empate</div>
                  <div className="font-mono font-bold text-slate-200">
                    {(mp.p_draw * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="rounded-lg bg-slate-900/80 p-2">
                  <div className="text-[10px] text-slate-400">Visitante</div>
                  <div className="font-mono font-bold text-cyan-300">
                    {(mp.p_away_win * 100).toFixed(1)}%
                  </div>
                </div>
                <div className="rounded-lg bg-slate-900/80 p-2">
                  <div className="text-[10px] text-slate-400">xG Total / O2.5</div>
                  <div className="font-mono font-bold text-amber-300">
                    {mp.expected_total_score} ({(mp.p_over_25 * 100).toFixed(0)}%)
                  </div>
                </div>
              </div>

              {/* Supporting Evidence */}
              {p.supporting_evidence.length > 0 && (
                <ul className="mt-3 space-y-1 text-[11px] text-slate-300">
                  {p.supporting_evidence.slice(0, 2).map((ev, i) => (
                    <li key={i} className="truncate">
                      • {ev}
                    </li>
                  ))}
                </ul>
              )}

              <div className="mt-4 flex items-center justify-between border-t border-slate-800/80 pt-3">
                <span className="inline-flex items-center gap-1 text-[11px] text-slate-400">
                  <BrainCircuit className="h-3.5 w-3.5 text-emerald-400" /> {p.agent_reports.length} Agentes Consultados
                </span>
                <button
                  onClick={() => onSelectMatch(p.match_id)}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-cyan-300 hover:bg-slate-700"
                >
                  <Eye className="h-3.5 w-3.5" /> Inspecionar Raciocínio Completo
                </button>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
