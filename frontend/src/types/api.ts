export interface MathPrediction {
  match_id: string;
  sport: string;
  expected_home_score: number;
  expected_away_score: number;
  expected_total_score: number;
  p_home_win: number;
  p_draw: number;
  p_away_win: number;
  p_over_05: number;
  p_over_15: number;
  p_over_25: number;
  p_over_35: number;
  p_under_25: number;
  p_under_35: number;
  p_btts_yes: number;
  p_btts_no: number;
  p_first_goal_home: number;
  p_first_goal_away: number;
  p_no_goal: number;
  p_first_half_over_05: number;
  p_second_half_over_05: number;
  exact_score_matrix: Record<string, number>;
  top_exact_scores: Array<{ score: string; probability: number }>;
  dixon_coles_rho: number;
  bayesian_shrinkage_weight: number;
  monte_carlo_runs: number;
  monte_carlo_home_win: number;
  monte_carlo_over_25: number;
  model_confidence: number;
  methodology: string[];
}

export interface ValueOpportunity {
  match_id: string;
  home_team?: string;
  away_team?: string;
  competition?: string;
  kickoff_utc?: string;
  market: string;
  selection: string;
  bookmaker: string;
  decimal_odds: number;
  open_decimal_odds: number | null;
  implied_probability: number;
  fair_market_probability: number | null;
  model_probability: number;
  expected_value: number;
  edge_pct: number;
  confidence_score: number;
  kelly_full_fraction: number;
  recommended_stake_pct: number;
  recommended_stake_amount: number;
  risk_level: string;
  is_positive_ev: boolean;
  bookmaker_url: string;
  betway_review_url?: string;
  currency?: string;
  notes: string;
}

export interface AgentReportItem {
  agent_id: string;
  agent_name: string;
  role: string;
  status: string;
  summary: string;
  metrics: Record<string, unknown>;
  warnings: string[];
  missing_information: string[];
  execution_ms: number;
  executed_at: string;
}

export interface RiskAssessment {
  approved: boolean;
  risk_level: string;
  recommended_stake_pct: number;
  recommended_stake_amount: number;
  current_bankroll: number;
  current_exposure_pct: number;
  daily_pnl_pct: number;
  consecutive_losses: number;
  reasons: string[];
}

export interface PredictionReport {
  match_id: string;
  home_team: string;
  away_team: string;
  competition: string;
  kickoff_utc: string;
  recommendation_code: string;
  headline: string;
  consensus_confidence: number;
  best_ev: number;
  math_prediction: MathPrediction;
  best_opportunity: ValueOpportunity | null;
  evaluated_markets: ValueOpportunity[];
  risk_assessment: RiskAssessment;
  agent_reports: AgentReportItem[];
  conflicts_identified: string[];
  missing_information: string[];
  supporting_evidence: string[];
  bookmaker_target_url?: string;
  generated_at: string;
}

export interface TeamStats {
  team_id?: string;
  team_name?: string;
  played?: number;
  wins?: number;
  draws?: number;
  losses?: number;
  goals_for?: number;
  goals_against?: number;
  points?: number;
  league_position?: number | null;
  recent_form?: string;
  elo_rating?: number;
  lineup_confirmed?: boolean;
}

export interface OddsQuoteItem {
  bookmaker: string;
  market: string;
  selection: string;
  decimal_odds: number;
  open_decimal_odds: number | null;
  implied_probability: number;
  fair_probability: number | null;
  bookmaker_margin: number | null;
  movement_pct: number;
  source: string;
  bookmaker_url: string;
  recorded_at?: string;
}

export interface FixtureItem {
  match_id: string;
  external_id: string;
  sport: string;
  competition: string;
  competition_code: string;
  country: string;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  minutes_to_kickoff: number;
  countdown_badge: string;
  status: string;
  status_detail: string;
  home_score: number | null;
  away_score: number | null;
  venue: string;
  home_stats: TeamStats;
  away_stats: TeamStats;
  odds_quotes: OddsQuoteItem[];
  provenance: {
    source: string;
    quality_status: string;
    collected_at: string | null;
    last_updated: string | null;
  };
  bookmaker_target_url: string;
  prediction_summary: {
    recommendation_code: string;
    headline: string;
    consensus_confidence: number;
    best_ev: number;
    math_prediction: MathPrediction;
    best_opportunity: ValueOpportunity | null;
  } | null;
}

