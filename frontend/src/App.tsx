import React, { useCallback, useEffect, useState } from 'react';
import {
  Activity,
  Award,
  Bot,
  BrainCircuit,
  Calculator,
  Calendar,
  CalendarDays,
  FlaskConical,
  LayoutDashboard,
  Play,
  Radio,
  Shield,
  Ticket,
  TrendingUp,
  Wifi,
} from 'lucide-react';
import { MatchDetailModal } from './components/MatchDetailModal';
import { AdminPanelPage } from './pages/AdminPanelPage';
import { AgentControlPage } from './pages/AgentControlPage';
import { BacktestPage } from './pages/BacktestPage';
import { BetwaySportsbookPage } from './pages/BetwaySportsbookPage';
import { FixturesPage } from './pages/FixturesPage';
import { MathLabPage } from './pages/MathLabPage';
import { OverviewPage } from './pages/OverviewPage';
import { PerformancePage } from './pages/PerformancePage';
import { PredictionsPage } from './pages/PredictionsPage';
import { ValueBetwayPage } from './pages/ValueBetwayPage';
import { api } from './services/apiClient';
import type { DashboardOverview } from './types/api';

const NAV_ITEMS = [
  { id: 'betway', label: '1. Betway MZ (Todos Jogos)', icon: Ticket },
  { id: 'overview', label: '2. Overview Executivo', icon: LayoutDashboard },
  { id: 'live', label: '3. Live Matches', icon: Radio },
  { id: 'today', label: "4. Today's Fixtures", icon: Calendar },
  { id: 'week', label: '5. Weekly Fixtures', icon: CalendarDays },
  { id: 'predictions', label: '6. AI Predictions', icon: BrainCircuit },
  { id: 'value', label: '7. Value & Odds Manual', icon: TrendingUp },
  { id: 'math', label: '8. Mathematical Lab', icon: Calculator },
  { id: 'performance', label: '9. Historical Auditor', icon: Award },
  { id: 'backtest', label: '10. Simulation Lab', icon: FlaskConical },
  { id: 'agents', label: '11. Agent Control (12)', icon: Bot },
  { id: 'admin', label: '12. Admin Panel & Daemon', icon: Shield },
];

