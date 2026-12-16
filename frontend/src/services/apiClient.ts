import type {
  AdminConfig,
  AgentInfo,
  AuditLogItem,
  BetwayCatalogResponse,
  DashboardOverview,
  ExecutionOrder,
  FixtureItem,
  PredictionReport,
  SmartCrossedTicket,
  TopWinnerItem,
  ValueOpportunity,
} from '../types/api';
import {
  addLocalPaperOrder,
  buildCrossedTicketsFromEvents,
  getStandaloneBetwayEvents,
  loadLocalOrders,
  saveLocalConfig,
  standaloneGetAgents,
  standaloneGetBetwayCatalog,
  standaloneGetDashboard,
  standaloneGetFixtures,
  standaloneGetPredictions,
} from './betwayStandaloneEngine';

const API_BASE = import.meta.env.VITE_API_BASE || '';

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  if (!resp.ok) {
    const errText = await resp.text();
    throw new Error(errText || `HTTP ${resp.status}`);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  getBetwayCatalog: async (params: {
    feed?: string;
    sport?: string;
    league?: string;
    search?: string;
  } = {}): Promise<BetwayCatalogResponse> => {
    try {
      const qs = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
      const suffix = qs.toString() ? `?${qs.toString()}` : '';
      return await request<BetwayCatalogResponse>(`/api/betway/catalog${suffix}`);
    } catch {
      return standaloneGetBetwayCatalog(params);
    }
  },

  getSmartCrossedTickets: async (): Promise<{
    currency: string;
    bankroll: number;
    top5_winners?: TopWinnerItem[];
    tickets: SmartCrossedTicket[];
  }> => {
    try {
      return await request<{
        currency: string;
        bankroll: number;
        top5_winners?: TopWinnerItem[];
        tickets: SmartCrossedTicket[];
      }>('/api/betway/smart-tickets');
    } catch {
      const evs = await getStandaloneBetwayEvents();
      const cfg = saveLocalConfig({});
      const built = buildCrossedTicketsFromEvents(evs, cfg.current_bankroll, cfg.currency);
      return {
        currency: cfg.currency,
        bankroll: cfg.current_bankroll,
        top5_winners: built.top5_winners,
        tickets: built.tickets,
      };
    }
  },

  recordPaperBetSlipOrder: async (item: {
    match_id: string;
    home_team: string;
    away_team: string;
    competition: string;
    kickoff_utc: string;
    market: string;
    selection: string;
    decimal_odds: number;
    model_probability: number;
    expected_value: number;
    stake_amount: number;
    bookmaker_url: string;
  }): Promise<ExecutionOrder> => {
    return addLocalPaperOrder({
      ...item,
      bookmaker: 'Betway Mozambique',
      execution_mode: 'AUTONOMOUS_PAPER',
      status: 'EXECUTED_PAPER',
      stake_pct: +(item.stake_amount / 50000).toFixed(4),
      potential_payout: +(item.stake_amount * item.decimal_odds).toFixed(2),
      realized_pnl: 0,
      notes: 'Registado a partir do Boletim Inteligente Betway MZ',
    });
  },

  getDashboard: async () => {
    try {
      return await request<DashboardOverview>('/api/dashboard/overview');
    } catch {
      return standaloneGetDashboard();
    }
  },

  getFixtures: async (params: Record<string, string | undefined> = {}) => {
    try {
      const qs = new URLSearchParams();
      Object.entries(params).forEach(([k, v]) => {
        if (v) qs.set(k, v);
      });
      const suffix = qs.toString() ? `?${qs.toString()}` : '';
      return await request<{
        count: number;
        filters: { competitions: string[]; countries: string[]; sports: string[] };
        fixtures: FixtureItem[];
      }>(`/api/fixtures${suffix}`);
    } catch {
      return standaloneGetFixtures();
    }
  },

  getFixtureDetail: async (matchId: string) => {
    try {
      return await request<
        FixtureItem & {
          odds_history: Array<{
            bookmaker: string;
            market: string;
            selection: string;
            decimal_odds: number;
            open_decimal_odds: number | null;
            movement_pct: number;
            source: string;
            recorded_at: string;
          }>;
          full_decision_report: PredictionReport | null;
        }
      >(`/api/fixtures/${encodeURIComponent(matchId)}`);
    } catch {
      const [fixRes, predRes] = await Promise.all([
        standaloneGetFixtures(),
        standaloneGetPredictions(),
      ]);
      const fix = fixRes.fixtures.find((f) => f.match_id === matchId) || fixRes.fixtures[0];
      const rep = predRes.predictions.find((p) => p.match_id === matchId) || null;
      return { ...fix, odds_history: [], full_decision_report: rep };
    }
  },

  getPredictions: async (onlyUpcoming = true) => {
    try {
      return await request<{ count: number; predictions: PredictionReport[] }>(
        `/api/intelligence/predictions?only_upcoming=${onlyUpcoming}`
      );
    } catch {
      return standaloneGetPredictions();
    }
  },

  getValueOpportunities: async (includeAllPriced = false) => {
    try {
      return await request<{
        count: number;
        bookmaker_name: string;
        bookmaker_target_url: string;
        currency: string;
        opportunities: ValueOpportunity[];
      }>(`/api/intelligence/value-opportunities?include_all_priced=${includeAllPriced}`);
    } catch {
      const preds = await standaloneGetPredictions();
      const opps = preds.predictions
        .flatMap((p) => p.evaluated_markets)
        .filter((m) => includeAllPriced || m.is_positive_ev)
        .sort((a, b) => b.expected_value - a.expected_value);
      return {
        count: opps.length,
        bookmaker_name: 'Betway Moçambique',
        bookmaker_target_url: 'https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077',
        currency: 'MZN',
        opportunities: opps,
      };
    }
  },

  submitManualOdds: (body: {
    match_id: string;
    market: string;
    selection: string;
    decimal_odds: number;
    bookmaker: string;
  }) =>
    request<{ match_id: string; recommendation_code: string; headline: string; best_ev: number }>(
      '/api/intelligence/manual-odds',
      { method: 'POST', body: JSON.stringify(body) }
    ),

  getPerformance: () =>
    request<{
      metrics: {
        audited_predictions_count: number;
        top_outcome_accuracy_pct: number | null;
        avg_brier_score: number | null;
        avg_log_loss: number | null;
        settled_orders_count: number;
        order_win_rate_pct: number | null;
        realized_pnl: number;
        roi_pct: number;
        currency: string;
      };
      audited_predictions: Array<{
        match_id: string;
        home_team: string;
        away_team: string;
        competition: string;
        kickoff_utc: string;
        actual_outcome: string;
        brier_score: number;
        log_loss: number;
        top_pick_correct: boolean;
      }>;
    }>('/api/intelligence/performance'),

  runBacktest: (body: { days_back: number; initial_bankroll: number; min_ev: number }) =>
    request<{
      disclaimer: string;
      total_matches_loaded: number;
      warmup_training_matches: number;
      out_of_sample_evaluated: number;
      accuracy_top_outcome_pct: number;
      brier_score: number | null;
      log_loss: number | null;
      avg_model_edge_vs_fair_pct: number;
      calibration: Array<{
        bucket: string;
        samples: number;
        predicted_prob: number;
        observed_frequency: number;
      }>;
      strategies: Record<
        string,
        {
          initial_bankroll: number;
          final_bankroll: number;
          hypothetical_net_pnl: number;
          roi_pct: number;
          max_drawdown_pct: number;
          total_bets: number;
          win_rate_pct: number;
        }
      >;
      equity_curve: Array<{
        step: number;
        date: string;
        match: string;
        flat_1pct: number;
        quarter_kelly: number;
        half_kelly: number;
      }>;
    }>('/api/intelligence/backtest', { method: 'POST', body: JSON.stringify(body) }),

  getAgents: async () => {
    try {
      return await request<{
        is_running_cycle: boolean;
        last_cycle_at: string | null;
        agents: AgentInfo[];
      }>('/api/agents');
    } catch {
      return standaloneGetAgents();
    }
  },

  toggleAgent: async (agentId: string, enabled: boolean) => {
    try {
      return await request<{ agent_id: string; enabled: boolean; status: string }>(`/api/agents/${agentId}`, {
        method: 'PATCH',
        body: JSON.stringify({ enabled }),
      });
    } catch {
      return { agent_id: agentId, enabled, status: enabled ? 'IDLE' : 'DISABLED' };
    }
  },

  runAutonomousCycle: async () => {
    try {
      return await request<Record<string, unknown>>('/api/agents/run-cycle', { method: 'POST' });
    } catch {
      const evs = await getStandaloneBetwayEvents(true);
      return { status: 'OK_STANDALONE', fixtures_synced: evs.length };
    }
  },

  getAdminOverview: async () => {
    try {
      return await request<{
        config: AdminConfig;
        scheduler: DashboardOverview['scheduler'];
        data_sources: DashboardOverview['data_sources'];
        orders_summary: { total_orders: number; by_status: Record<string, number> };
        recent_audit_logs: AuditLogItem[];
      }>('/api/admin/overview');
    } catch {
      const dash = await standaloneGetDashboard();
      const orders = loadLocalOrders();
      return {
        config: saveLocalConfig({}),
        scheduler: dash.scheduler,
        data_sources: dash.data_sources,
        orders_summary: { total_orders: orders.length, by_status: { EXECUTED_PAPER: orders.length } },
        recent_audit_logs: [
          {
            id: 1,
            category: 'DATA',
            level: 'INFO',
            actor: 'BetwayMZLiveEdge',
            message: 'Sincronização direta em tempo real com feed público betway.co.mz ativa.',
            details: {},
            created_at: new Date().toISOString(),
          },
        ],
      };
    }
  },

  updateAdminConfig: async (cfg: Partial<AdminConfig>) => {
    try {
      return await request<{ status: string; config: AdminConfig }>('/api/admin/config', {
        method: 'PUT',
        body: JSON.stringify(cfg),
      });
    } catch {
      return { status: 'UPDATED', config: saveLocalConfig(cfg) };
    }
  },

  controlScheduler: async (action: 'pause' | 'resume' | 'stop' | 'trigger') => {
    try {
      return await request<Record<string, unknown>>(`/api/admin/scheduler/${action}`, { method: 'POST' });
    } catch {
      if (action === 'trigger') await getStandaloneBetwayEvents(true);
      return { action, status: 'OK' };
    }
  },

  getOrders: async (status?: string) => {
    try {
      return await request<{ count: number; currency: string; orders: ExecutionOrder[] }>(
        `/api/admin/orders${status ? `?status=${status}` : ''}`
      );
    } catch {
      const local = loadLocalOrders();
      return { count: local.length, currency: 'MZN', orders: local };
    }
  },

  manageOrder: (orderId: number, action: 'approve' | 'reject' | 'void') =>
    request<{ id: number; status: string }>(`/api/admin/orders/${orderId}/${action}`, {
      method: 'POST',
    }),
};
