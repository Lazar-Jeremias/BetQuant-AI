import React, { useState } from 'react';
import { AlertCircle, FlaskConical, Play } from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../services/apiClient';

type BacktestData = Awaited<ReturnType<typeof api.runBacktest>>;

export const BacktestPage: React.FC = () => {
  const [daysBack, setDaysBack] = useState(35);
  const [initialBankroll, setInitialBankroll] = useState(50000);
  const [minEv, setMinEv] = useState(0.03);
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<BacktestData | null>(null);

  const handleRun = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      const res = await api.runBacktest({
        days_back: daysBack,
        initial_bankroll: initialBankroll,
        min_ev: minEv,
      });
      setResult(res);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-white">
          Simulation & Chronological Backtesting Lab
        </h1>
        <p className="text-xs text-slate-400">
          Validação walk-forward estritamente cronológica em jogos reais concluídos (zero data leakage entre treino e teste).
        </p>
      </div>

      {/* Simulation Controls */}
      <form
        onSubmit={handleRun}
        className="grid gap-4 rounded-2xl border border-slate-800 bg-[#0d1323] p-5 sm:grid-cols-4"
      >
        <div>
          <label className="block text-[11px] text-slate-400">Janela Histórica (Dias)</label>
          <input
            type="number"
            min={7}
            max={120}
            value={daysBack}
            onChange={(e) => setDaysBack(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400">Banca Inicial Simulada (MZN)</label>
          <input
            type="number"
            min={1000}
            step={1000}
            value={initialBankroll}
            onChange={(e) => setInitialBankroll(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
          />
        </div>
        <div>
          <label className="block text-[11px] text-slate-400">Limiar Mínimo EV (ex: 0.03 = 3%)</label>
          <input
            type="number"
            step="0.005"
            min="0"
            max="0.30"
            value={minEv}
            onChange={(e) => setMinEv(Number(e.target.value))}
            className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
          />
        </div>
        <div className="flex items-end">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {loading ? 'A simular jogos reais...' : 'Executar Backtest Cronológico'}
          </button>
        </div>
      </form>

      {!result && !loading && (
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-12 text-center">
          <FlaskConical className="mx-auto h-8 w-8 text-cyan-400" />
          <p className="mt-3 text-sm font-semibold text-white">
            Pronto para Simulação Histórica Walk-Forward
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Clique em "Executar Backtest Cronológico" para carregar resultados reais de ligas europeias (ESPN + OpenLigaDB), calibrar forças de ataque/defesa jogo a jogo e comparar Flat 1% vs Quarter-Kelly vs Half-Kelly.
          </p>
        </div>
      )}

      {result && (
        <div className="space-y-5">
          <div className="flex items-center gap-2 rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-300">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>{result.disclaimer}</span>
          </div>

          {/* Statistical Quality Metrics */}
          <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-5">
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Jogos Carregados</div>
              <div className="mt-1 font-mono text-xl font-bold text-white">
                {result.total_matches_loaded}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Avaliados Out-of-Sample</div>
              <div className="mt-1 font-mono text-xl font-bold text-cyan-300">
                {result.out_of_sample_evaluated}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Precisão Top Pick (1X2)</div>
              <div className="mt-1 font-mono text-xl font-bold text-emerald-300">
                {result.accuracy_top_outcome_pct}%
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Brier Score Médio</div>
              <div className="mt-1 font-mono text-xl font-bold text-indigo-300">
                {result.brier_score ?? '—'}
              </div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
              <div className="text-[11px] text-slate-400">Log Loss Médio</div>
              <div className="mt-1 font-mono text-xl font-bold text-amber-300">
                {result.log_loss ?? '—'}
              </div>
            </div>
          </div>

          {/* Staking Strategy Comparison Cards */}
          <div className="grid gap-4 md:grid-cols-3">
            {Object.entries(result.strategies).map(([key, st]) => (
              <div key={key} className="rounded-2xl border border-slate-800 bg-[#0d1323] p-4">
                <div className="text-xs font-bold uppercase text-cyan-400">
                  Estratégia: {key.replace('_', ' ')}
                </div>
                <div className="mt-2 font-mono text-xl font-bold text-white">
                  {st.final_bankroll.toLocaleString()} MZN
                </div>
                <div className="mt-1 text-xs text-slate-300">
                  Retorno Hipotético:{' '}
                  <span className={st.hypothetical_net_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                    {st.hypothetical_net_pnl >= 0 ? '+' : ''}
                    {st.hypothetical_net_pnl.toLocaleString()} MZN (ROI {st.roi_pct}%)
                  </span>
                </div>
                <div className="mt-1 text-[11px] text-slate-400">
                  Apostas: {st.total_bets} • Win Rate: {st.win_rate_pct}% • Max Drawdown:{' '}
                  <span className="text-amber-300">{st.max_drawdown_pct}%</span>
                </div>
              </div>
            ))}
          </div>

          {/* Equity Curve & Calibration Chart */}
          <div className="grid gap-5 lg:grid-cols-2">
            <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">
                Curva de Capital Hipotética por Estratégia de Staking
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={result.equity_curve}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="step" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} domain={['auto', 'auto']} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                    />
                    <Legend />
                    <Line type="monotone" dataKey="flat_1pct" name="Flat 1%" stroke="#06b6d4" dot={false} strokeWidth={2} />
                    <Line type="monotone" dataKey="quarter_kelly" name="Quarter-Kelly" stroke="#10b981" dot={false} strokeWidth={2} />
                    <Line type="monotone" dataKey="half_kelly" name="Half-Kelly" stroke="#f59e0b" dot={false} strokeWidth={2} />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
              <h3 className="mb-3 text-sm font-semibold text-white">
                Calibração Probabilística (Previsto vs Frequência Observada)
              </h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={result.calibration}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="bucket" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                    />
                    <Legend />
                    <Bar dataKey="predicted_prob" name="Prob. Prevista" fill="#06b6d4" />
                    <Bar dataKey="observed_frequency" name="Freq. Real" fill="#10b981" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