const SIMPLE_NAV_IDS = new Set(['betway', 'overview', 'admin']);

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState('betway');
  const [simpleMode, setSimpleMode] = useState(true);
  const [overview, setOverview] = useState<DashboardOverview | null>(null);
  const [selectedMatchId, setSelectedMatchId] = useState<string | null>(null);
  const [wsConnected, setWsConnected] = useState(false);
  const [runningCycle, setRunningCycle] = useState(false);

  const refreshOverview = useCallback(async () => {
    try {
      const res = await api.getDashboard();
      setOverview(res);
      setRunningCycle(res.scheduler.is_running_cycle);
    } catch {
      // Backend still starting up
    }
  }, []);

  useEffect(() => {
    refreshOverview();
    const timer = setInterval(refreshOverview, 20000);
    return () => clearInterval(timer);
  }, [refreshOverview]);

  useEffect(() => {
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws';
    const wsUrl = `${proto}://${window.location.host}/ws/live`;
    let socket: WebSocket | null = null;
    try {
      socket = new WebSocket(wsUrl);
      socket.onopen = () => setWsConnected(true);
      socket.onclose = () => setWsConnected(false);
      socket.onmessage = () => {
        refreshOverview();
      };
    } catch {
      setWsConnected(false);
    }
    return () => {
      socket?.close();
    };
  }, [refreshOverview]);

  const handleRunCycle = async () => {
    setRunningCycle(true);
    try {
      await api.runAutonomousCycle();
      await refreshOverview();
    } finally {
      setRunningCycle(false);
    }
  };

  return (
    <div className="flex min-h-screen bg-[#060913] text-slate-100">
      {/* Sidebar Navigation */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-slate-800/90 bg-[#090e1c] lg:flex">
        <div className="border-b border-slate-800/90 px-5 py-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-500 to-cyan-500 font-black text-slate-950">
              BQ
            </div>
            <div>
              <div className="text-sm font-extrabold tracking-wide text-white">BETQUANT AI</div>
              <div className="text-[10px] font-medium text-emerald-400">
                Mozambique Quant Intelligence
              </div>
            </div>
          </div>
        </div>

        <div className="px-3 pt-3">
          <button
            onClick={() => setSimpleMode(!simpleMode)}
            className="w-full rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-[11px] font-bold text-cyan-300 hover:bg-slate-800"
          >
            {simpleMode ? 'Modo Simples Ativo (Ver Todos 12 Menus)' : 'Voltar ao Modo Simples (3 Menus)'}
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.filter((it) => !simpleMode || SIMPLE_NAV_IDS.has(it.id)).map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setActiveTab(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-left text-xs font-semibold transition ${
                  active
                    ? 'bg-gradient-to-r from-emerald-600/25 to-cyan-600/15 text-emerald-300 border border-emerald-500/30'
                    : 'text-slate-400 hover:bg-slate-800/60 hover:text-slate-200'
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? 'text-emerald-400' : 'text-slate-500'}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-800/90 p-4 text-[11px] text-slate-400">
          <div className="flex items-center justify-between">
            <span>Real-Time WS</span>
            <span className={`inline-flex items-center gap-1 font-mono ${wsConnected ? 'text-emerald-400' : 'text-amber-400'}`}>
              <Wifi className="h-3 w-3" /> {wsConnected ? 'LIVE' : 'POLLING'}
            </span>
          </div>
          <div className="mt-1 flex items-center justify-between">
            <span>Daemon Server</span>
            <span className="font-mono text-cyan-300">
              {overview?.scheduler.engine_state || 'INIT'}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex flex-1 flex-col min-w-0">
        {/* Top Telemetry Header */}
        <header className="sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/90 bg-[#090e1c]/90 px-6 py-3.5 backdrop-blur">
          <div className="flex flex-wrap items-center gap-2 lg:hidden">
            <select
              value={activeTab}
              onChange={(e) => setActiveTab(e.target.value)}
              className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white"
            >
              {NAV_ITEMS.map((n) => (
                <option key={n.id} value={n.id}>
                  {n.label}
                </option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs">
            <span className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1 font-mono text-slate-300">
              <Activity className="h-3.5 w-3.5 text-emerald-400" />
              Modo: <strong className="text-cyan-300">{overview?.kpis.bankroll.execution_mode || 'AUTONOMOUS_PAPER'}</strong>
            </span>
            {overview && (
              <span className="rounded-lg border border-slate-800 bg-slate-900 px-3 py-1 font-mono text-slate-300">
                Banca:{' '}
                <strong className="text-emerald-400">
                  {overview.kpis.bankroll.current_bankroll.toLocaleString()}{' '}
                  {overview.kpis.bankroll.currency}
                </strong>
              </span>
            )}
          </div>

          <button
            onClick={handleRunCycle}
            disabled={runningCycle}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-1.5 text-xs font-semibold text-white shadow hover:bg-emerald-500 disabled:opacity-50"
          >
            <Play className="h-3.5 w-3.5" />
            {runningCycle ? 'Agentes em Execução...' : 'Executar Ciclo Autónomo'}
          </button>
        </header>

        {/* Page Body */}
        <main className="flex-1 p-6">
          {activeTab === 'betway' && (
            <BetwaySportsbookPage onSelectMatch={setSelectedMatchId} />
          )}
          {activeTab === 'overview' && (
            <OverviewPage data={overview} onNavigate={(tab) => setActiveTab(tab)} />
          )}
          {activeTab === 'live' && (
            <FixturesPage initialWindow="live" onSelectMatch={setSelectedMatchId} />
          )}
          {activeTab === 'today' && (
            <FixturesPage initialWindow="today" onSelectMatch={setSelectedMatchId} />
          )}
          {activeTab === 'week' && (
            <FixturesPage initialWindow="week" onSelectMatch={setSelectedMatchId} />
          )}
          {activeTab === 'predictions' && (
            <PredictionsPage onSelectMatch={setSelectedMatchId} />
          )}
          {activeTab === 'value' && (
            <ValueBetwayPage onSelectMatch={setSelectedMatchId} />
          )}
          {activeTab === 'math' && <MathLabPage />}
          {activeTab === 'performance' && <PerformancePage />}
          {activeTab === 'backtest' && <BacktestPage />}
          {activeTab === 'agents' && <AgentControlPage />}
          {activeTab === 'admin' && <AdminPanelPage />}
        </main>
      </div>

      {/* Deep 12-Agent Match Report Modal */}
      <MatchDetailModal matchId={selectedMatchId} onClose={() => setSelectedMatchId(null)} />
    </div>
  );
};
