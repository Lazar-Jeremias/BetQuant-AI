import React, { useEffect, useState } from 'react';
import { Calendar, ExternalLink, Eye, Filter, RefreshCw, Search } from 'lucide-react';
import { api } from '../services/apiClient';
import type { FixtureItem } from '../types/api';

interface Props {
  initialWindow?: string;
  onSelectMatch: (matchId: string) => void;
}

export const FixturesPage: React.FC<Props> = ({ initialWindow = '', onSelectMatch }) => {
  const [fixtures, setFixtures] = useState<FixtureItem[]>([]);
  const [competitions, setCompetitions] = useState<string[]>([]);
  const [countries, setCountries] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);

  const [windowFilter, setWindowFilter] = useState(initialWindow);
  const [sport, setSport] = useState('');
  const [competition, setCompetition] = useState('');
  const [country, setCountry] = useState('');
  const [search, setSearch] = useState('');

  useEffect(() => {
    setWindowFilter(initialWindow);
  }, [initialWindow]);

  const loadFixtures = async () => {
    setLoading(true);
    try {
      const res = await api.getFixtures({
        window: windowFilter || undefined,
        sport: sport || undefined,
        competition: competition || undefined,
        country: country || undefined,
        search: search || undefined,
      });
      setFixtures(res.fixtures);
      setCompetitions(res.filters.competitions);
      setCountries(res.filters.countries);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadFixtures();
  }, [windowFilter, sport, competition, country]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">Sports Fixture & Live Monitoring Centre</h1>
          <p className="text-xs text-slate-400">
            Futebol, Basquetebol e Ténis com classificação, forma recente, golos, Elo, odds e qualidade dos dados.
          </p>
        </div>
        <button
          onClick={loadFixtures}
          className="inline-flex items-center gap-2 rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> Atualizar
        </button>
      </div>

      {/* Time Window Quick Tabs */}
      <div className="flex flex-wrap gap-2">
        {[
          { id: '', label: 'Todos os Jogos' },
          { id: 'live', label: 'AO VIVO' },
          { id: 'starting_soon', label: 'A Começar (≤ 3h)' },
          { id: 'today', label: 'Jogos de Hoje' },
          { id: 'tomorrow', label: 'Amanhã' },
          { id: 'week', label: 'Calendário Semanal' },
          { id: 'finished', label: 'Terminados' },
        ].map((tab) => (
          <button
            key={tab.id}
            onClick={() => setWindowFilter(tab.id)}
            className={`rounded-xl px-3.5 py-1.5 text-xs font-semibold transition ${
              windowFilter === tab.id
                ? 'bg-emerald-600 text-white shadow'
                : 'border border-slate-800 bg-[#0d1323] text-slate-300 hover:bg-slate-800'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Multi-Filter Bar */}
      <div className="grid gap-3 rounded-2xl border border-slate-800 bg-[#0d1323] p-4 sm:grid-cols-2 lg:grid-cols-5">
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && loadFixtures()}
            placeholder="Pesquisar equipa ou liga..."
            className="w-full rounded-xl border border-slate-700 bg-slate-900/90 py-2 pl-9 pr-3 text-xs text-white placeholder-slate-500 focus:border-emerald-500 focus:outline-none"
          />
        </div>

        <select
          value={sport}
          onChange={(e) => setSport(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-900/90 px-3 py-2 text-xs text-slate-200"
        >
          <option value="">Todos os Desportos</option>
          <option value="FOOTBALL">Futebol</option>
          <option value="BASKETBALL">Basquetebol</option>
          <option value="TENNIS">Ténis</option>
        </select>

        <select
          value={competition}
          onChange={(e) => setCompetition(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-900/90 px-3 py-2 text-xs text-slate-200"
        >
          <option value="">Todas as Competições</option>
          {competitions.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <select
          value={country}
          onChange={(e) => setCountry(e.target.value)}
          className="rounded-xl border border-slate-700 bg-slate-900/90 px-3 py-2 text-xs text-slate-200"
        >
          <option value="">Todos os Países/Regiões</option>
          {countries.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>

        <button
          onClick={loadFixtures}
          className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-cyan-600 px-4 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
        >
          <Filter className="h-3.5 w-3.5" /> Aplicar Filtros ({fixtures.length})
        </button>
      </div>

      {/* Fixtures Table */}
      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-[#0d1323]">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/80 text-[11px] uppercase text-slate-400">
            <tr>
              <th className="p-3.5">Data / Estado</th>
              <th className="p-3.5">Competição</th>
              <th className="p-3.5">Confronto & Forma</th>
              <th className="p-3.5">Golos / Elo</th>
              <th className="p-3.5">Probabilidades IA</th>
              <th className="p-3.5">Odds Mercado</th>
              <th className="p-3.5">Sinal Multi-Agente</th>
              <th className="p-3.5 text-right">Ações</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {fixtures.map((f) => {
              const mp = f.prediction_summary?.math_prediction;
              const homeOdd = f.odds_quotes.find((o) => o.selection === 'HOME')?.decimal_odds;
              const drawOdd = f.odds_quotes.find((o) => o.selection === 'DRAW')?.decimal_odds;
              const awayOdd = f.odds_quotes.find((o) => o.selection === 'AWAY')?.decimal_odds;
              const isValue = f.prediction_summary?.recommendation_code === 'VALUE_OPPORTUNITY';

              return (
                <tr key={f.match_id} className="transition hover:bg-slate-800/35">
                  <td className="p-3.5 whitespace-nowrap">
                    <div className="flex items-center gap-1.5 font-medium text-slate-200">
                      <Calendar className="h-3.5 w-3.5 text-slate-400" />
                      {new Date(f.kickoff_utc).toLocaleDateString()}{' '}
                      {new Date(f.kickoff_utc).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
                    </div>
                    <span
                      className={`mt-1 inline-block rounded px-2 py-0.5 text-[10px] font-bold ${
                        f.status === 'LIVE'
                          ? 'bg-rose-500/20 text-rose-400 animate-pulse'
                          : f.countdown_badge.includes('STARTING')
                          ? 'bg-amber-500/20 text-amber-300'
                          : 'bg-slate-800 text-slate-400'
                      }`}
                    >
                      {f.countdown_badge}
                    </span>
                  </td>

                  <td className="p-3.5">
                    <div className="font-semibold text-cyan-300">{f.competition}</div>
                    <div className="text-[11px] text-slate-400">
                      {f.country} • {f.sport}
                    </div>
                  </td>

                  <td className="p-3.5">
                    <div className="flex items-center justify-between gap-2 font-semibold text-white">
                      <span>
                        {f.home_stats.league_position ? `#${f.home_stats.league_position} ` : ''}
                        {f.home_team}
                      </span>
                      {f.home_score !== null && (
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-amber-300">
                          {f.home_score}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 flex items-center justify-between gap-2 font-semibold text-slate-200">
                      <span>
                        {f.away_stats.league_position ? `#${f.away_stats.league_position} ` : ''}
                        {f.away_team}
                      </span>
                      {f.away_score !== null && (
                        <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-amber-300">
                          {f.away_score}
                        </span>
                      )}
                    </div>
                    <div className="mt-1 text-[10px] font-mono text-slate-400">
                      Forma: {f.home_stats.recent_form || '—'} vs {f.away_stats.recent_form || '—'}
                    </div>
                  </td>

                  <td className="p-3.5 font-mono text-[11px] text-slate-300">
                    <div>
                      GF/GA: {f.home_stats.goals_for ?? 0}/{f.home_stats.goals_against ?? 0} vs{' '}
                      {f.away_stats.goals_for ?? 0}/{f.away_stats.goals_against ?? 0}
                    </div>
                    <div className="mt-1 text-slate-400">
                      Elo: {f.home_stats.elo_rating ?? 1500} / {f.away_stats.elo_rating ?? 1500}
                    </div>
                  </td>

                  <td className="p-3.5 font-mono text-[11px]">
                    {mp ? (
                      <div>
                        <div className="text-cyan-300">
                          1: {(mp.p_home_win * 100).toFixed(0)}% | X: {(mp.p_draw * 100).toFixed(0)}% | 2:{' '}
                          {(mp.p_away_win * 100).toFixed(0)}%
                        </div>
                        {f.sport === 'FOOTBALL' && (
                          <div className="mt-0.5 text-slate-400">
                            O2.5: {(mp.p_over_25 * 100).toFixed(0)}% • xG: {mp.expected_total_score}
                          </div>
                        )}
                      </div>
                    ) : (
                      <span className="text-slate-500">Pendente</span>
                    )}
                  </td>

                  <td className="p-3.5 font-mono text-[11px]">
                    {homeOdd ? (
                      <div className="space-x-1.5 text-amber-300">
                        <span>1: {homeOdd.toFixed(2)}</span>
                        {drawOdd && <span>X: {drawOdd.toFixed(2)}</span>}
                        {awayOdd && <span>2: {awayOdd.toFixed(2)}</span>}
                      </div>
                    ) : (
                      <span className="text-slate-500">Sem feed público</span>
                    )}
                    <div className="mt-0.5 text-[10px] text-slate-500">{f.provenance.quality_status}</div>
                  </td>

                  <td className="p-3.5">
                    {isValue ? (
                      <span className="inline-block rounded-lg border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-1 text-[11px] font-bold text-emerald-300">
                        +EV {((f.prediction_summary?.best_ev || 0) * 100).toFixed(1)}% •{' '}
                        {f.prediction_summary?.best_opportunity?.selection}
                      </span>
                    ) : (
                      <span className="inline-block rounded-lg bg-slate-800/80 px-2.5 py-1 text-[11px] text-slate-400">
                        NO BET / NEUTRO
                      </span>
                    )}
                  </td>

                  <td className="p-3.5 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        onClick={() => onSelectMatch(f.match_id)}
                        className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs font-semibold text-cyan-300 hover:bg-slate-700"
                      >
                        <Eye className="h-3.5 w-3.5" /> Relatório IA
                      </button>
                      {f.bookmaker_target_url && (
                        <a
                          href={f.bookmaker_target_url}
                          target="_blank"
                          rel="noreferrer"
                          title="Abrir Betway Moçambique"
                          className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-1.5 text-emerald-300 hover:bg-emerald-500/20"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
            {!loading && fixtures.length === 0 && (
              <tr>
                <td colSpan={8} className="py-12 text-center text-slate-500">
                  Nenhum jogo encontrado para os filtros selecionados.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
