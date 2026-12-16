import React, { useCallback, useEffect, useMemo, useState } from 'react';
import {
  CheckCircle2,
  ExternalLink,
  Eye,
  Flame,
  Radio,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Ticket,
  Trash2,
  Zap,
} from 'lucide-react';
import { api } from '../services/apiClient';
import type {
  BetwayCatalogEvent,
  BetwayCatalogResponse,
  BetwayQuoteOverlay,
  SmartCrossedTicket,
  TopWinnerItem,
} from '../types/api';

interface SlipItem {
  key: string;
  event: BetwayCatalogEvent;
  quote: BetwayQuoteOverlay;
}

interface Props {
  onSelectMatch: (matchId: string) => void;
}

export const BetwaySportsbookPage: React.FC<Props> = ({ onSelectMatch }) => {
  const [catalog, setCatalog] = useState<BetwayCatalogResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [feedTab, setFeedTab] = useState<'ALL' | 'LIVE' | 'HIGHLIGHTS' | 'UPCOMING' | 'VALUE_ONLY'>('ALL');
  const [sport, setSport] = useState('');
  const [selectedLeague, setSelectedLeague] = useState('');
  const [search, setSearch] = useState('');

  // Smart Betway MZ Bet Slip state
  const [slip, setSlip] = useState<SlipItem[]>([]);
  const [slipMode, setSlipMode] = useState<'SINGLE' | 'MULTI'>('SINGLE');
  const [stakeMzn, setStakeMzn] = useState<number>(500);
  const [slipFeedback, setSlipFeedback] = useState('');
  const [smartTickets, setSmartTickets] = useState<SmartCrossedTicket[]>([]);
  const [top5Winners, setTop5Winners] = useState<TopWinnerItem[]>([]);
  const [showSmartTickets, setShowSmartTickets] = useState(true);
  const [ticketsMsg, setTicketsMsg] = useState('');

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    try {
      const apiFeed = feedTab === 'VALUE_ONLY' ? 'ALL' : feedTab;
      const [res, tkRes] = await Promise.all([
        api.getBetwayCatalog({
          feed: apiFeed,
          sport: sport || undefined,
          league: selectedLeague || undefined,
          search: search || undefined,
        }),
        api.getSmartCrossedTickets(),
      ]);
      setCatalog(res);
      setSmartTickets(tkRes.tickets);
      setTop5Winners(tkRes.top5_winners || []);
    } finally {
      setLoading(false);
    }
  }, [feedTab, sport, selectedLeague, search]);

  useEffect(() => {
    loadCatalog();
    const interval = setInterval(loadCatalog, 30000);
    return () => clearInterval(interval);
  }, [loadCatalog]);

  const visibleEvents = useMemo(() => {
    if (!catalog) return [];
    if (feedTab !== 'VALUE_ONLY') return catalog.events;
    return catalog.events.filter(
      (ev) =>
        ev.ai_overlay.recommendation_code === 'VALUE_OPPORTUNITY' ||
        ev.quotes.some((q) => q.is_positive_ev)
    );
  }, [catalog, feedTab]);

  const toggleSlipSelection = (event: BetwayCatalogEvent, quote: BetwayQuoteOverlay) => {
    const key = `${event.match_id}:${quote.market}:${quote.selection}`;
    setSlipFeedback('');
    setSlip((prev) => {
      const exists = prev.some((x) => x.key === key);
      if (exists) return prev.filter((x) => x.key !== key);
      // Replace same-match selection in MULTI mode to avoid correlated invalid accumulators
      const withoutSameMatch = prev.filter((x) => x.event.match_id !== event.match_id);
      const next = [...withoutSameMatch, { key, event, quote }];
      if (next.length > 1) setSlipMode('MULTI');
      if (quote.recommended_stake_amount > 0 && prev.length === 0) {
        setStakeMzn(Math.round(quote.recommended_stake_amount));
      }
      return next;
    });
  };

  const combinedOdds = useMemo(() => {
    if (slip.length === 0) return 0;
    if (slipMode === 'MULTI') {
      return slip.reduce((acc, item) => acc * item.quote.decimal_odds, 1);
    }
    return slip.reduce((acc, item) => acc + item.quote.decimal_odds, 0) / slip.length;
  }, [slip, slipMode]);

  const combinedModelProb = useMemo(() => {
    if (slip.length === 0) return 0;
    if (slipMode === 'MULTI') {
      return slip.reduce(
        (acc, item) => acc * (item.quote.model_probability ?? item.quote.implied_probability),
        1
      );
    }
    return (
      slip.reduce(
        (acc, item) => acc + (item.quote.model_probability ?? item.quote.implied_probability),
        0
      ) / slip.length
    );
  }, [slip, slipMode]);

  const slipEv = combinedOdds > 0 ? combinedModelProb * combinedOdds - 1 : 0;
  const totalStaked = slipMode === 'MULTI' ? (slip.length > 0 ? stakeMzn : 0) : stakeMzn * slip.length;
  const potentialReturn =
    slipMode === 'MULTI'
      ? stakeMzn * combinedOdds
      : slip.reduce((sum, item) => sum + stakeMzn * item.quote.decimal_odds, 0);

  const buildBetwayLaunchUrl = () => {
    const base =
      catalog?.bookmaker_base_url ||
      'https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077';
    const oids = slip.map((s) => s.quote.outcome_id).filter(Boolean);
    if (oids.length === 0) return base;
    const sep = base.includes('?') ? '&' : '?';
    return `${base}${sep}outcomeId=${encodeURIComponent(String(oids[0]))}`;
  };

  const handleRecordPaperSlip = async () => {
    if (slip.length === 0) return;
    for (const item of slip) {
      await api.recordPaperBetSlipOrder({
        match_id: item.event.match_id,
        home_team: item.event.home_team,
        away_team: item.event.away_team,
        competition: item.event.competition,
        kickoff_utc: item.event.kickoff_utc,
        market: item.quote.market,
        selection: item.quote.selection,
        decimal_odds: item.quote.decimal_odds,
        model_probability: item.quote.model_probability ?? item.quote.implied_probability,
        expected_value: item.quote.expected_value ?? 0,
        stake_amount: stakeMzn,
        bookmaker_url: item.quote.deeplink_url,
      });
    }
    setSlipFeedback(`Registada(s) ${slip.length} ordem(ns) simulada(s) na banca em MZN.`);
  };

  const handleLoadTicketToSlip = (ticket: SmartCrossedTicket) => {
    if (!catalog) return;
    const loaded: SlipItem[] = [];
    for (const leg of ticket.legs) {
      const ev =
        catalog.events.find((e) => e.match_id === leg.match_id) || {
          match_id: leg.match_id,
          betway_event_id: null,
          is_betway_direct: true,
          sport: 'FOOTBALL',
          competition: leg.competition,
          country: '',
          home_team: leg.home_team,
          away_team: leg.away_team,
          kickoff_utc: leg.kickoff_utc,
          status: 'SCHEDULED',
          status_detail: '',
          home_score: null,
          away_score: null,
          source: 'Betway MZ',
          quality_status: 'VERIFIED',
          quotes: [],
          ai_overlay: {
            recommendation_code: 'VALUE_OPPORTUNITY',
            headline: '',
            consensus_confidence: 0.65,
            best_ev: leg.expected_value,
            p_home_win: leg.model_probability,
            p_draw: 0.25,
            p_away_win: 0.25,
            p_over_25: 0.5,
            p_btts_yes: 0.5,
            expected_home_score: 1.5,
            expected_away_score: 1.1,
          },
        };
      const qt: BetwayQuoteOverlay = {
        bookmaker: 'Betway Mozambique',
        market: leg.market,
        selection: leg.selection,
        decimal_odds: leg.decimal_odds,
        open_decimal_odds: leg.decimal_odds,
        implied_probability: +(1 / leg.decimal_odds).toFixed(4),
        source: `Betway MZ (outcomeId=${leg.outcome_id || ''})`,
        bookmaker_url: leg.deeplink_url,
        outcome_id: leg.outcome_id,
        deeplink_url: leg.deeplink_url,
        model_probability: leg.model_probability,
        expected_value: leg.expected_value,
        is_positive_ev: leg.expected_value >= 0,
        recommended_stake_amount: ticket.recommended_stake,
        recommended_stake_pct: 0.015,
      };
      loaded.push({
        key: `${leg.match_id}:${leg.market}:${leg.selection}`,
        event: ev,
        quote: qt,
      });
    }
    setSlip(loaded);
    setSlipMode('MULTI');
    setStakeMzn(ticket.recommended_stake);
    setSlipFeedback(`Carregado "${ticket.title}" (${loaded.length} seleções cruzadas).`);
  };

  const handleExecuteSmartTicketPaper = async (ticket: SmartCrossedTicket) => {
    const perLegStake = Math.max(50, Math.round(ticket.recommended_stake / Math.max(1, ticket.legs.length)));
    for (const leg of ticket.legs) {
      await api.recordPaperBetSlipOrder({
        match_id: leg.match_id,
        home_team: leg.home_team,
        away_team: leg.away_team,
        competition: leg.competition,
        kickoff_utc: leg.kickoff_utc,
        market: leg.market,
        selection: leg.selection,
        decimal_odds: leg.decimal_odds,
        model_probability: leg.model_probability,
        expected_value: leg.expected_value,
        stake_amount: perLegStake,
        bookmaker_url: leg.deeplink_url,
      });
    }
    setTicketsMsg(`Registado "${ticket.title}" no portefólio autónomo Paper (${ticket.recommended_stake} ${ticket.currency}).`);
  };

  const handleExecuteAllThreeTickets = async () => {
    for (const tk of smartTickets) {
      await handleExecuteSmartTicketPaper(tk);
    }
    setTicketsMsg('Os 3 Bilhetes Cruzados IA foram registados no portefólio autónomo Paper (ver Admin Panel -> Fila de Execução).');
  };

  const renderOddButton = (
    ev: BetwayCatalogEvent,
    label: string,
    quote: BetwayQuoteOverlay | undefined
  ) => {
    if (!quote) {
      return (
        <div className="flex h-14 flex-col items-center justify-center rounded-xl border border-slate-800/70 bg-slate-900/40 text-[11px] text-slate-600">
          <span>{label}</span>
          <span>—</span>
        </div>
      );
    }
    const key = `${ev.match_id}:${quote.market}:${quote.selection}`;
    const isSelected = slip.some((s) => s.key === key);
    const isVal = quote.is_positive_ev;

    return (
      <button
        type="button"
        onClick={() => toggleSlipSelection(ev, quote)}
        className={`relative flex h-14 flex-col items-center justify-center rounded-xl border px-2 transition ${
          isSelected
            ? 'border-[#00d632] bg-[#00a826] text-white shadow-lg shadow-emerald-500/20'
            : isVal
            ? 'border-emerald-500/50 bg-emerald-500/10 text-white hover:bg-emerald-500/20'
            : 'border-slate-800 bg-[#131c31] text-slate-200 hover:border-slate-600 hover:bg-slate-800'
        }`}
      >
        {isVal && !isSelected && (
          <span className="absolute -top-2 right-1 rounded bg-emerald-500 px-1.5 py-0.2 font-mono text-[9px] font-extrabold text-slate-950">
            +{((quote.expected_value || 0) * 100).toFixed(1)}% EV
          </span>
        )}
        <span className={`text-[10px] ${isSelected ? 'text-emerald-100' : 'text-slate-400'}`}>
          {label}
        </span>
        <span className="font-mono text-sm font-extrabold">
          {quote.decimal_odds.toFixed(2)}
        </span>
      </button>
    );
  };

  return (
    <div className="space-y-5">
      {/* Betway Mozambique Top Live Banner */}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#00a826]/40 bg-gradient-to-r from-[#071812] via-[#0c2219] to-[#0d1527] p-5">
        <div>
          <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-[#00e639]">
            <Radio className="h-4 w-4 animate-pulse" /> Feed Público em Tempo Real • Betway Moçambique (betway.co.mz)
          </div>
          <h1 className="mt-1 text-xl font-black text-white">
            Betway Moçambique — Todos os Jogos & Inteligência Quantitativa IA
          </h1>
          <p className="mt-0.5 text-xs text-slate-300">
            {catalog?.total_events ?? 0} jogos disponíveis •{' '}
            <strong className="text-rose-400">{catalog?.live_events ?? 0} AO VIVO agora</strong> •
            Odds reais da Betway MZ cruzadas com os 12 agentes matemáticos (Poisson + Dixon-Coles + Fractional Kelly).
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <button
            onClick={() => setShowSmartTickets(!showSmartTickets)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/40 bg-emerald-500/15 px-3.5 py-2 text-xs font-extrabold text-emerald-300 hover:bg-emerald-500/25"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {showSmartTickets ? 'Ocultar 3 Bilhetes IA' : 'Gerar 3 Bilhetes Cruzados IA'}
          </button>
          <button
            onClick={loadCatalog}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900/90 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-emerald-400' : ''}`} />
            Sincronizar Feed (30s)
          </button>
          <a
            href={
              catalog?.bookmaker_base_url ||
              'https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077'
            }
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#00a826] px-4 py-2 text-xs font-extrabold text-white shadow hover:bg-[#00c22c]"
          >
            Página Oficial Betway MZ <ExternalLink className="h-3.5 w-3.5" />
          </a>
        </div>
      </div>

      {/* AI 3 Crossed Smart Tickets Matrix */}
      {showSmartTickets && smartTickets.length > 0 && (
        <div className="rounded-2xl border border-emerald-500/35 bg-gradient-to-b from-[#0b1829] to-[#0a1322] p-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3.5">
            <div>
              <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-emerald-400">
                <Sparkles className="h-4 w-4" /> Top 5 Potenciais Vencedores Reais → Cruzados em 3 Bilhetes Prontos
              </div>
              <p className="mt-0.5 text-xs text-slate-300">
                A IA escolheu os <strong>5 favoritos mais fortes da Betway Moçambique</strong> (sem jogos virtuais) e dividiu-os em <strong>3 bilhetes cruzados</strong> para não perderes tudo se 1 equipa falhar.
              </p>
            </div>
            <button
              type="button"
              onClick={handleExecuteAllThreeTickets}
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white shadow hover:bg-emerald-500"
            >
              <Zap className="h-3.5 w-3.5" /> Fazer as 3 Apostas no Sistema (MZN)
            </button>
          </div>

          {top5Winners.length > 0 && (
            <div className="mt-3.5 grid gap-2 sm:grid-cols-5">
              {top5Winners.map((w) => (
                <a
                  key={w.match_id}
                  href={w.deeplink_url}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-xl border border-emerald-500/30 bg-slate-950/80 p-2.5 text-xs transition hover:border-emerald-400"
                >
                  <div className="flex items-center justify-between font-mono text-[10px]">
                    <span className="rounded bg-emerald-500/20 px-1.5 py-0.5 font-bold text-emerald-300">
                      VENCEDOR #{w.rank}
                    </span>
                    <span className="font-bold text-amber-300">Odd {w.decimal_odds.toFixed(2)}</span>
                  </div>
                  <div className="mt-1.5 truncate font-extrabold text-white">
                    Vitória: {w.winner_name}
                  </div>
                  <div className="truncate text-[10px] text-slate-400">
                    {w.home_team} vs {w.away_team}
                  </div>
                  <div className="mt-1 text-[10px] font-semibold text-cyan-300">
                    Chance IA: {w.probability_pct}% • Abrir ↗
                  </div>
                </a>
              ))}
            </div>
          )}

          {ticketsMsg && (
            <div className="mt-3 rounded-xl border border-emerald-500/30 bg-emerald-500/15 px-3.5 py-2 text-xs font-semibold text-emerald-300">
              {ticketsMsg}
            </div>
          )}

          <div className="mt-4 grid gap-4 lg:grid-cols-3">
            {smartTickets.map((tk, idx) => (
              <div
                key={tk.ticket_id}
                className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-[#0f172a] p-4 shadow-md transition hover:border-emerald-500/40"
              >
                <div>
                  <div className="flex items-center justify-between">
                    <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] font-bold text-emerald-300">
                      BILHETE #{idx + 1} • {tk.legs_count} JOGOS
                    </span>
                    <span className="font-mono text-xs font-extrabold text-amber-300">
                      Odd Total {tk.combined_odds.toFixed(2)}
                    </span>
                  </div>
                  <h3 className="mt-2 text-sm font-bold text-white">{tk.title}</h3>
                  <p className="mt-0.5 text-[11px] text-slate-400">{tk.strategy}</p>

                  <div className="mt-3 space-y-2">
                    {tk.legs.map((leg) => (
                      <div
                        key={`${tk.ticket_id}-${leg.match_id}`}
                        className="rounded-xl border border-slate-800/90 bg-slate-950/70 p-2.5 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2 font-semibold text-white">
                          <span className="truncate">
                            {leg.home_team} vs {leg.away_team}
                          </span>
                          <span className="shrink-0 font-mono font-bold text-amber-300">
                            @{leg.decimal_odds.toFixed(2)}
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between text-[11px]">
                          <span className="font-semibold text-cyan-300">
                            {leg.market}: {leg.selection}
                          </span>
                          <span className="font-mono text-emerald-300">
                            Prob. IA {(leg.model_probability * 100).toFixed(0)}%
                          </span>
                        </div>
                        <div className="mt-1 flex items-center justify-between text-[10px] text-slate-500">
                          <span className="truncate">{leg.competition}</span>
                          <a
                            href={leg.deeplink_url}
                            target="_blank"
                            rel="noreferrer"
                            className="shrink-0 font-semibold text-[#00e639] hover:underline"
                          >
                            Abrir Jogo Betway ↗
                          </a>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="mt-4 border-t border-slate-800 pt-3">
                  <div className="flex items-center justify-between text-xs text-slate-300">
                    <span>Prob. Combinada IA:</span>
                    <strong className="font-mono text-cyan-300">
                      {(tk.combined_probability * 100).toFixed(1)}%
                    </strong>
                  </div>
                  <div className="mt-1 flex items-center justify-between text-xs text-slate-300">
                    <span>Stake Recomendada ({tk.recommended_stake} {tk.currency}):</span>
                    <strong className="font-mono text-[#00e639]">
                      Retorno {tk.potential_return.toLocaleString()} {tk.currency}
                    </strong>
                  </div>

                  <div className="mt-3 grid grid-cols-2 gap-2">
                    <button
                      type="button"
                      onClick={() => handleLoadTicketToSlip(tk)}
                      className="rounded-xl bg-[#00a826] px-3 py-2 text-[11px] font-extrabold text-white hover:bg-[#00c42d]"
                    >
                      Carregar no Boletim
                    </button>
                    <button
                      type="button"
                      onClick={() => handleExecuteSmartTicketPaper(tk)}
                      className="rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-3 py-2 text-[11px] font-bold text-cyan-300 hover:bg-cyan-500/20"
                    >
                      Apostar Paper MZN
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Category & Sport Filter Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-2">
          {[
            { id: 'ALL', label: `Todos os Jogos (${catalog?.total_events ?? 0})` },
            { id: 'LIVE', label: `AO VIVO (${catalog?.live_events ?? 0})` },
            { id: 'HIGHLIGHTS', label: 'Destaques Betway' },
            { id: 'UPCOMING', label: 'Próximos Jogos' },
            { id: 'VALUE_ONLY', label: '🔥 Apenas +EV (Valor IA)' },
          ].map((t) => (
            <button
              key={t.id}
              onClick={() => setFeedTab(t.id as typeof feedTab)}
              className={`rounded-xl px-3.5 py-2 text-xs font-bold transition ${
                feedTab === t.id
                  ? 'bg-[#00a826] text-white shadow'
                  : 'border border-slate-800 bg-[#0d1323] text-slate-300 hover:bg-slate-800'
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: '', label: 'Todos Desportos' },
            { id: 'FOOTBALL', label: '⚽ Futebol' },
            { id: 'TENNIS', label: '🎾 Ténis' },
            { id: 'BASKETBALL', label: '🏀 Basquete' },
          ].map((sp) => (
            <button
              key={sp.id}
              onClick={() => setSport(sp.id)}
              className={`rounded-xl px-3 py-1.5 text-xs font-semibold ${
                sport === sp.id
                  ? 'bg-cyan-600 text-white'
                  : 'border border-slate-800 bg-[#0d1323] text-slate-400 hover:text-white'
              }`}
            >
              {sp.label}
            </button>
          ))}
        </div>
      </div>

      {/* Search & League Pills */}
      <div className="flex flex-col gap-3 rounded-2xl border border-slate-800 bg-[#0d1323] p-4">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Pesquisar equipa, país ou competição na Betway Moçambique..."
              className="w-full rounded-xl border border-slate-700 bg-slate-900 py-2 pl-9 pr-3 text-xs text-white placeholder-slate-500 focus:border-[#00a826] focus:outline-none"
            />
          </div>
          {selectedLeague && (
            <button
              onClick={() => setSelectedLeague('')}
              className="rounded-xl bg-slate-800 px-3 py-2 text-xs text-cyan-300 hover:bg-slate-700"
            >
              Limpar Liga: {selectedLeague} ×
            </button>
          )}
        </div>

        {catalog && catalog.leagues.length > 0 && (
          <div className="flex gap-2 overflow-x-auto pb-1">
            <button
              onClick={() => setSelectedLeague('')}
              className={`shrink-0 rounded-lg px-2.5 py-1 text-[11px] font-semibold ${
                !selectedLeague ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40' : 'bg-slate-900 text-slate-400'
              }`}
            >
              Todas as Ligas
            </button>
            {catalog.leagues.slice(0, 18).map((lg) => (
              <button
                key={lg.league}
                onClick={() => setSelectedLeague(lg.league)}
                className={`shrink-0 rounded-lg px-2.5 py-1 text-[11px] font-medium transition ${
                  selectedLeague === lg.league
                    ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40'
                    : 'bg-slate-900 text-slate-400 hover:text-white'
                }`}
              >
                {lg.league} ({lg.count})
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Main Two-Column Layout: Betway Match List + Smart AI Bet Slip */}
      <div className="grid gap-5 xl:grid-cols-12">
        {/* Left 8 Columns: All Betway Matches */}
        <div className="space-y-3 xl:col-span-8">
          {visibleEvents.map((ev) => {
            const qHome = ev.quotes.find(
              (q) => (q.market === '1X2' || q.market === 'MONEYLINE') && q.selection === 'HOME'
            );
            const qDraw = ev.quotes.find((q) => q.market === '1X2' && q.selection === 'DRAW');
            const qAway = ev.quotes.find(
              (q) => (q.market === '1X2' || q.market === 'MONEYLINE') && q.selection === 'AWAY'
            );
            const qBttsY = ev.quotes.find((q) => q.market === 'BTTS' && q.selection === 'BTTS_YES');
            const qBttsN = ev.quotes.find((q) => q.market === 'BTTS' && q.selection === 'BTTS_NO');
            const isValue = ev.ai_overlay.recommendation_code === 'VALUE_OPPORTUNITY';

            return (
              <div
                key={ev.match_id}
                className={`rounded-2xl border p-4 transition ${
                  isValue
                    ? 'border-emerald-500/45 bg-gradient-to-r from-[#0d1729] to-[#0a1e1c]'
                    : 'border-slate-800/90 bg-[#0d1323] hover:border-slate-700'
                }`}
              >
                {/* Top Meta Row */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <div className="flex items-center gap-2">
                    {ev.status === 'LIVE' ? (
                      <span className="inline-flex items-center gap-1 rounded bg-rose-500/20 px-2 py-0.5 font-bold text-rose-400 animate-pulse">
                        ● AO VIVO • {ev.status_detail}
                      </span>
                    ) : (
                      <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-slate-300">
                        {new Date(ev.kickoff_utc).toLocaleDateString()}{' '}
                        {new Date(ev.kickoff_utc).toLocaleTimeString([], {
                          hour: '2-digit',
                          minute: '2-digit',
                        })}
                      </span>
                    )}
                    <span className="font-semibold text-cyan-300">
                      {ev.country} • {ev.competition}
                    </span>
                    {ev.is_betway_direct && (
                      <span className="rounded bg-[#00a826]/20 px-1.5 py-0.5 text-[10px] font-bold text-[#00e639]">
                        BETWAY MZ
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-2">
                    {isValue && (
                      <span className="inline-flex items-center gap-1 rounded-md bg-emerald-500/20 px-2 py-0.5 text-[10px] font-extrabold text-emerald-300">
                        <Flame className="h-3 w-3" /> IA +{(ev.ai_overlay.best_ev * 100).toFixed(1)}% EV
                      </span>
                    )}
                    <button
                      onClick={() => onSelectMatch(ev.match_id)}
                      className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1 text-[11px] font-semibold text-cyan-300 hover:bg-slate-700"
                    >
                      <Eye className="h-3 w-3" /> 12 Agentes
                    </button>
                  </div>
                </div>

                {/* Teams + Score + Interactive Betway Odds Grid */}
                <div className="mt-3 grid items-center gap-4 lg:grid-cols-12">
                  {/* Teams & AI Probabilities */}
                  <div className="lg:col-span-5">
                    <div className="flex items-center justify-between text-sm font-bold text-white">
                      <span>{ev.home_team}</span>
                      {ev.home_score !== null && (
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-amber-300">
                          {ev.home_score}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex items-center justify-between text-sm font-bold text-slate-200">
                      <span>{ev.away_team}</span>
                      {ev.away_score !== null && (
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-amber-300">
                          {ev.away_score}
                        </span>
                      )}
                    </div>

                    {/* AI Model Probability Bar */}
                    <div className="mt-2 flex flex-wrap items-center gap-2 font-mono text-[10px] text-slate-400">
                      <span className="text-cyan-300">
                        IA 1: {(ev.ai_overlay.p_home_win * 100).toFixed(0)}%
                      </span>
                      {ev.sport === 'FOOTBALL' && (
                        <span>X: {(ev.ai_overlay.p_draw * 100).toFixed(0)}%</span>
                      )}
                      <span className="text-cyan-300">
                        2: {(ev.ai_overlay.p_away_win * 100).toFixed(0)}%
                      </span>
                      {ev.sport === 'FOOTBALL' && (
                        <span className="text-amber-300">
                          • xG {ev.ai_overlay.expected_home_score}-{ev.ai_overlay.expected_away_score}
                        </span>
                      )}
                    </div>
                  </div>

                  {/* Interactive Betway MZ Odds Buttons */}
                  <div className="grid grid-cols-3 gap-2 sm:grid-cols-5 lg:col-span-7">
                    {renderOddButton(ev, '1 (Casa)', qHome)}
                    {ev.sport === 'FOOTBALL'
                      ? renderOddButton(ev, 'X (Empate)', qDraw)
                      : <div className="hidden sm:block" />}
                    {renderOddButton(ev, '2 (Fora)', qAway)}
                    {renderOddButton(ev, 'BTTS Sim', qBttsY)}
                    {renderOddButton(ev, 'BTTS Não', qBttsN)}
                  </div>
                </div>
              </div>
            );
          })}

          {!loading && visibleEvents.length === 0 && (
            <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-12 text-center text-xs text-slate-400">
              Nenhum jogo encontrado na Betway Moçambique para este filtro. Clique em "Sincronizar Feed" ou altere a aba.
            </div>
          )}
        </div>

        {/* Right 4 Columns: Persistent Smart AI Bet Slip (Boletim Inteligente Betway MZ) */}
        <div className="xl:col-span-4">
          <div className="sticky top-20 rounded-2xl border border-[#00a826]/40 bg-[#0d1323] p-5 shadow-xl">
            <div className="flex items-center justify-between border-b border-slate-800 pb-3">
              <div className="flex items-center gap-2 text-sm font-extrabold text-white">
                <Ticket className="h-4 w-4 text-[#00e639]" />
                Boletim Inteligente Betway ({slip.length})
              </div>
              {slip.length > 0 && (
                <button
                  onClick={() => setSlip([])}
                  className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" /> Limpar
                </button>
              )}
            </div>

            {/* Single / Multi Toggle */}
            <div className="mt-3 grid grid-cols-2 gap-2 rounded-xl bg-slate-900 p-1 text-xs font-bold">
              <button
                type="button"
                onClick={() => setSlipMode('SINGLE')}
                className={`rounded-lg py-1.5 transition ${
                  slipMode === 'SINGLE' ? 'bg-[#00a826] text-white' : 'text-slate-400'
                }`}
              >
                Simples
              </button>
              <button
                type="button"
                onClick={() => setSlipMode('MULTI')}
                className={`rounded-lg py-1.5 transition ${
                  slipMode === 'MULTI' ? 'bg-[#00a826] text-white' : 'text-slate-400'
                }`}
              >
                Múltipla ({slip.length})
              </button>
            </div>

            {slip.length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-400">
                Clique em qualquer odd <strong className="text-white">1 / X / 2 / BTTS</strong> na lista de jogos da Betway Moçambique para calcular o Valor Esperado (+EV), a stake Fractional Kelly em MZN e abrir diretamente na Betway.
              </div>
            ) : (
              <div className="mt-4 space-y-3">
                <div className="max-h-72 space-y-2.5 overflow-y-auto pr-1">
                  {slip.map((item) => (
                    <div
                      key={item.key}
                      className="rounded-xl border border-slate-800 bg-[#121a2f] p-3 text-xs"
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="font-bold text-white">
                          {item.event.home_team} vs {item.event.away_team}
                        </div>
                        <button
                          onClick={() => toggleSlipSelection(item.event, item.quote)}
                          className="text-slate-500 hover:text-rose-400"
                        >
                          ×
                        </button>
                      </div>
                      <div className="mt-1 flex items-center justify-between">
                        <span className="font-semibold text-cyan-300">
                          {item.quote.market} • {item.quote.selection}
                        </span>
                        <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono font-bold text-amber-300">
                          {item.quote.decimal_odds.toFixed(2)}
                        </span>
                      </div>
                      <div className="mt-1.5 flex items-center justify-between text-[11px] text-slate-400">
                        <span>
                          Prob. IA:{' '}
                          <strong className="text-slate-200">
                            {(
                              (item.quote.model_probability ?? item.quote.implied_probability) * 100
                            ).toFixed(1)}
                            %
                          </strong>
                        </span>
                        <span
                          className={`font-mono font-bold ${
                            (item.quote.expected_value || 0) >= 0
                              ? 'text-emerald-400'
                              : 'text-rose-400'
                          }`}
                        >
                          EV {(item.quote.expected_value || 0) >= 0 ? '+' : ''}
                          {((item.quote.expected_value || 0) * 100).toFixed(1)}%
                        </span>
                      </div>
                      {item.quote.outcome_id && (
                        <a
                          href={item.quote.deeplink_url}
                          target="_blank"
                          rel="noreferrer"
                          className="mt-2 inline-flex items-center gap-1 text-[10px] font-semibold text-[#00e639] hover:underline"
                        >
                          Pré-carregar outcome #{item.quote.outcome_id} na Betway MZ{' '}
                          <ExternalLink className="h-3 w-3" />
                        </a>
                      )}
                    </div>
                  ))}
                </div>

                {/* Stake Input & Kelly Quick Button */}
                <div className="rounded-xl border border-slate-800 bg-slate-900/90 p-3">
                  <div className="flex items-center justify-between text-[11px] text-slate-400">
                    <span>Valor da Aposta ({catalog?.currency || 'MZN'})</span>
                    {slip[0]?.quote.recommended_stake_amount > 0 && (
                      <button
                        type="button"
                        onClick={() =>
                          setStakeMzn(Math.round(slip[0].quote.recommended_stake_amount))
                        }
                        className="inline-flex items-center gap-1 text-[10px] font-bold text-emerald-400 hover:underline"
                      >
                        <Zap className="h-3 w-3" /> Usar Kelly IA (
                        {Math.round(slip[0].quote.recommended_stake_amount)} MZN)
                      </button>
                    )}
                  </div>
                  <input
                    type="number"
                    min={10}
                    step={50}
                    value={stakeMzn}
                    onChange={(e) => setStakeMzn(Math.max(0, Number(e.target.value)))}
                    className="mt-1.5 w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 font-mono text-sm font-bold text-white"
                  />

                  <div className="mt-3 space-y-1 text-xs">
                    <div className="flex justify-between text-slate-400">
                      <span>Odd {slipMode === 'MULTI' ? 'Combinada' : 'Média'}:</span>
                      <span className="font-mono font-bold text-amber-300">
                        {combinedOdds.toFixed(2)}
                      </span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Probabilidade Estimada IA:</span>
                      <span className="font-mono font-bold text-cyan-300">
                        {(combinedModelProb * 100).toFixed(1)}%
                      </span>
                    </div>
                    <div className="flex justify-between text-slate-400">
                      <span>Valor Esperado Matemático (EV):</span>
                      <span
                        className={`font-mono font-bold ${
                          slipEv >= 0 ? 'text-emerald-400' : 'text-rose-400'
                        }`}
                      >
                        {slipEv >= 0 ? '+' : ''}
                        {(slipEv * 100).toFixed(2)}%
                      </span>
                    </div>
                    <div className="flex justify-between border-t border-slate-800 pt-1.5 text-sm font-bold text-white">
                      <span>Retorno Potencial ({totalStaked.toLocaleString()} MZN):</span>
                      <span className="font-mono text-[#00e639]">
                        {potentialReturn.toLocaleString(undefined, { maximumFractionDigits: 2 })}{' '}
                        {catalog?.currency || 'MZN'}
                      </span>
                    </div>
                  </div>
                </div>

                {/* Human-in-the-Loop Official Betway Launch + Paper Order Recording */}
                <div className="space-y-2">
                  <a
                    href={buildBetwayLaunchUrl()}
                    target="_blank"
                    rel="noreferrer"
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#00a826] px-4 py-3 text-xs font-extrabold text-white shadow-lg shadow-emerald-600/20 hover:bg-[#00c42d]"
                  >
                    Abrir Boletim na Betway Moçambique <ExternalLink className="h-4 w-4" />
                  </a>

                  <button
                    type="button"
                    onClick={handleRecordPaperSlip}
                    className="flex w-full items-center justify-center gap-2 rounded-xl border border-cyan-500/40 bg-cyan-500/10 px-4 py-2.5 text-xs font-bold text-cyan-300 hover:bg-cyan-500/20"
                  >
                    <CheckCircle2 className="h-4 w-4" /> Registar Ordem Autónoma (Paper MZN)
                  </button>
                </div>

                {slipFeedback && (
                  <div className="rounded-lg bg-emerald-500/15 p-2 text-center text-[11px] font-semibold text-emerald-300">
                    {slipFeedback}
                  </div>
                )}

                <div className="flex items-start gap-2 rounded-xl border border-slate-800 bg-slate-950/70 p-2.5 text-[10px] text-slate-400">
                  <ShieldCheck className="h-4 w-4 shrink-0 text-emerald-400" />
                  <span>
                    Segurança da Conta: O boletim pré-carrega o <code>outcomeId</code> oficial na Betway MZ para confirmação humana na tua sessão, sem expor palavras-passe a bots.
                  </span>
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
};
