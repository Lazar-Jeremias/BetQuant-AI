import React, { useEffect, useState } from 'react';
import { Calculator, Sigma } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/apiClient';
import type { PredictionReport } from '../types/api';

export const MathLabPage: React.FC = () => {
  const [predictions, setPredictions] = useState<PredictionReport[]>([]);
  const [selectedId, setSelectedId] = useState('');

  useEffect(() => {
    api.getPredictions(true).then((res) => {
      const footballOnly = res.predictions.filter(
        (p) => p.math_prediction?.sport === 'FOOTBALL'
      );
      const list = footballOnly.length > 0 ? footballOnly : res.predictions;
      setPredictions(list);
      if (list.length > 0) setSelectedId(list[0].match_id);
    });
  }, []);

  const current = predictions.find((p) => p.match_id === selectedId);
  const mp = current?.math_prediction;

  const goalMarketsChart = mp
    ? [
        { market: 'Over 0.5', prob: +(mp.p_over_05 * 100).toFixed(1) },
        { market: 'Over 1.5', prob: +(mp.p_over_15 * 100).toFixed(1) },
        { market: 'Over 2.5', prob: +(mp.p_over_25 * 100).toFixed(1) },
        { market: 'Over 3.5', prob: +(mp.p_over_35 * 100).toFixed(1) },
        { market: 'BTTS Sim', prob: +(mp.p_btts_yes * 100).toFixed(1) },
        { market: '1ª Parte >0.5', prob: +(mp.p_first_half_over_05 * 100).toFixed(1) },
        { market: '2ª Parte >0.5', prob: +(mp.p_second_half_over_05 * 100).toFixed(1) },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">
            Mathematical & Quantitative Analysis Lab
          </h1>
          <p className="text-xs text-slate-400">
            Inspeção transparente de Poisson, Dixon-Coles (ρ), Shrinkage Bayesiano e 10.000 simulações de Monte Carlo (sem caixas-negras).
          </p>
        </div>

        <select
          value={selectedId}
          onChange={(e) => setSelectedId(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-900 px-4 py-2 text-xs font-semibold text-white"
        >
          {predictions.map((p) => (
            <option key={p.match_id} value={p.match_id}>
              {p.competition}: {p.home_team} vs {p.away_team}
            </option>
          ))}
        </select>
      </div>

      {current && mp && (
        <>
          {/* Mathematical Parameters Summary */}
          <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-5">
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">λ Casa (Expected Goals)</div>
              <div className="mt-1 font-mono text-xl font-bold text-cyan-300">
                {mp.expected_home_score}
              </div>
              <div className="text-[10px] text-slate-500">{current.home_team}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">μ Visitante (Expected Goals)</div>
              <div className="mt-1 font-mono text-xl font-bold text-amber-300">
                {mp.expected_away_score}
              </div>
              <div className="text-[10px] text-slate-500">{current.away_team}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Correlação Dixon-Coles (ρ)</div>
              <div className="mt-1 font-mono text-xl font-bold text-emerald-300">
                {mp.dixon_coles_rho}
              </div>
              <div className="text-[10px] text-slate-500">Ajuste 0-0, 1-0, 0-1, 1-1</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Peso Bayesiano Amostral</div>
              <div className="mt-1 font-mono text-xl font-bold text-indigo-300">
                {(mp.bayesian_shrinkage_weight * 100).toFixed(1)}%
              </div>
              <div className="text-[10px] text-slate-500">Shrinkage prior k=6.0 jogos</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Monte Carlo (10,000 runs)</div>
              <div className="mt-1 font-mono text-xl font-bold text-white">
                1: {(mp.monte_carlo_home_win * 100).toFixed(1)}%
              </div>
              <div className="text-[10px] text-slate-500">
                Analítico: {(mp.p_home_win * 100).toFixed(1)}%
              </div>
            </div>
          </div>

          {/* 6x6 Exact Score Matrix Heatmap & Goal Markets Chart */}
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
              <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                <Sigma className="h-4 w-4 text-emerald-400" /> Matriz Bivariada de Resultado Exato (0–5 Golos)
              </div>
              {Object.keys(mp.exact_score_matrix || {}).length > 0 ? (
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse text-center font-mono text-xs">
                    <thead>
                      <tr>
                        <th className="p-2 text-[10px] text-slate-400">Casa \ Fora</th>
                        {[0, 1, 2, 3, 4, 5].map((ag) => (
                          <th key={ag} className="p-2 text-amber-300">
                            {ag}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {[0, 1, 2, 3, 4, 5].map((hg) => (
                        <tr key={hg}>
                          <td className="p-2 font-bold text-cyan-300">{hg}</td>
                          {[0, 1, 2, 3, 4, 5].map((ag) => {
                            const pVal = mp.exact_score_matrix[`${hg}-${ag}`] || 0;
                            const intensity = Math.min(0.85, pVal * 5.5);
                            return (
                              <td
                                key={ag}
                                style={{
                                  backgroundColor: `rgba(16, 185, 129, ${intensity})`,
                                }}
                                className="rounded border border-slate-900 p-2 text-[11px] text-white"
                              >
                                {(pVal * 100).toFixed(1)}%
                              </td>
                            );
                          })}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="py-12 text-center text-xs text-slate-500">
                  Matriz de golos aplicável a confrontos de Futebol.
                </p>
              )}
            </div>

            <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
              <div className="mb-3 flex items-center gap-2 text-sm font-semibold text-white">
                <Calculator className="h-4 w-4 text-cyan-400" /> Distribuição de Mercados de Golos & Partes (%)
              </div>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={goalMarketsChart}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="market" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} domain={[0, 100]} unit="%" />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                    />
                    <Bar dataKey="prob" name="Probabilidade (%)" fill="#06b6d4" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="mt-3 grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-lg bg-slate-900 p-2">
                  <span className="text-slate-400">1º Golo Casa:</span>{' '}
                  <strong className="text-cyan-300">{(mp.p_first_goal_home * 100).toFixed(1)}%</strong>
                </div>
                <div className="rounded-lg bg-slate-900 p-2">
                  <span className="text-slate-400">Sem Golos (0-0):</span>{' '}
                  <strong className="text-slate-200">{(mp.p_no_goal * 100).toFixed(1)}%</strong>
                </div>
                <div className="rounded-lg bg-slate-900 p-2">
                  <span className="text-slate-400">1º Golo Fora:</span>{' '}
                  <strong className="text-amber-300">{(mp.p_first_goal_away * 100).toFixed(1)}%</strong>
                </div>
              </div>
            </div>
          </div>

          {/* Methodology Transparency Card */}
          <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
            <h3 className="text-sm font-semibold text-white">Pipeline Matemático Aplicado</h3>
            <div className="mt-2 grid gap-2 sm:grid-cols-2">
              {mp.methodology.map((step, idx) => (
                <div
                  key={idx}
                  className="rounded-xl border border-slate-800 bg-slate-900/70 px-3.5 py-2.5 text-xs text-slate-300"
                >
                  {idx + 1}. {step}
                </div>
              ))}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
