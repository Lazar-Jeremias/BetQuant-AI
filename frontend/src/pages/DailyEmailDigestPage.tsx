import React, { useMemo, useState } from 'react';
import { Check, Copy, ExternalLink, Mail, Sparkles } from 'lucide-react';
import type {
  CrossedMultiTicket,
  GeminiBackgroundDigest,
  StudiedPick,
} from '../services/onlineIntelligenceEngine';

interface Props {
  top5: StudiedPick[];
  top10: StudiedPick[];
  target1000Tickets: CrossedMultiTicket[];
  safeTickets: CrossedMultiTicket[];
  geminiDigest: GeminiBackgroundDigest | null;
}

const RECIPIENT = 'lazar.muchanga@gmail.com';

export const DailyEmailDigestPage: React.FC<Props> = ({
  top5,
  top10,
  target1000Tickets,
  safeTickets,
  geminiDigest,
}) => {
  const [copied, setCopied] = useState(false);

  const plainEmailBody = useMemo(() => {
    const nowStr = new Date().toLocaleString('pt-PT');
    const lines: string[] = [
      `BETQUANT AI — LISTA DE APOSTAS ESTUDADAS (BETWAY MOÇAMBIQUE)`,
      `Gerado em: ${nowStr} | Destinatário: ${RECIPIENT}`,
      `Orçamento Disciplinado: Simulação 20 MT por bilhete múltiplo (Teto Máximo 200 MT) -> Alvo > 1.000 MT`,
      `====================================================================`,
      ``,
      `1) TOP 5 PALPITES MAIS PROVÁVEIS DO DIA (MAIOR PROBABILIDADE):`,
    ];

    top5.forEach((p) => {
      lines.push(
        `  #${p.rank} [${p.competition}] ${p.homeTeam} vs ${p.awayTeam}`,
        `     -> APOSTAR EM: ${p.betOnLabel} | Probabilidade: ${p.probabilityPct}% | Odd Betway: ${p.decimalOdds.toFixed(2)}`,
        `     -> Resumo: ${p.analysisSummary}`,
        `     -> Link Betway: ${p.deeplinkUrl}`
      );
    });

    lines.push(``, `2) TOP 10 COMPLETO ESTUDADO:`);
    top10.slice(5, 10).forEach((p) => {
      lines.push(
        `  #${p.rank} [${p.competition}] ${p.homeTeam} vs ${p.awayTeam} -> ${p.betOnLabel} (${p.probabilityPct}% @ ${p.decimalOdds.toFixed(2)})`
      );
    });

    lines.push(
      ``,
      `3) BILHETES MÚLTIPLOS CRUZADOS: APOSTAR 20 MT PARA GANHAR ACIMA DE 1.000 MT:`,
      `   (Podes jogar até 8 bilhetes x 20 MT = 160 MT total, respeitando o teu máximo de 200 MT)`
    );

    target1000Tickets.forEach((tk, idx) => {
      lines.push(
        ``,
        `  [MÚLTIPLA #${idx + 1}] ${tk.title}`,
        `  Odd Combinada: ${tk.combinedOdds.toFixed(2)}x | Aposta: 20 MT -> RETORNO POTENCIAL: ${tk.expectedPayoutAt20Mt.toLocaleString()} MT`,
        `  Nota: ${tk.analysisNote}`
      );
      tk.legs.forEach((lg, lIdx) => {
        lines.push(
          `    ${lIdx + 1}. ${lg.homeTeam} vs ${lg.awayTeam} -> ${lg.betOnLabel} (${lg.probabilityPct}% @ ${lg.decimalOdds.toFixed(2)})`
        );
      });
    });

    lines.push(``, `4) BILHETES CURTOS CRUZADOS DE ALTA PROBABILIDADE (TOP 5 PROTEGIDOS):`);
    safeTickets.forEach((tk) => {
      lines.push(
        `  - ${tk.title} | Odd ${tk.combinedOdds.toFixed(2)}x | 50 MT -> ${Math.round(
          50 * tk.combinedOdds
        )} MT: ` + tk.legs.map((l) => `${l.betOnLabel} (@${l.decimalOdds})`).join(' + ')
      );
    });

    return lines.join('\n');
  }, [top5, top10, target1000Tickets, safeTickets]);
  const handleCopy = async () => {
    await navigator.clipboard.writeText(plainEmailBody);
    setCopied(true);
    setTimeout(() => setCopied(false), 3000);
  };

  const gmailComposeUrl = useMemo(() => {
    const subject = `BetQuant AI — Lista de Apostas Betway MZ (${new Date().toLocaleDateString('pt-PT')})`;
    // Trim body slightly for URL length limits while keeping Top 5 + top multi-tickets
    const previewBody = plainEmailBody.slice(0, 1800) + '\n\n[Lista completa no painel BetQuant AI]';
    return `https://mail.google.com/mail/?view=cm&fs=1&to=${encodeURIComponent(
      RECIPIENT
    )}&su=${encodeURIComponent(subject)}&body=${encodeURIComponent(previewBody)}`;
  }, [plainEmailBody]);

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-emerald-500/35 bg-gradient-to-r from-[#091c16] to-[#0d1323] p-5">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 text-xs font-extrabold uppercase tracking-wider text-emerald-400">
              <Mail className="h-4 w-4" /> Automação Diária 3x ao Dia (08:00 • 13:00 • 18:00 Maputo)
            </div>
            <h1 className="mt-1 text-xl font-black text-white">
              Relatório de Apostas por Email — {RECIPIENT}
            </h1>
            <p className="mt-1 text-xs text-slate-300">
              Executado pelo agente <strong>Gemini do Antigravity</strong> em background 3 vezes por dia: resume quem ganha, qual a probabilidade, cruza os bilhetes seguros e simula as múltiplas de <strong>20 MT para ganhar acima de 1.000 MT</strong>.
            </p>
          </div>

          <div className="flex flex-wrap gap-2.5">
            <button
              onClick={handleCopy}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 bg-slate-900 px-4 py-2.5 text-xs font-bold text-white hover:bg-slate-800"
            >
              {copied ? <Check className="h-4 w-4 text-emerald-400" /> : <Copy className="h-4 w-4" />}
              {copied ? 'Lista Copiada!' : 'Copiar Relatório Completo'}
            </button>

            <a
              href={gmailComposeUrl}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#00a826] px-4 py-2.5 text-xs font-extrabold text-white hover:bg-[#00c42d]"
            >
              Enviar Agora no Gmail <ExternalLink className="h-3.5 w-3.5" />
            </a>
          </div>
        </div>

        {geminiDigest && (
          <div className="mt-4 rounded-xl border border-cyan-500/30 bg-cyan-500/10 p-3 text-xs text-cyan-200">
            <div className="flex items-center gap-1.5 font-bold text-cyan-300">
              <Sparkles className="h-4 w-4" /> Último Digest Gerado pelo Background Antigravity ({geminiDigest.model_used}):
            </div>
            <p className="mt-1 text-slate-200">{geminiDigest.executive_summary}</p>
            <div className="mt-1 font-mono text-[11px] text-slate-400">
              Edição: {geminiDigest.edition_label} • Gerado em:{' '}
              {new Date(geminiDigest.generated_at).toLocaleString()} • Estado Email:{' '}
              {geminiDigest.email_sent_status}
            </div>
          </div>
        )}
      </div>

      {/* Formatted Ready-to-Send Email Digest Preview */}
      <div className="rounded-2xl border border-slate-800 bg-[#0d1323] p-5">
        <div className="mb-3 flex items-center justify-between border-b border-slate-800 pb-3">
          <div className="text-xs text-slate-400">
            <strong>Para:</strong> <span className="text-white">{RECIPIENT}</span> •{' '}
            <strong>Assunto:</strong>{' '}
            <span className="text-emerald-300">
              BetQuant AI — Lista de Apostas Betway MZ (Top 5, Top 10 & Múltiplas 20 MT → +1.000 MT)
            </span>
          </div>
        </div>
        <pre className="max-h-[65vh] overflow-y-auto whitespace-pre-wrap rounded-xl bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-200">
          {plainEmailBody}
        </pre>
      </div>

      {/* Calendário completo: todos os jogos do dia por campeonato, por hora */}
      {geminiDigest?.daily_schedule && geminiDigest.daily_schedule.length > 0 && (
        <div className="rounded-2xl border border-amber-500/30 bg-[#0d1323] p-5">
          <h2 className="text-sm font-black text-amber-300">
            Calendário Completo {geminiDigest.schedule_date} — {geminiDigest.schedule_total_matches} jogos
          </h2>
          <p className="mb-3 text-[11px] text-slate-400">
            Por país/campeonato (sem misturar), ordenado por hora (Maputo). “—” = mercado não oferecido.
          </p>
          <div className="space-y-4">
            {geminiDigest.daily_schedule.map((g) => (
              <div key={`${g.country}|${g.competition}`}>
                <div className="rounded-t-lg bg-slate-800 px-3 py-1.5 text-xs font-bold text-sky-300">
                  {g.country} • {g.competition} <span className="text-slate-400">({g.matchCount})</span>
                </div>
                <table className="w-full text-left text-[11px] text-slate-200">
                  <thead className="text-slate-500">
                    <tr>
                      <th className="px-2 py-1">Hora</th>
                      <th className="px-2 py-1">Jogo</th>
                      {['1', 'X', '2', '1X', 'X2', 'Ambas Sim'].map((h) => (
                        <th key={h} className="px-2 py-1">{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {g.matches.map((m) => (
                      <tr key={m.matchId} className="border-b border-slate-800">
                        <td className="px-2 py-1 font-mono">{m.kickoffLocal.slice(11)}</td>
                        <td className="px-2 py-1">
                          {m.homeTeam} vs {m.awayTeam}
                          {m.isLive && (
                            <span className="ml-2 font-bold text-red-400">
                              AO VIVO {m.liveScore} {m.liveState}
                            </span>
                          )}
                        </td>
                        {[m.odds.home, m.odds.draw, m.odds.away, m.odds.dc1X, m.odds.dcX2, m.odds.bttsYes].map((o, i) => (
                          <td key={i} className="px-2 py-1 font-mono">{o != null ? o.toFixed(2) : '—'}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
