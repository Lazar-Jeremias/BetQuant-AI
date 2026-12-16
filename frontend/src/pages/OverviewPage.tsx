import React from 'react';
import {
  Activity,
  BarChart3,
  Bell,
  Clock,
  DollarSign,
  ExternalLink,
  ShieldCheck,
  TrendingUp,
  Zap,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import type { DashboardOverview } from '../types/api';

interface Props {
  data: DashboardOverview | null;
  onNavigate: (tab: string) => void;
}

export const OverviewPage: React.FC<Props> = ({ data, onNavigate }) => {
  if (!data) {
    return (
      <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-12 text-center text-sm text-slate-400">
        A sincronizar métricas executivas e agentes autónomos...
      </div>
    );
  }

  const { kpis, charts, recent_notifications, scheduler } = data;
  const bk = kpis.bankroll;

  const kpiCards = [
    {
      label: '1. Total Jogos Analisados',
      value: kpis.total_matches_analysed,
      sub: `${kpis.total_fixtures_tracked} eventos monitorizados`,
      accent: 'text-white',
    },
    {
      label: '2. Jogos Hoje',
      value: kpis.matches_scheduled_today,
      sub: 'Calendário diário',
      accent: 'text-cyan-400',
    },
    {
      label: '3. Jogos Amanhã',
      value: kpis.matches_scheduled_tomorrow,
      sub: 'Próximas 24–48h',
      accent: 'text-cyan-300',
    },
    {
      label: '4. Jogos Esta Semana',
      value: kpis.matches_scheduled_this_week,
      sub: 'Janela de 7 dias',
      accent: 'text-slate-200',
    },
    {
      label: '5. Jogos AO VIVO',
      value: kpis.matches_currently_live,
      sub: 'Monitorização em tempo real',
      accent: kpis.matches_currently_live > 0 ? 'text-rose-400 animate-pulse' : 'text-slate-300',
    },
    {
      label: '6. Início ≤ 30 Minutos',
      value: kpis.matches_starting_30m,
      sub: 'Alerta de pré-fecho',
      accent: 'text-amber-400',
    },
    {
      label: '7. Início ≤ 1 Hora',
      value: kpis.matches_starting_1h,
      sub: 'Verificação de onzes',
      accent: 'text-amber-300',
    },
    {
      label: '8. Início ≤ 3 Horas',
      value: kpis.matches_starting_3h,
      sub: 'Janela de liquidez',
      accent: 'text-slate-200',
    },
    {
      label: '9. Oportunidades +EV',
      value: kpis.potential_value_opportunities,
      sub: 'Valor esperado positivo',
      accent: 'text-emerald-400',
    },
    {
      label: '10. Aguardar Resultado',
      value: kpis.predictions_awaiting_results,
      sub: 'Previsões ativas',
      accent: 'text-indigo-300',
    },
    {
      label: '11. Precisão Histórica',
      value:
        kpis.historical_prediction_accuracy_pct !== null
          ? `${kpis.historical_prediction_accuracy_pct}%`
          : 'A auditar',
      sub: `${kpis.audited_matches_count} jogos auditados`,
      accent: 'text-emerald-300',
    },
    {
      label: '12. Performance Modelo',
      value:
        kpis.model_performance.avg_brier_score !== null
          ? `Brier ${kpis.model_performance.avg_brier_score.toFixed(3)}`
          : 'Calibrado',
      sub:
        kpis.model_performance.avg_log_loss !== null
          ? `LogLoss ${kpis.model_performance.avg_log_loss.toFixed(3)}`
          : 'Dixon-Coles + Bayes',
      accent: 'text-cyan-300',
    },
    {
      label: '13. Exposição de Risco',
      value: `${kpis.risk_exposure.active_exposure_pct}%`,
      sub: `${kpis.risk_exposure.active_exposure_amount.toLocaleString()} ${bk.currency} (${kpis.risk_exposure.active_orders_count} ordens)`,
      accent: kpis.risk_exposure.kill_switch_active ? 'text-rose-400' : 'text-amber-300',
    },
    {
      label: '14. Banca & P&L',
      value: `${bk.current_bankroll.toLocaleString()} ${bk.currency}`,
      sub: `PnL ${bk.net_pnl >= 0 ? '+' : ''}${bk.net_pnl.toLocaleString()} ${bk.currency} (ROI ${bk.roi_pct}%)`,
      accent: bk.net_pnl >= 0 ? 'text-emerald-400' : 'text-rose-400',
    },
  ];

  return (
    <div className="space-y-6">
      {/* Top Action & Autonomous Status Hero */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-emerald-500/25 bg-gradient-to-r from-[#0d162c] via-[#0f1d35] to-[#0b1c26] p-5">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
            <Zap className="h-4 w-4" /> Motor Multi-Agente Quantitativo • Mercado Foco: Moçambique
          </div>
          <h1 className="mt-1 text-xl font-bold text-white">
            BetQuant AI — Executive Intelligence Dashboard
          </h1>
          <p className="mt-1 text-xs text-slate-300">
            Modo de Execução: <span className="font-mono font-bold text-cyan-300">{bk.execution_mode}</span> •
            Daemon Agendador: <span className="font-mono font-bold text-emerald-300">{scheduler.engine_state}</span> (a cada{' '}
            {scheduler.agent_cycle_minutes} min) • Apoio à decisão transparente sem garantias falsas de lucro.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => onNavigate('value')}
            className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
          >
            Ver Oportunidades +EV ({kpis.potential_value_opportunities})
          </button>
          <button
            onClick={() => onNavigate('admin')}
            className="rounded-xl border border-slate-700 bg-slate-900/80 px-4 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
          >
            Admin Panel & Agendador
          </button>
          {bk.bookmaker_target_url && (
            <a
              href={bk.bookmaker_target_url}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3.5 py-2 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/20"
            >
              Betway MZ <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>

      {/* 14 Executive KPI Cards */}
      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-3 lg:grid-cols-7">
        {kpiCards.map((card) => (
          <div
            key={card.label}
            className="rounded-xl border border-slate-800/90 bg-[#0d1323] p-3.5 shadow-sm transition hover:border-slate-700"
          >
            <div className="text-[11px] font-medium text-slate-400">{card.label}</div>
            <div className={`mt-1.5 text-lg font-bold tracking-tight ${card.accent}`}>
              {card.value}
            </div>
            <div className="mt-1 truncate text-[10px] text-slate-500">{card.sub}</div>
          </div>
        ))}
      </div>

      {/* Interactive Analytics Charts */}
      <div className="grid gap-5 lg:grid-cols-3">
        {/* Top EV Candidates Bar Chart */}
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <TrendingUp className="h-4 w-4 text-emerald-400" /> Top Candidatos por Valor Esperado (EV %)
            </div>
            <span className="text-xs text-slate-400">Modelo Dixon-Coles vs Odds Disponíveis</span>
          </div>
          <div className="h-64">
            {charts.top_ev_candidates.length > 0 ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={charts.top_ev_candidates}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                  <XAxis dataKey="match" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                  <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} unit="%" />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                  />
                  <Bar dataKey="ev_pct" name="Expected Value (%)" fill="#10b981" radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center text-xs text-slate-500">
                Sem candidatos com odds cotadas neste momento — execute um ciclo autónomo ou insira odds manuais.
              </div>
            )}
          </div>
        </div>

        {/* Competitions Breakdown */}
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
          <div className="mb-4 flex items-center gap-2 text-sm font-semibold text-white">
            <BarChart3 className="h-4 w-4 text-cyan-400" /> Cobertura Multi-Desporto
          </div>
          <div className="space-y-2.5">
            {charts.competitions_breakdown.slice(0, 8).map((c) => (
              <div key={c.competition} className="flex items-center justify-between text-xs">
                <span className="truncate text-slate-300">{c.competition}</span>
                <span className="rounded-md bg-slate-800 px-2 py-0.5 font-mono text-cyan-300">
                  {c.matches} jogos
                </span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Bankroll Progression & Real-Time Watching Stream */}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5 lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <DollarSign className="h-4 w-4 text-emerald-400" /> Evolução da Banca ({bk.currency})
            </div>
            <span className="text-xs text-slate-400">Fractional Kelly & Controlo Conservador de Drawdown</span>
          </div>
          <div className="h-56">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={charts.bankroll_curve}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                <XAxis dataKey="label" tick={{ fill: '#94a3b8', fontSize: 11 }} />
                <YAxis tick={{ fill: '#94a3b8', fontSize: 11 }} domain={['auto', 'auto']} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', fontSize: 12 }}
                />
                <Line
                  type="monotone"
                  dataKey="bankroll"
                  name={`Banca (${bk.currency})`}
                  stroke="#06b6d4"
                  strokeWidth={2.5}
                  dot={{ r: 3 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Live Watching Engine Notifications */}
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-semibold text-white">
              <Bell className="h-4 w-4 text-amber-400" /> Real-Time Watching Engine
            </div>
            <Activity className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="max-h-56 space-y-2 overflow-y-auto pr-1">
            {recent_notifications.length > 0 ? (
              recent_notifications.map((n, idx) => (
                <div
                  key={idx}
                  className="rounded-lg border border-slate-800/80 bg-[#11192e] p-2.5 text-xs"
                >
                  <div className="flex items-center justify-between text-[10px] text-slate-400">
                    <span className="font-semibold text-cyan-400">{n.type}</span>
                    <span>
                      <Clock className="mr-1 inline h-3 w-3" />
                      {new Date(n.timestamp).toLocaleTimeString()}
                    </span>
                  </div>
                  <div className="mt-1 text-slate-200">{n.title}</div>
                </div>
              ))
            ) : (
              <p className="py-8 text-center text-xs text-slate-500">
                Motor em escuta ativa de contagens decrescentes (30m / 15m / 5m / LIVE) e ciclos de agentes.
              </p>
            )}
          </div>
        </div>
      </div>

      {/* Responsible Operation Footer */}
      <div className="flex items-center gap-3 rounded-xl border border-slate-800/80 bg-slate-900/40 px-4 py-3 text-xs text-slate-400">
        <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
        <span>
          <strong>Operação Responsável & Transparência Estatística:</strong> Nenhuma previsão matemática garante lucro. Limites diários de Stop-Loss, Fractional Kelly e Kill-Switch de emergência estão ativos no Admin Panel.
        </span>
      </div>
    </div>
  );
};
