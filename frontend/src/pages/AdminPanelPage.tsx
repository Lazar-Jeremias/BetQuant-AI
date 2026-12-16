import React, { useEffect, useState } from 'react';
import {
  Check,
  Database,
  ExternalLink,
  Pause,
  Play,
  RefreshCw,
  Save,
  Server,
  ShieldAlert,
  Square,
  X,
} from 'lucide-react';
import { api } from '../services/apiClient';
import type { AdminConfig, AuditLogItem, DashboardOverview, ExecutionOrder } from '../types/api';

export const AdminPanelPage: React.FC = () => {
  const [config, setConfig] = useState<AdminConfig | null>(null);
  const [scheduler, setScheduler] = useState<DashboardOverview['scheduler'] | null>(null);
  const [sources, setSources] = useState<DashboardOverview['data_sources']>({});
  const [orders, setOrders] = useState<ExecutionOrder[]>([]);
  const [logs, setLogs] = useState<AuditLogItem[]>([]);
  const [statusMsg, setStatusMsg] = useState('');
  const [saving, setSaving] = useState(false);

  const loadAdmin = async () => {
    const [ov, ordRes] = await Promise.all([api.getAdminOverview(), api.getOrders()]);
    setConfig(ov.config);
    setScheduler(ov.scheduler);
    setSources(ov.data_sources);
    setLogs(ov.recent_audit_logs);
    setOrders(ordRes.orders);
  };

  useEffect(() => {
    loadAdmin();
  }, []);

  const handleSaveConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!config) return;
    setSaving(true);
    try {
      const res = await api.updateAdminConfig(config);
      setConfig(res.config);
      setStatusMsg('Configuração de execução autónoma, risco e agendador guardada com sucesso.');
      await loadAdmin();
    } catch (err) {
      setStatusMsg(`Erro ao guardar: ${String(err)}`);
    } finally {
      setSaving(false);
    }
  };

  const handleScheduler = async (action: 'pause' | 'resume' | 'stop' | 'trigger') => {
    setStatusMsg(`A executar comando '${action.toUpperCase()}' no daemon agendador...`);
    try {
      await api.controlScheduler(action);
      await loadAdmin();
      setStatusMsg(`Daemon agendador atualizado (${action.toUpperCase()}).`);
    } catch (err) {
      setStatusMsg(`Erro: ${String(err)}`);
    }
  };

  const handleOrderAction = async (id: number, action: 'approve' | 'reject' | 'void') => {
    await api.manageOrder(id, action);
    await loadAdmin();
  };

  if (!config) {
    return (
      <div className="py-12 text-center text-xs text-slate-400">
        A carregar Admin Control Plane...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">
            Admin Panel — Autonomous Operations, Server Daemon & Risk Governance
          </h1>
          <p className="text-xs text-slate-400">
            Controlo central do workflow autónomo, agendamento em servidor, limites de risco, fila de aprovação e logs de auditoria.
          </p>
        </div>
        <button
          onClick={loadAdmin}
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Atualizar Painel
        </button>
      </div>

      {statusMsg && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300">
          {statusMsg}
        </div>
      )}

      {/* Server Scheduler Daemon Control Bar */}
      <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-sm font-bold text-white">
              <Server className="h-4 w-4 text-cyan-400" /> Server Background Scheduler & Real-Time Watching Daemon
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Estado:{' '}
              <span className="font-mono font-bold text-emerald-400">
                {scheduler?.engine_state}
              </span>{' '}
              • Ciclo a cada <span className="font-mono">{scheduler?.agent_cycle_minutes} min</span> •
              Próxima execução agendada:{' '}
              <span className="font-mono text-cyan-300">
                {scheduler?.jobs?.[0]?.next_run_time
                  ? new Date(scheduler.jobs[0].next_run_time).toLocaleTimeString()
                  : 'Pausado'}
              </span>
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              onClick={() => handleScheduler('trigger')}
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              <Play className="h-3.5 w-3.5" /> Executar Ciclo Agora
            </button>
            <button
              onClick={() => handleScheduler('resume')}
              className="inline-flex items-center gap-1.5 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3.5 py-2 text-xs font-semibold text-cyan-300 hover:bg-cyan-500/20"
            >
              <Play className="h-3.5 w-3.5" /> Retomar Daemon
            </button>
            <button
              onClick={() => handleScheduler('pause')}
              className="inline-flex items-center gap-1.5 rounded-xl border border-amber-500/40 bg-amber-500/10 px-3.5 py-2 text-xs font-semibold text-amber-300 hover:bg-amber-500/20"
            >
              <Pause className="h-3.5 w-3.5" /> Pausar
            </button>
            <button
              onClick={() => handleScheduler('stop')}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
            >
              <Square className="h-3.5 w-3.5" /> Parar
            </button>
          </div>
        </div>
      </div>

      {/* Autonomous Policy & Risk Configuration Form */}
      <form
        onSubmit={handleSaveConfig}
        className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5 space-y-4"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3">
          <div>
            <h2 className="text-sm font-bold text-white">
              Política de Execução Autónoma, Banca & Circuit Breakers de Risco
            </h2>
            <p className="text-xs text-slate-400">
              AUTONOMOUS_PAPER executa ordens simuladas automaticamente 24/7; BETWAY_ASSISTED coloca oportunidades na fila para confirmação humana em 1 clique na Betway MZ.
            </p>
          </div>

          <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs font-bold text-rose-300">
            <ShieldAlert className="h-4 w-4" />
            Kill-Switch de Emergência
            <input
              type="checkbox"
              checked={config.kill_switch_active}
              onChange={(e) => setConfig({ ...config, kill_switch_active: e.target.checked })}
              className="h-4 w-4 accent-rose-500"
            />
          </label>
        </div>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div>
            <label className="block text-[11px] text-slate-400">Modo de Execução do Workflow</label>
            <select
              value={config.execution_mode}
              onChange={(e) => setConfig({ ...config, execution_mode: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-semibold text-cyan-300"
            >
              <option value="AUTONOMOUS_PAPER">AUTONOMOUS_PAPER (100% Autónomo Simulado)</option>
              <option value="BETWAY_ASSISTED">BETWAY_ASSISTED (Fila + 1-Click Betway MZ)</option>
              <option value="OFFICIAL_API">OFFICIAL_API (API Licenciada de Exchange)</option>
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">Banca Atual ({config.currency})</label>
            <input
              type="number"
              step="100"
              value={config.current_bankroll}
              onChange={(e) => setConfig({ ...config, current_bankroll: Number(e.target.value) })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">Banca Inicial Referência</label>
            <input
              type="number"
              step="100"
              value={config.initial_bankroll}
              onChange={(e) => setConfig({ ...config, initial_bankroll: Number(e.target.value) })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">Intervalo Agendador (Minutos)</label>
            <input
              type="number"
              min={1}
              max={240}
              value={config.agent_cycle_minutes}
              onChange={(e) => setConfig({ ...config, agent_cycle_minutes: Number(e.target.value) })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">Fração Kelly (0.25 = Quarter-Kelly)</label>
            <input
              type="number"
              step="0.05"
              min="0.05"
              max="1.0"
              value={config.kelly_fraction}
              onChange={(e) => setConfig({ ...config, kelly_fraction: Number(e.target.value) })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">Stake Máx. por Ordem (ex: 0.03 = 3%)</label>
            <input
              type="number"
              step="0.005"
              value={config.max_stake_pct}
              onChange={(e) => setConfig({ ...config, max_stake_pct: Number(e.target.value) })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">Stop-Loss Diário (ex: 0.08 = 8%)</label>
            <input
              type="number"
              step="0.01"
              value={config.daily_stop_loss_pct}
              onChange={(e) => setConfig({ ...config, daily_stop_loss_pct: Number(e.target.value) })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-white"
            />
          </div>

          <div>
            <label className="block text-[11px] text-slate-400">EV Mínimo / Confiança Mínima</label>
            <div className="mt-1 flex gap-2">
              <input
                type="number"
                step="0.005"
                value={config.min_expected_value}
                onChange={(e) => setConfig({ ...config, min_expected_value: Number(e.target.value) })}
                className="w-1/2 rounded-xl border border-slate-700 bg-slate-900 px-2.5 py-2 font-mono text-xs text-emerald-300"
                title="EV Mínimo"
              />
              <input
                type="number"
                step="0.02"
                value={config.min_confidence_score}
                onChange={(e) => setConfig({ ...config, min_confidence_score: Number(e.target.value) })}
                className="w-1/2 rounded-xl border border-slate-700 bg-slate-900 px-2.5 py-2 font-mono text-xs text-cyan-300"
                title="Confiança Mínima"
              />
            </div>
          </div>
        </div>

        <div className="grid gap-4 sm:grid-cols-4">
          <div className="sm:col-span-3">
            <label className="block text-[11px] text-slate-400">URL Alvo Betway Moçambique</label>
            <input
              type="url"
              value={config.bookmaker_target_url}
              onChange={(e) => setConfig({ ...config, bookmaker_target_url: e.target.value })}
              className="mt-1 w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-slate-200"
            />
          </div>
          <div className="flex items-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
            >
              <Save className="h-3.5 w-3.5" /> Guardar Políticas
            </button>
          </div>
        </div>
      </form>

      {/* Execution Orders & Approval Queue */}
      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-[#0d1323]">
        <div className="border-b border-slate-800 px-5 py-3.5">
          <h2 className="text-sm font-bold text-white">
            Fila de Execução Autónoma & Aprovação Humana ({orders.length} ordens)
          </h2>
        </div>
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/80 text-[11px] uppercase text-slate-400">
            <tr>
              <th className="p-3">#ID</th>
              <th className="p-3">Jogo</th>
              <th className="p-3">Seleção & Odd</th>
              <th className="p-3">EV / Prob</th>
              <th className="p-3">Stake ({config.currency})</th>
              <th className="p-3">Modo / Estado</th>
              <th className="p-3">P&L</th>
              <th className="p-3 text-right">Ações</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {orders.map((o) => (
              <tr key={o.id} className="hover:bg-slate-800/35">
                <td className="p-3 font-mono text-slate-400">#{o.id}</td>
                <td className="p-3">
                  <div className="font-semibold text-white">
                    {o.home_team} vs {o.away_team}
                  </div>
                  <div className="text-[10px] text-slate-400">{o.competition}</div>
                </td>
                <td className="p-3 font-mono">
                  <span className="text-cyan-300">
                    {o.market}:{o.selection}
                  </span>{' '}
                  @ <strong className="text-amber-300">{o.decimal_odds.toFixed(2)}</strong>
                </td>
                <td className="p-3 font-mono">
                  <span className="text-emerald-400">+{(o.expected_value * 100).toFixed(2)}%</span>
                  <div className="text-[10px] text-slate-400">
                    Modelo {(o.model_probability * 100).toFixed(1)}%
                  </div>
                </td>
                <td className="p-3 font-mono font-bold text-white">
                  {o.stake_amount.toLocaleString()} {config.currency}
                </td>
                <td className="p-3">
                  <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-cyan-300">
                    {o.status}
                  </span>
                  <div className="mt-0.5 text-[10px] text-slate-500">{o.execution_mode}</div>
                </td>
                <td
                  className={`p-3 font-mono font-bold ${
                    o.realized_pnl > 0
                      ? 'text-emerald-400'
                      : o.realized_pnl < 0
                      ? 'text-rose-400'
                      : 'text-slate-400'
                  }`}
                >
                  {o.realized_pnl !== 0 ? `${o.realized_pnl > 0 ? '+' : ''}${o.realized_pnl}` : 'Em aberto'}
                </td>
                <td className="p-3 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1.5">
                    {o.status === 'QUEUED_FOR_APPROVAL' && (
                      <>
                        <button
                          onClick={() => handleOrderAction(o.id, 'approve')}
                          className="rounded bg-emerald-600 p-1.5 text-white hover:bg-emerald-500"
                          title="Aprovar Ordem"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => handleOrderAction(o.id, 'reject')}
                          className="rounded bg-rose-600 p-1.5 text-white hover:bg-rose-500"
                          title="Rejeitar Ordem"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </>
                    )}
                    {o.bookmaker_url && (
                      <a
                        href={o.bookmaker_url}
                        target="_blank"
                        rel="noreferrer"
                        className="rounded border border-slate-700 bg-slate-800 p-1.5 text-cyan-300 hover:bg-slate-700"
                        title="Abrir Betway Moçambique"
                      >
                        <ExternalLink className="h-3.5 w-3.5" />
                      </a>
                    )}
                  </div>
                </td>
              </tr>
            ))}
            {orders.length === 0 && (
              <tr>
                <td colSpan={8} className="py-10 text-center text-slate-500">
                  Nenhuma ordem registada ainda. O workflow autónomo criará ordens automaticamente assim que detetar oportunidades +EV aprovadas pelo Risk Agent.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Data Sources Health & Audit Trail */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-bold text-white">
            <Database className="h-4 w-4 text-cyan-400" /> Conectores Multi-Fonte de Dados Desportivos
          </div>
          <div className="space-y-2.5">
            {Object.entries(sources).map(([name, info]) => (
              <div
                key={name}
                className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-slate-900/60 p-3 text-xs"
              >
                <div>
                  <div className="font-semibold text-white">{name}</div>
                  <div className="text-[11px] text-slate-400">{info.notes}</div>
                </div>
                <div className="text-right font-mono">
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                      info.status.includes('HEALTHY') || info.status.includes('ACTIVE')
                        ? 'bg-emerald-500/20 text-emerald-300'
                        : 'bg-slate-800 text-slate-300'
                    }`}
                  >
                    {info.status}
                  </span>
                  <div className="mt-1 text-[10px] text-slate-400">
                    {info.records} reg • {info.latency_ms} ms
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
          <div className="mb-3 text-sm font-bold text-white">
            Registo de Auditoria & Segurança ({logs.length})
          </div>
          <div className="max-h-72 space-y-2 overflow-y-auto pr-1 text-xs">
            {logs.map((lg) => (
              <div
                key={lg.id}
                className="rounded-xl border border-slate-800/80 bg-slate-900/60 p-2.5"
              >
                <div className="flex items-center justify-between text-[10px] text-slate-400">
                  <span className="font-mono font-bold text-cyan-400">
                    [{lg.category}] {lg.actor}
                  </span>
                  <span>{new Date(lg.created_at).toLocaleTimeString()}</span>
                </div>
                <div className="mt-1 text-slate-200">{lg.message}</div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
};
