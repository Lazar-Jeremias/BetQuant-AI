import type {
  AdminConfig,
  AgentInfo,
  AuditLogItem,
  DashboardOverview,
  ExecutionOrder,
  FixtureItem,
  PredictionReport,
  ValueOpportunity,
} from '../types/api';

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
  getDashboard: () => request<DashboardOverview>('/api/dashboard/overview'),

  getFixtures: (params: Record<string, string | undefined> = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v) qs.set(k, v);
    });
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    return request<{
      count: number;
      filters: { competitions: string[]; countries: string[]; sports: string[] };
      fixtures: FixtureItem[];
    }>(`/api/fixtures${suffix}`);
  },

  getFixtureDetail: (matchId: string) =>
    request<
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
    >(`/api/fixtures/${encodeURIComponent(matchId)}`),

  getPredictions: (onlyUpcoming = true) =>
    request<{ count: number; predictions: PredictionReport[] }>(
      `/api/intelligence/predictions?only_upcoming=${onlyUpcoming}`
    ),

  getValueOpportunities: (includeAllPriced = false) =>
    request<{
      count: number;
      bookmaker_name: string;
      bookmaker_target_url: string;
      currency: string;
      opportunities: ValueOpportunity[];
    }>(`/api/intelligence/value-opportunities?include_all_priced=${includeAllPriced}`),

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

  getAgents: () =>
    request<{
      is_running_cycle: boolean;
      last_cycle_at: string | null;
      agents: AgentInfo[];
    }>('/api/agents'),

  toggleAgent: (agentId: string, enabled: boolean) =>
    request<{ agent_id: string; enabled: boolean; status: string }>(`/api/agents/${agentId}`, {
      method: 'PATCH',
      body: JSON.stringify({ enabled }),
    }),

  runAutonomousCycle: () =>
    request<Record<string, unknown>>('/api/agents/run-cycle', { method: 'POST' }),

  getAdminOverview: () =>
    request<{
      config: AdminConfig;
      scheduler: DashboardOverview['scheduler'];
      data_sources: DashboardOverview['data_sources'];
      orders_summary: { total_orders: number; by_status: Record<string, number> };
      recent_audit_logs: AuditLogItem[];
    }>('/api/admin/overview'),

  updateAdminConfig: (cfg: Partial<AdminConfig>) =>
    request<{ status: string; config: AdminConfig }>('/api/admin/config', {
      method: 'PUT',
      body: JSON.stringify(cfg),
    }),

  controlScheduler: (action: 'pause' | 'resume' | 'stop' | 'trigger') =>
    request<Record<string, unknown>>(`/api/admin/scheduler/${action}`, { method: 'POST' }),

  getOrders: (status?: string) =>
    request<{ count: number; currency: string; orders: ExecutionOrder[] }>(
      `/api/admin/orders${status ? `?status=${status}` : ''}`
    ),

  manageOrder: (orderId: number, action: 'approve' | 'reject' | 'void') =>
    request<{ id: number; status: string }>(`/api/admin/orders/${orderId}/${action}`, {
      method: 'POST',
    }),
};
