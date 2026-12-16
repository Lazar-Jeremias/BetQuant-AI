import React, { useEffect, useState } from 'react';
import { Bot, Play, Power, RefreshCw } from 'lucide-react';
import { api } from '../services/apiClient';
import type { AgentInfo } from '../types/api';

export const AgentControlPage: React.FC = () => {
  const [agents, setAgents] = useState<AgentInfo[]>([]);
  const [running, setRunning] = useState(false);
  const [lastCycle, setLastCycle] = useState<string | null>(null);
  const [msg, setMsg] = useState('');

  const loadAgents = async () => {
    const res = await api.getAgents();
    setAgents(res.agents);
    setRunning(res.is_running_cycle);
    setLastCycle(res.last_cycle_at);
  };

  useEffect(() => {
    loadAgents();
  }, []);

  const handleToggle = async (agent: AgentInfo) => {
    try {
      await api.toggleAgent(agent.agent_id, !agent.enabled);
      await loadAgents();
    } catch (err) {
      setMsg(`Aviso: ${String(err)}`);
    }
  };

  const handleTriggerCycle = async () => {
    setRunning(true);
    setMsg('A executar pipeline completo dos 12 agentes autónomos...');
    try {
      await api.runAutonomousCycle();
      setMsg('Ciclo autónomo concluído com sucesso!');
      await loadAgents();
    } catch (err) {
      setMsg(`Erro: ${String(err)}`);
    } finally {
      setRunning(false);
    }
  };

  const statusColor = (status: string) => {
    switch (status) {
      case 'COMPLETED':
        return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30';
      case 'WORKING':
      case 'ANALYSING':
        return 'bg-cyan-500/20 text-cyan-300 border-cyan-500/30 animate-pulse';
      case 'ERROR':
        return 'bg-rose-500/20 text-rose-300 border-rose-500/30';
      case 'DISABLED':
        return 'bg-slate-800 text-slate-500 border-slate-700';
      default:
        return 'bg-slate-800 text-slate-300 border-slate-700';
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">AI Multi-Agent Control Centre</h1>
          <p className="text-xs text-slate-400">
            Supervisão individual, telemetria, tempos de execução e ativação/desativação dos 12 agentes especializados.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={loadAgents}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Atualizar
          </button>
          <button
            onClick={handleTriggerCycle}
            disabled={running}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {running ? 'Ciclo em Execução...' : 'Executar Workflow Agora'}
          </button>
        </div>
      </div>

      {msg && (
        <div className="rounded-xl border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-300">
          {msg}
        </div>
      )}

      {lastCycle && (
        <div className="text-xs text-slate-400">
          Última sincronização global do ecossistema: {new Date(lastCycle).toLocaleString()}
        </div>
      )}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {agents.map((ag) => (
          <div
            key={ag.agent_id}
            className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-[#0d1323] p-5 transition hover:border-slate-700"
          >
            <div>
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <div className="rounded-xl bg-emerald-500/10 p-2 text-emerald-400">
                    <Bot className="h-5 w-5" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-white">{ag.agent_name}</h3>
                    <span
                      className={`mt-1 inline-block rounded border px-2 py-0.5 font-mono text-[10px] font-bold ${statusColor(
                        ag.status
                      )}`}
                    >
                      {ag.status}
                    </span>
                  </div>
                </div>

                <button
                  onClick={() => handleToggle(ag)}
                  title={ag.enabled ? 'Desativar Agente' : 'Ativar Agente'}
                  className={`rounded-lg border p-1.5 transition ${
                    ag.enabled
                      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-400 hover:bg-emerald-500/20'
                      : 'border-slate-700 bg-slate-900 text-slate-500 hover:text-slate-300'
                  }`}
                >
                  <Power className="h-4 w-4" />
                </button>
              </div>

              <p className="mt-3 text-xs text-slate-400">{ag.role}</p>

              <div className="mt-3 rounded-xl border border-slate-800/80 bg-slate-950/60 p-3 text-xs">
                <div className="text-[10px] uppercase text-slate-500">Tarefa Atual / Último Resultado</div>
                <div className="mt-1 font-medium text-cyan-300">{ag.current_task}</div>
                {ag.last_result_summary && (
                  <p className="mt-1 line-clamp-3 text-[11px] text-slate-300">
                    {ag.last_result_summary}
                  </p>
                )}
              </div>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-2 border-t border-slate-800/80 pt-3 text-center font-mono text-[11px]">
              <div>
                <div className="text-[10px] text-slate-500">Análises</div>
                <div className="font-bold text-white">{ag.analyses_count}</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Duração</div>
                <div className="font-bold text-cyan-300">{ag.last_duration_ms.toFixed(1)} ms</div>
              </div>
              <div>
                <div className="text-[10px] text-slate-500">Erros</div>
                <div className={ag.errors_count > 0 ? 'font-bold text-rose-400' : 'text-slate-400'}>
                  {ag.errors_count}
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
