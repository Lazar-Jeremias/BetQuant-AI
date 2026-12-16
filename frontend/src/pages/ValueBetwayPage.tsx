import React, { useEffect, useState } from 'react';
import { ExternalLink, PlusCircle, RefreshCw, TrendingUp } from 'lucide-react';
import { api } from '../services/apiClient';
import type { FixtureItem, ValueOpportunity } from '../types/api';

interface Props {
  onSelectMatch: (matchId: string) => void;
}

export const ValueBetwayPage: React.FC<Props> = ({ onSelectMatch }) => {
  const [opportunities, setOpportunities] = useState<ValueOpportunity[]>([]);
  const [fixtures, setFixtures] = useState<FixtureItem[]>([]);
  const [betwayUrl, setBetwayUrl] = useState('');
  const [currency, setCurrency] = useState('MZN');
  const [showAllPriced, setShowAllPriced] = useState(false);
  const [loading, setLoading] = useState(false);

  // Manual Betway MZ Odds Form
  const [selectedMatchId, setSelectedMatchId] = useState('');
  const [market, setMarket] = useState('1X2');
  const [selection, setSelection] = useState('HOME');
  const [decimalOdds, setDecimalOdds] = useState('2.15');
  const [submitMsg, setSubmitMsg] = useState('');

  const loadData = async () => {
    setLoading(true);
    try {
      const [valRes, fixRes] = await Promise.all([
        api.getValueOpportunities(showAllPriced),
        api.getFixtures({}),
      ]);
      setOpportunities(valRes.opportunities);
      setBetwayUrl(valRes.bookmaker_target_url);
      setCurrency(valRes.currency);
      const upcoming = fixRes.fixtures.filter((f) => f.status !== 'FINISHED');
      setFixtures(upcoming);
      if (!selectedMatchId && upcoming.length > 0) {
        setSelectedMatchId(upcoming[0].match_id);
      }
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [showAllPriced]);

  const handleManualOdds = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedMatchId) return;
    setSubmitMsg('A recalcular 12 agentes...');
    try {
      const res = await api.submitManualOdds({
        match_id: selectedMatchId,
        market,
        selection,
        decimal_odds: parseFloat(decimalOdds),
        bookmaker: 'Betway Mozambique',
      });
      setSubmitMsg(`Recalculado: ${res.headline}`);
      await loadData();
    } catch (err) {
      setSubmitMsg(`Erro: ${String(err)}`);
    }
  };

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-white">
            Value Opportunities & Betway Moçambique Monitor
          </h1>
          <p className="text-xs text-slate-400">
            Comparação matemática entre probabilidades calibradas, probabilidades implícitas sem margem e cotações Betway Moçambique.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => setShowAllPriced(!showAllPriced)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3.5 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-800"
          >
            {showAllPriced ? 'Mostrar Apenas +EV' : 'Mostrar Todos os Mercados Cotados'}
          </button>
          {betwayUrl && (
            <a
              href={betwayUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-500"
            >
              Abrir Betway Moçambique <ExternalLink className="h-3.5 w-3.5" />
            </a>
          )}
        </div>
      </div>

      {/* Manual Betway Mozambique Odds Entry Widget */}
      <form
        onSubmit={handleManualOdds}
        className="rounded-2xl border border-cyan-500/30 bg-[#0d1528] p-5"
      >
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-cyan-400">
          <PlusCircle className="h-4 w-4" /> Inserir / Comparar Cotação Manual da Betway Moçambique
        </div>
        <p className="mt-1 text-xs text-slate-400">
          Sem armazenar palavras-passe nem contornar proteções do site: insira a odd observada na Betway MZ para reexecutar instantaneamente os 12 agentes e o cálculo Fractional Kelly.
        </p>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <select
            value={selectedMatchId}
            onChange={(e) => setSelectedMatchId(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white lg:col-span-2"
          >
            {fixtures.map((f) => (
              <option key={f.match_id} value={f.match_id}>
                {f.competition}: {f.home_team} vs {f.away_team}
              </option>
            ))}
          </select>

          <select
            value={market}
            onChange={(e) => {
              const m = e.target.value;
              setMarket(m);
              if (m === '1X2') setSelection('HOME');
              if (m === 'OVER_UNDER_2.5') setSelection('OVER_2.5');
              if (m === 'BTTS') setSelection('BTTS_YES');
            }}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            <option value="1X2">1X2 (Resultado Final)</option>
            <option value="MONEYLINE">Moneyline (2-Vias)</option>
            <option value="OVER_UNDER_2.5">Over/Under 2.5 Golos</option>
            <option value="OVER_UNDER_1.5">Over/Under 1.5 Golos</option>
            <option value="OVER_UNDER_3.5">Over/Under 3.5 Golos</option>
            <option value="BTTS">Ambas Marcam (BTTS)</option>
          </select>

          <select
            value={selection}
            onChange={(e) => setSelection(e.target.value)}
            className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-white"
          >
            <option value="HOME">HOME (Casa)</option>
            <option value="DRAW">DRAW (Empate)</option>
            <option value="AWAY">AWAY (Visitante)</option>
            <option value="OVER_2.5">OVER 2.5</option>
            <option value="UNDER_2.5">UNDER 2.5</option>
            <option value="OVER_1.5">OVER 1.5</option>
            <option value="UNDER_1.5">UNDER 1.5</option>
            <option value="OVER_3.5">OVER 3.5</option>
            <option value="UNDER_3.5">UNDER 3.5</option>
            <option value="BTTS_YES">BTTS SIM</option>
            <option value="BTTS_NO">BTTS NÃO</option>
          </select>

          <div className="flex gap-2">
            <input
              type="number"
              step="0.01"
              min="1.02"
              max="100"
              value={decimalOdds}
              onChange={(e) => setDecimalOdds(e.target.value)}
              className="w-24 rounded-xl border border-slate-700 bg-slate-900 px-3 py-2 font-mono text-xs text-amber-300"
            />
            <button
              type="submit"
              className="flex-1 rounded-xl bg-cyan-600 px-3 py-2 text-xs font-semibold text-white hover:bg-cyan-500"
            >
              Avaliar EV
            </button>
          </div>
        </div>
        {submitMsg && <div className="mt-2 text-xs font-medium text-emerald-400">{submitMsg}</div>}
      </form>

      {/* Value Opportunities Table */}
      <div className="overflow-x-auto rounded-2xl border border-slate-800 bg-[#0d1323]">
        <div className="flex items-center justify-between border-b border-slate-800 px-5 py-3.5">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <TrendingUp className="h-4 w-4 text-emerald-400" /> Oportunidades Identificadas ({opportunities.length})
          </div>
          <button
            onClick={loadData}
            className="inline-flex items-center gap-1 text-xs text-slate-400 hover:text-white"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} /> Atualizar
          </button>
        </div>

        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-800 bg-slate-900/80 text-[11px] uppercase text-slate-400">
            <tr>
              <th className="p-3.5">Jogo & Competição</th>
              <th className="p-3.5">Mercado / Seleção</th>
              <th className="p-3.5">Fonte / Casa</th>
              <th className="p-3.5">Odd Atual (Abertura)</th>
              <th className="p-3.5">Prob. Implícita</th>
              <th className="p-3.5">Prob. Modelo</th>
              <th className="p-3.5">Expected Value</th>
              <th className="p-3.5">Stake Kelly ({currency})</th>
              <th className="p-3.5 text-right">Ação Humana</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800/70">
            {opportunities.map((op, i) => (
              <tr key={`${op.match_id}-${op.market}-${op.selection}-${i}`} className="hover:bg-slate-800/35">
                <td className="p-3.5">
                  <button
                    onClick={() => onSelectMatch(op.match_id)}
                    className="text-left font-bold text-white hover:text-cyan-300"
                  >
                    {op.home_team} vs {op.away_team}
                  </button>
                  <div className="text-[11px] text-slate-400">{op.competition}</div>
                </td>
                <td className="p-3.5">
                  <span className="font-semibold text-cyan-300">{op.market}</span>
                  <div className="font-bold text-white">{op.selection}</div>
                </td>
                <td className="p-3.5 text-slate-300">
                  <div>{op.bookmaker}</div>
                  <div className="text-[10px] text-slate-500">{op.notes}</div>
                </td>
                <td className="p-3.5 font-mono">
                  <span className="text-sm font-bold text-amber-300">{op.decimal_odds.toFixed(2)}</span>
                  {op.open_decimal_odds && (
                    <span className="ml-1.5 text-[11px] text-slate-400">
                      (Open {op.open_decimal_odds.toFixed(2)})
                    </span>
                  )}
                </td>
                <td className="p-3.5 font-mono text-slate-300">
                  {(op.implied_probability * 100).toFixed(1)}%
                </td>
                <td className="p-3.5 font-mono font-bold text-cyan-300">
                  {(op.model_probability * 100).toFixed(1)}%
                </td>
                <td className="p-3.5 font-mono">
                  <span
                    className={`rounded-md px-2 py-1 font-bold ${
                      op.expected_value > 0
                        ? 'bg-emerald-500/15 text-emerald-400'
                        : 'bg-rose-500/15 text-rose-400'
                    }`}
                  >
                    {op.expected_value >= 0 ? '+' : ''}
                    {(op.expected_value * 100).toFixed(2)}%
                  </span>
                </td>
                <td className="p-3.5 font-mono text-slate-200">
                  {op.recommended_stake_amount > 0 ? (
                    <div>
                      <span className="font-bold text-emerald-300">
                        {op.recommended_stake_amount.toLocaleString()} {currency}
                      </span>
                      <div className="text-[10px] text-slate-400">
                        {(op.recommended_stake_pct * 100).toFixed(2)}% • Risco {op.risk_level}
                      </div>
                    </div>
                  ) : (
                    <span className="text-slate-500">0 {currency}</span>
                  )}
                </td>
                <td className="p-3.5 text-right">
                  <a
                    href={op.betway_review_url || betwayUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                  >
                    Rever na Betway <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                </td>
              </tr>
            ))}
            {!loading && opportunities.length === 0 && (
              <tr>
                <td colSpan={9} className="py-12 text-center text-slate-400">
                  Nenhuma oportunidade acima do limiar mínimo de +EV neste instante. Pode clicar em "Mostrar Todos os Mercados Cotados" ou inserir cotações da Betway MZ acima.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};
