import React from 'react';
import { Activity, Clock, Database, RefreshCw, Shield, Terminal } from 'lucide-react';
import type {
  AdminLogRecord,
  GeminiBackgroundDigest,
  WatchedMatch,
} from '../services/onlineIntelligenceEngine';

interface Props {
  matches: WatchedMatch[];
  logs: AdminLogRecord[];
  geminiDigest: GeminiBackgroundDigest | null;
  loading: boolean;
  lastSyncAt: string | null;
  onRefresh: () => void;
}

export const CleanAdminLogsPage: React.FC<Props> = ({
  matches,
  logs,
  geminiDigest,
  loading,
  lastSyncAt,
  onRefresh,
}) => {
  const liveCount = matches.filter((m) => m.isLive).length;
  const majorCount = matches.filter((m) => m.isMajorLeague).length;
  const highCertCount = matches.filter((m) => m.verdictTier === 'HIGH_CERTAINTY').length;
  const liveSuggestionsCount = matches.filter((m) => m.liveSuggestion !== null).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-black text-white">
            Painel Admin — Monitorização de Watchings, Conectores Online & Logs
          </h1>
          <p className="text-xs text-slate-400">
            100% dados reais online (sem bancas fictícias nem registos estáticos). Acompanha o motor em tempo real e o agente Gemini do Antigravity.
          </p>
        </div>
        <button
          onClick={onRefresh}
          className="inline-flex items-center gap-2 rounded-xl bg-cyan-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-cyan-500"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          Forçar Sincronização
        </button>
      </div>

      {/* Real-Time Operational Counters */}
      <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Jogos Reais em Watching</div>
          <div className="mt-1 font-mono text-2xl font-black text-white">{matches.length}</div>
          <div className="mt-0.5 text-[10px] text-emerald-400">Feed direto betway.co.mz</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Jogos AO VIVO Agora</div>
          <div className="mt-1 font-mono text-2xl font-black text-rose-400">{liveCount}</div>
          <div className="mt-0.5 text-[10px] text-amber-300">
            {liveSuggestionsCount} sugestões dinâmicas ativas
          </div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Principais Campeonatos</div>
          <div className="mt-1 font-mono text-2xl font-black text-cyan-300">{majorCount}</div>
          <div className="mt-0.5 text-[10px] text-slate-400">Foco Futebol Internacional</div>
        </div>
        <div className="rounded-xl border border-slate-800 bg-[#0d1323] p-4">
          <div className="text-[11px] text-slate-400">Fortes Favoritos (≥66%)</div>
          <div className="mt-1 font-mono text-2xl font-black text-emerald-400">
            {highCertCount}
          </div>
          <div className="mt-0.5 text-[10px] text-slate-400">
            Último sync: {lastSyncAt ? new Date(lastSyncAt).toLocaleTimeString() : '—'}
          </div>
        </div>
      </div>

      {/* Online Data Architecture & Antigravity Gemini Agent Status */}
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
          <div className="mb-3 flex items-center gap-2 text-sm font-black text-white">
            <Database className="h-4 w-4 text-cyan-400" /> Estado dos Motores & Fontes Online
          </div>
          <div className="space-y-2.5 text-xs">
            {[
              {
                name: 'Betway Moçambique Public BetBook API',
                status: matches.length > 0 ? 'ONLINE (TEMPO REAL)' : 'A SINCRONIZAR',
                detail: 'LiveInPlay, Highlights & Upcoming • Odds 1X2, 1X/X2 e Ambas Marcam',
              },
              {
                name: 'ESPN Football Official Archive & Standings',
                status: 'ONLINE (CORS ATIVO)',
                detail: 'Últimos resultados verificados, forma V/E/D e média de golos por equipa',
              },
              {
                name: 'TheSportsDB Head-to-Head (H2H) Connector',
                status: 'ONLINE (CORS ATIVO)',
                detail: 'Confrontos diretos históricos reais entre pares de equipas',
              },
              {
                name: 'Antigravity Gemini Background Scheduler (3x/Dia)',
                status: geminiDigest ? 'RELATÓRIO ATIVO' : 'CONFIGURADO (08:00, 13:00, 18:00)',
                detail: `Envia lista diária para lazar.muchanga@gmail.com (${
                  geminiDigest?.model_used || 'Gemini Antigravity'
                })`,
              },
            ].map((src) => (
              <div
                key={src.name}
                className="flex items-center justify-between rounded-xl border border-slate-800/80 bg-slate-900/70 p-3"
              >
                <div>
                  <div className="font-bold text-white">{src.name}</div>
                  <div className="text-[11px] text-slate-400">{src.detail}</div>
                </div>
                <span className="shrink-0 rounded-md bg-emerald-500/20 px-2.5 py-1 font-mono text-[10px] font-bold text-emerald-300">
                  {src.status}
                </span>
              </div>
            ))}
          </div>
        </div>

        {/* Real-Time Logs Console */}
        <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
          <div className="mb-3 flex items-center justify-between">
            <div className="flex items-center gap-2 text-sm font-black text-white">
              <Terminal className="h-4 w-4 text-emerald-400" /> Logs de Execução & Watchings ({logs.length})
            </div>
            <Activity className="h-4 w-4 text-emerald-400" />
          </div>

          <div className="max-h-80 space-y-2 overflow-y-auto pr-1 font-mono text-xs">
            {logs.map((lg) => (
              <div
                key={lg.id}
                className={`rounded-xl border p-2.5 ${
                  lg.level === 'LIVE_ALERT'
                    ? 'border-amber-500/40 bg-amber-500/10'
                    : 'border-slate-800/80 bg-slate-950/70'
                }`}
              >
                <div className="flex items-center justify-between text-[10px] text-slate-400">
                  <span className="font-bold text-cyan-400">
                    [{lg.source}] {lg.level}
                  </span>
                  <span>
                    <Clock className="mr-1 inline h-3 w-3" />
                    {new Date(lg.timestamp).toLocaleTimeString()}
                    {lg.latencyMs ? ` • ${lg.latencyMs}ms` : ''}
                  </span>
                </div>
                <div className="mt-1 text-slate-200">{lg.message}</div>
              </div>
            ))}
            {logs.length === 0 && (
              <div className="py-10 text-center text-slate-500">
                A iniciar registo de logs em tempo real...
              </div>
            )}
          </div>
        </div>
      </div>

      <div className="flex items-center gap-2.5 rounded-xl border border-slate-800 bg-slate-900/50 px-4 py-3 text-xs text-slate-400">
        <Shield className="h-4 w-4 shrink-0 text-emerald-400" />
        <span>
          <strong>Regra Pessoal Configurada:</strong> Teto máximo de aposta definido em{' '}
          <strong className="text-white">200 MT</strong>, com simulações base de{' '}
          <strong className="text-emerald-300">20 MT para alvos &gt; 1.000 MT</strong> e entrada manual consciente na Betway Moçambique.
        </span>
      </div>
    </div>
  );
};
