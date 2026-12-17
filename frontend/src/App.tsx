import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ExternalLink,
  Mail,
  Radio,
  RefreshCw,
  Shield,
  Swords,
  Ticket,
} from 'lucide-react';
import { CleanAdminLogsPage } from './pages/CleanAdminLogsPage';
import { CrossedTicketsPage } from './pages/CrossedTicketsPage';
import { DailyEmailDigestPage } from './pages/DailyEmailDigestPage';
import { LiveWatchingsPage } from './pages/LiveWatchingsPage';
import { TeamHistoryH2HPage } from './pages/TeamHistoryH2HPage';
import {
  BETWAY_AFFILIATE_BASE,
  buildStudiedListsAndCrossedTickets,
  fetchLatestGeminiDigest,
  getAdminLogs,
  syncLiveBetwayWatching,
  type AdminLogRecord,
  type GeminiBackgroundDigest,
  type WatchedMatch,
} from './services/onlineIntelligenceEngine';

const TABS = [
  { id: 'watchings', label: '1. Jogos & Ao Vivo', icon: Radio },
  { id: 'tickets', label: '2. Bilhetes (20MT → +1000MT)', icon: Ticket },
  { id: 'history', label: '3. Histórico Equipas (H2H)', icon: Swords },
  { id: 'email', label: '4. Lista Email (3x/Dia)', icon: Mail },
  { id: 'admin', label: '5. Admin & Logs', icon: Shield },
] as const;

type TabId = (typeof TABS)[number]['id'];

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<TabId>('tickets');
  const [matches, setMatches] = useState<WatchedMatch[]>([]);
  const [logs, setLogs] = useState<AdminLogRecord[]>([]);
  const [geminiDigest, setGeminiDigest] = useState<GeminiBackgroundDigest | null>(null);
  const [loading, setLoading] = useState(true);
  const [lastSyncAt, setLastSyncAt] = useState<string | null>(null);

  const [h2hPair, setH2hPair] = useState<{ home: string; away: string }>({
    home: '',
    away: '',
  });

  const refreshLiveOnlineData = useCallback(async () => {
    setLoading(true);
    try {
      const [liveList, digest] = await Promise.all([
        syncLiveBetwayWatching(),
        fetchLatestGeminiDigest(),
      ]);
      setMatches(liveList);
      if (digest) setGeminiDigest(digest);
      setLogs(getAdminLogs());
      setLastSyncAt(new Date().toISOString());
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshLiveOnlineData();
    const timer = setInterval(refreshLiveOnlineData, 25000);
    return () => clearInterval(timer);
  }, [refreshLiveOnlineData]);

  const studied = useMemo(() => buildStudiedListsAndCrossedTickets(matches), [matches]);

  const handleInspectHistory = (home: string, away: string) => {
    setH2hPair({ home, away });
    setActiveTab('history');
    window.scrollTo({ top: 0, behavior: 'smooth' });
  };

  const liveCount = matches.filter((m) => m.isLive).length;

  return (
    <div className="min-h-screen bg-[#060913] text-slate-100">
      {/* Clean Friendly Top Navigation Bar */}
      <header className="sticky top-0 z-40 border-b border-slate-800/90 bg-[#090e1c]/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#00a826] to-cyan-500 font-black text-white">
              BQ
            </div>
            <div>
              <div className="text-sm font-black tracking-wide text-white">
                BETQUANT AI • MOÇAMBIQUE
              </div>
              <div className="text-[11px] font-medium text-emerald-400">
                {matches.length} jogos reais Betway • {liveCount} AO VIVO • Teto Máx. 200 MT
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              onClick={refreshLiveOnlineData}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-bold text-slate-200 hover:bg-slate-800"
            >
              <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-emerald-400' : ''}`} />
              Sync 25s
            </button>
            <a
              href={BETWAY_AFFILIATE_BASE}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#00a826] px-3.5 py-1.5 text-xs font-extrabold text-white shadow hover:bg-[#00c42d]"
            >
              Abrir Betway MZ <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>

        {/* 5 Friendly Tabs */}
        <div className="mx-auto flex max-w-7xl gap-1.5 overflow-x-auto px-4 pb-2.5">
          {TABS.map((t) => {
            const Icon = t.icon;
            const active = activeTab === t.id;
            return (
              <button
                key={t.id}
                onClick={() => setActiveTab(t.id)}
                className={`inline-flex shrink-0 items-center gap-2 rounded-xl px-4 py-2 text-xs font-extrabold transition ${
                  active
                    ? 'bg-[#00a826] text-white shadow-md shadow-emerald-600/20'
                    : 'bg-[#0f172a] text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                <Icon className="h-3.5 w-3.5" />
                <span>{t.label}</span>
              </button>
            );
          })}
        </div>
      </header>

      {/* Main Content */}
      <main className="mx-auto max-w-7xl p-4 sm:p-6">
        {activeTab === 'watchings' && (
          <LiveWatchingsPage
            matches={matches}
            loading={loading}
            onRefresh={refreshLiveOnlineData}
            onInspectHistory={handleInspectHistory}
          />
        )}

        {activeTab === 'tickets' && (
          <CrossedTicketsPage
            top5={studied.top5}
            top10={studied.top10}
            safeTickets={studied.safeCrossedTickets}
            target1000Tickets={studied.target1000Tickets}
            onInspectHistory={handleInspectHistory}
          />
        )}

        {activeTab === 'history' && (
          <TeamHistoryH2HPage
            matches={matches}
            initialHome={h2hPair.home}
            initialAway={h2hPair.away}
          />
        )}

        {activeTab === 'email' && (
          <DailyEmailDigestPage
            top5={studied.top5}
            top10={studied.top10}
            target1000Tickets={studied.target1000Tickets}
            safeTickets={studied.safeCrossedTickets}
            geminiDigest={geminiDigest}
          />
        )}

        {activeTab === 'admin' && (
          <CleanAdminLogsPage
            matches={matches}
            logs={(logs.length > 0 ? logs : getAdminLogs())}
            geminiDigest={geminiDigest}
            loading={loading}
            lastSyncAt={lastSyncAt}
            onRefresh={refreshLiveOnlineData}
          />
        )}
      </main>
    </div>
  );
};