export interface DashboardOverview {
  kpis: {
    total_matches_analysed: number;
    total_fixtures_tracked: number;
    matches_scheduled_today: number;
    matches_scheduled_tomorrow: number;
    matches_scheduled_this_week: number;
    matches_currently_live: number;
    matches_starting_30m: number;
    matches_starting_1h: number;
    matches_starting_3h: number;
    potential_value_opportunities: number;
    predictions_awaiting_results: number;
    historical_prediction_accuracy_pct: number | null;
    audited_matches_count: number;
    model_performance: {
      avg_brier_score: number | null;
      avg_log_loss: number | null;
    };
    risk_exposure: {
      active_exposure_amount: number;
      active_exposure_pct: number;
      active_orders_count: number;
      queued_for_approval_count: number;
      kill_switch_active: boolean;
    };
    bankroll: {
      currency: string;
      initial_bankroll: number;
      current_bankroll: number;
      net_pnl: number;
      roi_pct: number;
      execution_mode: string;
      bookmaker_name: string;
      bookmaker_target_url: string;
    };
  };
  charts: {
    competitions_breakdown: Array<{ competition: string; matches: number }>;
    top_ev_candidates: Array<{ match: string; ev_pct: number; confidence_pct: number }>;
    bankroll_curve: Array<{ label: string; bankroll: number }>;
  };
  scheduler: {
    engine_state: string;
    is_running_cycle: boolean;
    agent_cycle_minutes: number;
    last_cycle_at: string | null;
    jobs: Array<{ id: string; next_run_time: string | null }>;
  };
  data_sources: Record<
    string,
    { status: string; records: number; latency_ms: number; last_sync: string | null; notes: string }
  >;
  recent_notifications: Array<{
    type: string;
    title: string;
    payload: Record<string, unknown>;
    timestamp: string;
  }>;
}

export interface AgentInfo {
  agent_id: string;
  agent_name: string;
  role: string;
  enabled: boolean;
  status: string;
  current_task: string;
  last_execution: string | null;
  last_duration_ms: number;
  analyses_count: number;
  errors_count: number;
  last_result_summary: string;
}

export interface AdminConfig {
  execution_mode: string;
  currency: string;
  initial_bankroll: number;
  current_bankroll: number;
  kelly_fraction: number;
  max_stake_pct: number;
  max_daily_exposure_pct: number;
  daily_stop_loss_pct: number;
  weekly_stop_loss_pct: number;
  max_consecutive_losses: number;
  min_expected_value: number;
  min_confidence_score: number;
  kill_switch_active: boolean;
  scheduler_enabled: boolean;
  sync_interval_minutes: number;
  agent_cycle_minutes: number;
  bookmaker_name: string;
  bookmaker_target_url: string;
  updated_at: string | null;
}

export interface ExecutionOrder {
  id: number;
  match_id: string;
  home_team: string;
  away_team: string;
  competition: string;
  kickoff_utc: string;
  market: string;
  selection: string;
  bookmaker: string;
  bookmaker_url: string;
  execution_mode: string;
  status: string;
  decimal_odds: number;
  model_probability: number;
  expected_value: number;
  stake_pct: number;
  stake_amount: number;
  potential_payout: number;
  realized_pnl: number;
  notes: string;
  created_at: string;
  settled_at: string | null;
}

export interface AuditLogItem {
  id: number;
  category: string;
  level: string;
  actor: string;
  message: string;
  details: Record<string, unknown>;
  created_at: string;
}

export interface BetwayQuoteOverlay {
  bookmaker: string;
  market: string;
  selection: string;
  decimal_odds: number;
  open_decimal_odds: number | null;
  implied_probability: number;
  source: string;
  bookmaker_url: string;
  outcome_id: string | null;
  deeplink_url: string;
  model_probability: number | null;
  expected_value: number | null;
  is_positive_ev: boolean;
  recommended_stake_amount: number;
  recommended_stake_pct: number;
}

export interface BetwayCatalogEvent {
  match_id: string;
  betway_event_id: string | null;
  is_betway_direct: boolean;
  sport: string;
  competition: string;
  country: string;
  home_team: string;
  away_team: string;
  kickoff_utc: string;
  status: string;
  status_detail: string;
  home_score: number | null;
  away_score: number | null;
  source: string;
  quality_status: string;
  quotes: BetwayQuoteOverlay[];
  ai_overlay: {
    recommendation_code: string;
    headline: string;
    consensus_confidence: number;
    best_ev: number;
    p_home_win: number;
    p_draw: number;
    p_away_win: number;
    p_over_25: number;
    p_btts_yes: number;
    expected_home_score: number;
    expected_away_score: number;
  };
}

export interface BetwayCatalogResponse {
  bookmaker_name: string;
  bookmaker_base_url: string;
  currency: string;
  total_events: number;
  betway_direct_events: number;
  live_events: number;
  leagues: Array<{ league: string; count: number }>;
  events: BetwayCatalogEvent[];
}

export interface TopWinnerItem {
  rank: number;
  match_id: string;
  home_team: string;
  away_team: string;
  competition: string;
  selection: string;
  winner_name: string;
  decimal_odds: number;
  probability_pct: number;
  deeplink_url: string;
}

export interface SmartTicketLeg {
  rank?: number;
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
  outcome_id: string | null;
  deeplink_url: string;
}

export interface SmartCrossedTicket {
  ticket_id: string;
  title: string;
  strategy: string;
  legs_count: number;
  combined_odds: number;
  combined_probability: number;
  combined_ev: number;
  recommended_stake: number;
  potential_return: number;
  currency: string;
  legs: SmartTicketLeg[];
}


