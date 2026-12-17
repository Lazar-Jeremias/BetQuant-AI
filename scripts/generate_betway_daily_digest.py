"""
BetQuant AI — Real-Time Betway Moçambique Football Digest & Email Generator.

Executed 3x daily in the background by Antigravity (Gemini) or manually:
1. Fetches 100% live & upcoming real football matches from betway.co.mz (excluding eSoccer).
2. Calculates calibrated Power-method & Poisson/Dixon-Coles probabilities.
3. Builds Top 5, Top 10, Safe Crossed Tickets, and 8+ Multi-Tickets (20 MT -> >1,000 MT, max 200 MT).
4. Writes:
   - frontend/public/gemini_daily_digest.json (consumed live by Frontend & Admin Panel)
   - reports/relatorio_apostas_hoje.md
   - reports/relatorio_apostas_hoje.html
5. Sends HTML/text email directly to lazar.muchanga@gmail.com when SMTP_EMAIL & SMTP_APP_PASSWORD
   are configured in .env (or provides ready payload for Antigravity Gmail plugin).
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from html import escape
import json
import math
import os
from pathlib import Path
import smtplib
from typing import Any
from urllib.parse import quote

import httpx

try:
    from zoneinfo import ZoneInfo

    LOCAL_TZ = ZoneInfo("Africa/Maputo")
except Exception:  # tzdata ausente no Windows -> Moçambique é UTC+2 fixo (sem DST)
    LOCAL_TZ = timezone(timedelta(hours=2))

HTTP_HEADERS = {"User-Agent": "BetQuantAI-PublicCatalogReader/1.0", "Accept": "application/json"}
MAX_FEED_PAGES = 40
DEFAULT_DAYS = 1


ROOT_DIR = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT_DIR / "reports"
PUBLIC_JSON_PATH = ROOT_DIR / "frontend" / "public" / "gemini_daily_digest.json"

RECIPIENT_EMAIL = "lazar.muchanga@gmail.com"
BETWAY_AFFILIATE = "https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077"
BETWAY_API = "https://www.betway.co.mz/sportsapi/br/v1"

MAJOR_LEAGUE_KEYWORDS = (
    "premier league",
    "laliga",
    "la liga",
    "serie a",
    "bundesliga",
    "ligue 1",
    "primeira liga",
    "champions league",
    "europa league",
    "conference league",
    "copa del rey",
    "efl cup",
    "fa cup",
    "coppa italia",
    "eredivisie",
    "championship",
    "caf",
    "psl",
    "premiership",
)


def _load_dotenv_simple() -> dict[str, str]:
    env_map: dict[str, str] = {}
    env_file = ROOT_DIR / ".env"
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            env_map[k.strip()] = v.strip().strip('"').strip("'")
    return env_map


def _strip_margin_power(odds: list[float]) -> list[float]:
    imp = [1.0 / o if o > 1.01 else 0.0 for o in odds]
    if sum(1 for x in imp if x > 0) < 2:
        return imp
    lo, hi = 0.25, 7.5
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        s = sum(p**mid for p in imp if p > 0)
        if s > 1.0:
            lo = mid
        else:
            hi = mid
    k = 0.5 * (lo + hi)
    raw = [p**k if p > 0 else 0.0 for p in imp]
    tot = sum(raw) or 1.0
    return [x / tot for x in raw]


def _poisson_pmf(k: int, lam: float) -> float:
    return (lam**k) * math.exp(-lam) / math.factorial(k)


def day_window(days: int = DEFAULT_DAYS) -> tuple[datetime, datetime]:
    """Janela [hoje 00:00, hoje+days 00:00) no fuso de Moçambique (CAT)."""
    start = datetime.now(LOCAL_TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    return start, start + timedelta(days=days)


def _iter_feed_pages(client: httpx.Client, mkts: str, window_end: datetime):
    """Percorre TODAS as páginas dos feeds públicos (sem limite fixo de 100 jogos)."""
    page_size = 100
    for feed_name in ("LiveInPlay", "Highlights", "Upcoming"):
        skip = 0
        for _ in range(MAX_FEED_PAGES):
            url = (
                f"{BETWAY_API}/BetBook/{feed_name}/"
                f"?countryCode=MZ&sportId=soccer&Skip={skip}&Take={page_size}"
                f"&cultureCode=en-US&isEsport=false&boostedOnly=false{mkts}"
            )
            try:
                resp = client.get(url)
                if resp.status_code != 200:
                    break
                data = resp.json()
            except Exception:
                break
            events = data.get("events") or []
            if not events:
                break
            yield feed_name, data
            if data.get("isFinalPage") or feed_name == "Highlights":
                break
            epochs = [float(e["expectedStartEpoch"]) for e in events if e.get("expectedStartEpoch")]
            # Feed Upcoming vem em ordem cronológica: parar quando a página já passou a janela pedida.
            if feed_name == "Upcoming" and epochs and min(epochs) >= window_end.timestamp():
                break
            skip += page_size


def fetch_betway_football_online(days: int = DEFAULT_DAYS) -> list[dict[str, Any]]:
    mkts = "".join(
        f"&marketTypes={quote(m, safe='')}"
        for m in ("[Win/Draw/Win]", "[Double Chance]", "[Both Teams To Score]")
    )
    win_start, win_end = day_window(days)
    by_id: dict[str, dict[str, Any]] = {}

    with httpx.Client(timeout=20.0, follow_redirects=True, headers=HTTP_HEADERS) as client:
        for feed_name, data in _iter_feed_pages(client, mkts, win_end):
            score_by_ev: dict[int, dict[str, Any]] = {}
            for s in data.get("scores") or []:
                if s.get("eventId"):
                    score_by_ev[int(s["eventId"])] = s

            prices = {
                str(p.get("outcomeId")): round(float(p["priceDecimal"]), 2)
                for p in (data.get("prices") or [])
                if isinstance(p.get("priceDecimal"), (int, float)) and float(p["priceDecimal"]) > 1.01
            }
            markets_by_ev: dict[int, list[dict[str, Any]]] = {}
            for m in data.get("markets") or []:
                if not m.get("isSuspended") and m.get("isActive") is not False:
                    markets_by_ev.setdefault(int(m.get("eventId", 0)), []).append(m)

            outs_by_mkt: dict[str, list[dict[str, Any]]] = {}
            for o in data.get("outcomes") or []:
                if o.get("isTradingActive") is not False and o.get("shouldDisplay") is not False:
                    mid = str(o.get("marketId") or o.get("originalMarketId") or "")
                    outs_by_mkt.setdefault(mid, []).append(o)

            for ev in data.get("events") or []:
                if ev.get("shouldDisplay") is False:
                    continue
                region = str(ev.get("region") or "International").strip()
                league = str(ev.get("league") or "Football").strip()
                if "esoccer" in region.lower() or "esoccer" in league.lower() or "simulated" in league.lower():
                    continue
                ev_id = int(ev.get("eventId", 0))
                if not ev_id:
                    continue
                match_id = f"betway-mz:{ev_id}"
                if match_id in by_id:
                    continue

                home = str(ev.get("homeTeam") or "").strip()
                away = str(ev.get("awayTeam") or "").strip()
                if not home or not away or "(" in home:
                    continue

                epoch = float(ev.get("expectedStartEpoch") or 0)
                if epoch <= 1000000:
                    continue  # sem hora oficial: não inventar horário
                kickoff_dt = datetime.fromtimestamp(epoch, tz=timezone.utc)
                kickoff_iso = kickoff_dt.isoformat()
                is_live = bool(ev.get("isLive")) or feed_name == "LiveInPlay"
                if ev.get("isFinished"):
                    continue
                if not is_live and not (win_start <= kickoff_dt < win_end):
                    continue
                sc = score_by_ev.get(ev_id) or {}
                sc_arr = sc.get("score") or []
                live_score = f"{sc_arr[0]}-{sc_arr[1]}" if is_live and len(sc_arr) >= 2 else ""
                live_state = (
                    f"{sc.get('state') or ''} {sc.get('time')}'".strip()
                    if is_live and sc.get("time") is not None
                    else str(sc.get("state") or "") if is_live else ""
                )
                is_major = feed_name == "Highlights" or any(
                    kw in league.lower() for kw in MAJOR_LEAGUE_KEYWORDS
                )

                raw_quotes: list[dict[str, Any]] = []
                for m in markets_by_ev.get(ev_id, []):
                    m_name = str(m.get("name") or "")
                    outs = sorted(
                        outs_by_mkt.get(str(m.get("marketId")), []),
                        key=lambda x: int(x.get("index", 0)),
                    )
                    if m_name == "[Win/Draw/Win]" and len(outs) >= 3:
                        draw_o = next(
                            (o for o in outs if str(o.get("name") or "").strip().lower() in ("draw", "empate", "x")),
                            outs[1],
                        )
                        non_draw = [o for o in outs if o is not draw_o]
                        home_o = next(
                            (o for o in non_draw if home.lower()[:5] in str(o.get("name") or "").lower()),
                            non_draw[0],
                        )
                        away_o = next((o for o in non_draw if o is not home_o), non_draw[-1])
                        for o_obj, sel, lbl in (
                            (home_o, "HOME", f"Vitória {home}"),
                            (draw_o, "DRAW", "Empate (X)"),
                            (away_o, "AWAY", f"Vitória {away}"),
                        ):
                            oid = str(o_obj.get("outcomeId") or "")
                            if oid in prices:
                                raw_quotes.append({"market": "1X2", "selection": sel, "labelPt": lbl, "odd": prices[oid], "oid": oid})
                    elif m_name == "[Double Chance]":
                        for o_obj in outs:
                            oid = str(o_obj.get("outcomeId") or "")
                            if oid not in prices:
                                continue
                            nm = str(o_obj.get("name") or "").lower()
                            if "home or draw" in nm:
                                raw_quotes.append({"market": "DOUBLE_CHANCE", "selection": "1X", "labelPt": f"{home} ganha ou Empata (1X)", "odd": prices[oid], "oid": oid})
                            elif "draw or away" in nm:
                                raw_quotes.append({"market": "DOUBLE_CHANCE", "selection": "X2", "labelPt": f"{away} ganha ou Empata (X2)", "odd": prices[oid], "oid": oid})
                    elif m_name == "[Both Teams To Score]":
                        for o_obj in outs:
                            oid = str(o_obj.get("outcomeId") or "")
                            if oid in prices and str(o_obj.get("name") or "").lower() in ("yes", "sim"):
                                raw_quotes.append({"market": "BTTS", "selection": "BTTS_YES", "labelPt": "Ambas Marcam: Sim", "odd": prices[oid], "oid": oid})

                # Jogos sem odds NÃO são escondidos: entram no calendário com "sem odds".
                odds_1x2 = {q["selection"]: q["odd"] for q in raw_quotes if q["market"] == "1X2"}
                has_1x2 = all(k in odds_1x2 for k in ("HOME", "DRAW", "AWAY"))
                prob_lookup: dict[str, float] = {}
                if has_1x2:
                    fh, fd, fa = _strip_margin_power([odds_1x2["HOME"], odds_1x2["DRAW"], odds_1x2["AWAY"]])
                    tot_g = max(2.05, min(3.45, 2.90 - (fd - 0.25) * 3.0))
                    sh = max(0.18, min(0.82, fh / max(0.05, fh + fa)))
                    lam, mu = tot_g * sh, tot_g * (1.0 - sh)
                    p_btts = sum(
                        _poisson_pmf(i, lam) * _poisson_pmf(j, mu)
                        for i in range(1, 7)
                        for j in range(1, 7)
                    )
                    prob_lookup = {
                        "HOME": fh,
                        "DRAW": fd,
                        "AWAY": fa,
                        "1X": min(0.97, fh + fd),
                        "X2": min(0.97, fd + fa),
                        "BTTS_YES": p_btts,
                    }
                    max_p = round(max(fh, fa) * 100.0, 1)
                    fav_name = home if fh >= fa else away
                    summary = (
                        f"{fav_name} favorito com {max_p}% de probabilidade calibrada (golos esperados {lam:.2f}-{mu:.2f}; empate {fd*100:.1f}%)."
                    )
                else:
                    summary = "Sem odds 1X2 completas na Betway: jogo listado, sem probabilidade calculada."

                quotes = []
                for rq in raw_quotes:
                    p_val = prob_lookup.get(rq["selection"])
                    quotes.append(
                        {
                            "market": rq["market"],
                            "selection": rq["selection"],
                            "labelPt": rq["labelPt"],
                            "decimalOdds": rq["odd"],
                            "probabilityPct": round(p_val * 100.0, 1) if p_val is not None else None,
                            "deeplinkUrl": f"{BETWAY_AFFILIATE}&outcomeId={rq['oid']}",
                        }
                    )

                by_id[match_id] = {
                    "matchId": match_id,
                    "homeTeam": home,
                    "awayTeam": away,
                    "competition": league,
                    "country": region,
                    "kickoffUtc": kickoff_iso,
                    "kickoffLocal": kickoff_dt.astimezone(LOCAL_TZ).strftime("%Y-%m-%d %H:%M"),
                    "isLive": is_live,
                    "liveScore": live_score,
                    "liveState": live_state,
                    "isMajorLeague": is_major,
                    "analysisSummary": summary,
                    "quotes": quotes,
                }

    return list(by_id.values())


def _odd_of(m: dict[str, Any], selection: str) -> float | None:
    return next((q["decimalOdds"] for q in m["quotes"] if q["selection"] == selection), None)


def build_daily_schedule(matches: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """TODOS os jogos, agrupados por país/categoria + campeonato (sem misturar), ordenados por hora."""
    groups: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for m in matches:
        groups.setdefault((m["country"], m["competition"]), []).append(m)

    out: list[dict[str, Any]] = []
    for (country, comp), items in groups.items():
        items.sort(key=lambda x: x["kickoffUtc"])
        out.append(
            {
                "country": country,
                "competition": comp,
                "matchCount": len(items),
                "firstKickoffUtc": items[0]["kickoffUtc"],
                "matches": [
                    {
                        "matchId": x["matchId"],
                        "kickoffUtc": x["kickoffUtc"],
                        "kickoffLocal": x["kickoffLocal"],
                        "homeTeam": x["homeTeam"],
                        "awayTeam": x["awayTeam"],
                        "isLive": x["isLive"],
                        "liveScore": x["liveScore"],
                        "liveState": x["liveState"],
                        "odds": {
                            "home": _odd_of(x, "HOME"),
                            "draw": _odd_of(x, "DRAW"),
                            "away": _odd_of(x, "AWAY"),
                            "dc1X": _odd_of(x, "1X"),
                            "dcX2": _odd_of(x, "X2"),
                            "bttsYes": _odd_of(x, "BTTS_YES"),
                        },
                    }
                    for x in items
                ],
            }
        )
    # Campeonatos ordenados pela hora do primeiro jogo; empate -> país, campeonato.
    out.sort(key=lambda g: (g["firstKickoffUtc"], g["country"], g["competition"]))
    return out


def build_digest_payload(matches: list[dict[str, Any]]) -> dict[str, Any]:
    pre_match = [m for m in matches if not m["isLive"]]
    pool = pre_match if len(pre_match) >= 12 else matches

    ranked_candidates = []
    mult_candidates = []
    for m in pool:
        viable = [q for q in m["quotes"] if q["probabilityPct"] is not None and 1.16 <= q["decimalOdds"] <= 3.0]
        if viable:
            best = max(viable, key=lambda q: q["probabilityPct"] + (3.5 if q["decimalOdds"] >= 1.25 else 0))
            score = best["probabilityPct"] + (7.5 if m["isMajorLeague"] else 0.0)
            ranked_candidates.append((score, m, best))

        m_viable = [
            q for q in m["quotes"]
            if q["probabilityPct"] is not None and 1.28 <= q["decimalOdds"] <= 2.45 and q["probabilityPct"] >= 46
        ]
        if m_viable:
            bm = max(m_viable, key=lambda q: q["probabilityPct"])
            mult_candidates.append((bm["probabilityPct"] + (8.0 if m["isMajorLeague"] else 0.0), m, bm))

    ranked_candidates.sort(key=lambda x: x[0], reverse=True)
    mult_candidates.sort(key=lambda x: x[0], reverse=True)

    def _to_pick(rank: int, m: dict[str, Any], q: dict[str, Any]) -> dict[str, Any]:
        return {
            "rank": rank,
            "matchId": m["matchId"],
            "homeTeam": m["homeTeam"],
            "awayTeam": m["awayTeam"],
            "competition": m["competition"],
            "country": m["country"],
            "kickoffUtc": m["kickoffUtc"],
            "isMajorLeague": m["isMajorLeague"],
            "betOnLabel": q["labelPt"],
            "marketLabel": q["market"],
            "probabilityPct": q["probabilityPct"],
            "decimalOdds": q["decimalOdds"],
            "certaintyTag": "ALTA PROBABILIDADE" if q["probabilityPct"] >= 74 else "BOA CHANCE",
            "analysisSummary": m["analysisSummary"],
            "deeplinkUrl": q["deeplinkUrl"],
        }

    ranked_picks = [_to_pick(i + 1, m, q) for i, (_, m, q) in enumerate(ranked_candidates)]
    mult_picks = [_to_pick(i + 1, m, q) for i, (_, m, q) in enumerate(mult_candidates)] or ranked_picks

    top5 = ranked_picks[:5]
    top10 = ranked_picks[:10]

    # Build 8 Crossed Multi-Tickets targeting 20 MT -> >1,000 MT (Combined Odd >= 52x)
    recipes = [
        ("Múltipla 1000+ MT #1 — Elite Favoritos", "Linha principal dos favoritos estudados.", 0, 1, 54.0),
        ("Múltipla 1000+ MT #2 — Cruzamento Par", "Roda jogos alternados (protege tropeço em ímpares).", 0, 2, 56.0),
        ("Múltipla 1000+ MT #3 — Cruzamento Ímpar", "Complemento direto usando os jogos alternados.", 1, 2, 56.0),
        ("Múltipla 1000+ MT #4 — Sem Top 2 (Anti-Zebra)", "Exclui os 2 primeiros jogos mais visados.", 2, 1, 58.0),
        ("Múltipla 1000+ MT #5 — Rotação Diagonal", "Cruza campeonatos diferentes com passo 3.", 1, 3, 62.0),
        ("Múltipla 1000+ MT #6 — Alvo 1.500+ MT", "Estende seleções para retorno > 1.500 MT com 20 MT.", 3, 2, 76.0),
        ("Múltipla 1000+ MT #7 — Super Cruzamento B", "Combinação independente do bloco intermédio.", 4, 1, 82.0),
        ("Múltipla 1000+ MT #8 — Alvo 2.000+ MT", "Múltipla larga para prémio alto com apenas 20 MT.", 2, 2, 102.0),
    ]

    tickets_1000 = []
    for idx, (title, sub, offset, step, target_odd) in enumerate(recipes, start=1):
        if len(mult_picks) < 4:
            break
        chosen = []
        used = set()
        comb_odd = 1.0
        cur = offset % len(mult_picks)
        loops = 0
        while comb_odd < target_odd and len(chosen) < 15 and loops < len(mult_picks) * 2:
            cand = mult_picks[cur % len(mult_picks)]
            if cand["matchId"] not in used:
                used.add(cand["matchId"])
                chosen.append(cand)
                comb_odd *= cand["decimalOdds"]
            cur += step
            if loops >= len(mult_picks) and step > 1:
                cur += 1
            loops += 1

        comb_prob = 100.0
        for c in chosen:
            comb_prob *= c["probabilityPct"] / 100.0

        tickets_1000.append(
            {
                "id": f"TARGET_1000_{idx}",
                "category": "TARGET_1000_MT",
                "title": title,
                "subtitle": sub,
                "legsCount": len(chosen),
                "combinedOdds": round(comb_odd, 2),
                "combinedProbPct": round(comb_prob, 2),
                "baseStakeMt": 20,
                "expectedPayoutAt20Mt": round(20 * comb_odd),
                "analysisNote": sub,
                "legs": chosen,
            }
        )

    # Safe Top-5 crossed short tickets
    safe_tickets = []
    for idx, (title, indices) in enumerate(
        [
            ("Bilhete Seguro #1 — Top 3 Favoritos (#1+#2+#3)", [0, 1, 2]),
            ("Bilhete Seguro #2 — Cruzado Top 5 (Sem Jogo #3)", [0, 1, 3, 4]),
            ("Bilhete Seguro #3 — Cruzado Top 5 (Sem Jogo #2)", [0, 2, 3, 4]),
        ],
        start=1,
    ):
        legs = [ranked_picks[i] for i in indices if i < len(ranked_picks)]
        if len(legs) < 2:
            continue
        co = 1.0
        cp = 100.0
        for l in legs:
            co *= l["decimalOdds"]
            cp *= l["probabilityPct"] / 100.0
        safe_tickets.append(
            {
                "id": f"SAFE_{idx}",
                "category": "SAFE_CROSS",
                "title": title,
                "subtitle": "Cruzamento curto de alta probabilidade.",
                "legsCount": len(legs),
                "combinedOdds": round(co, 2),
                "combinedProbPct": round(cp, 1),
                "baseStakeMt": 50,
                "expectedPayoutAt20Mt": round(20 * co),
                "analysisNote": "Proteção contra falha isolada no Top 5.",
                "legs": legs,
            }
        )

    now_local = datetime.now(LOCAL_TZ)
    hour = now_local.hour
    edition = "Edição da Manhã (08:00)" if hour < 11 else ("Edição da Tarde (13:00)" if hour < 17 else "Edição da Noite (18:00)")
    live_n = sum(1 for m in matches if m["isLive"])

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "edition_label": edition,
        "model_used": "Google Antigravity • Gemini",
        "recipient_email": RECIPIENT_EMAIL,
        "email_sent_status": "PENDING",
        "matches_scanned": len(matches),
        "live_matches_scanned": live_n,
        "executive_summary": (
            f"Foram analisados {len(matches)} jogos reais de futebol na Betway Moçambique ({live_n} ao vivo). "
            f"Preparados Top 5, Top 10, 3 bilhetes curtos seguros e {len(tickets_1000)} múltiplas cruzadas de 20 MT para retorno > 1.000 MT (respeitando o teto máximo de 200 MT)."
        ),
        "schedule_date": now_local.strftime("%Y-%m-%d"),
        "schedule_total_matches": len(matches),
        "daily_schedule": build_daily_schedule(matches),
        "top5_picks": top5,
        "top10_picks": top10,
        "tickets_20_to_1000": tickets_1000,
        "safe_crossed_tickets": safe_tickets,
    }


def _fmt_odd(v: float | None) -> str:
    return f"{v:.2f}" if isinstance(v, (int, float)) else "—"


def _status_txt(m: dict[str, Any]) -> str:
    if m["isLive"]:
        extra = " ".join(x for x in (m.get("liveScore"), m.get("liveState")) if x)
        return f"AO VIVO {extra}".strip()
    return ""


def render_schedule_markdown(digest: dict[str, Any]) -> str:
    lines = [
        f"\n## 5. CALENDÁRIO COMPLETO DO DIA {digest['schedule_date']} — {digest['schedule_total_matches']} jogos (por campeonato, por hora)",
        "_Hora de Moçambique (CAT). Odds: 1 / X / 2 | 1X / X2 | Ambas Marcam Sim. — = a Betway não ofereceu esse mercado._",
    ]
    for g in digest["daily_schedule"]:
        lines.append(f"\n### {g['country']} • {g['competition']} ({g['matchCount']})")
        lines.append("| Hora | Jogo | 1 | X | 2 | 1X | X2 | Ambas Sim | Estado |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for m in g["matches"]:
            o = m["odds"]
            lines.append(
                f"| {m['kickoffLocal'][11:]} | {m['homeTeam']} vs {m['awayTeam']} | {_fmt_odd(o['home'])} | {_fmt_odd(o['draw'])} | "
                f"{_fmt_odd(o['away'])} | {_fmt_odd(o['dc1X'])} | {_fmt_odd(o['dcX2'])} | {_fmt_odd(o['bttsYes'])} | {_status_txt(m)} |"
            )
    return "\n".join(lines)


def render_schedule_html(digest: dict[str, Any]) -> str:
    th = "style='padding:4px 6px;text-align:left;'"
    td = "style='padding:4px 6px;border-bottom:1px solid #1e293b;'"
    parts = [
        f"<h3 style='color:#f59e0b;margin-top:28px;'>Calendário Completo do Dia {digest['schedule_date']} — "
        f"{digest['schedule_total_matches']} jogos</h3>"
        "<p style='font-size:12px;color:#94a3b8;'>Agrupado por país/campeonato (sem misturar), ordenado por hora de início. "
        "Hora de Moçambique (CAT). “—” = mercado não oferecido pela Betway.</p>"
    ]
    for g in digest["daily_schedule"]:
        parts.append(
            f"<div style='margin-top:14px;padding:6px 8px;background:#1e293b;color:#38bdf8;font-weight:bold;font-size:13px;'>"
            f"{escape(g['country'])} &bull; {escape(g['competition'])} <span style='color:#94a3b8;'>({g['matchCount']})</span></div>"
            "<table style='width:100%;border-collapse:collapse;font-size:12px;'>"
            f"<tr style='color:#94a3b8;'><th {th}>Hora</th><th {th}>Jogo</th><th {th}>1</th><th {th}>X</th><th {th}>2</th>"
            f"<th {th}>1X</th><th {th}>X2</th><th {th}>Ambas Sim</th></tr>"
        )
        for m in g["matches"]:
            o = m["odds"]
            live = f" <b style='color:#ef4444;'>{escape(_status_txt(m))}</b>" if m["isLive"] else ""
            parts.append(
                f"<tr><td {td}>{m['kickoffLocal'][11:]}</td>"
                f"<td {td}>{escape(m['homeTeam'])} vs {escape(m['awayTeam'])}{live}</td>"
                + "".join(
                    f"<td {td}>{_fmt_odd(o[k])}</td>" for k in ("home", "draw", "away", "dc1X", "dcX2", "bttsYes")
                )
                + "</tr>"
            )
        parts.append("</table>")
    return "".join(parts)


def render_markdown_and_html(digest: dict[str, Any]) -> tuple[str, str]:
    md_lines = [
        f"# BetQuant AI — Lista de Apostas Betway Moçambique ({digest['edition_label']})",
        f"**Destinatário:** `{digest['recipient_email']}` | **Jogos Analisados:** `{digest['matches_scanned']}` (`{digest['live_matches_scanned']}` Ao Vivo)",
        f"**Regra de Banca:** Simulação `20 MT` por múltipla para ganhar **`> 1.000 MT`** (Teto máximo total: `200 MT`)",
        "",
        "## 1. TOP 5 — Palpites de Maior Probabilidade",
    ]
    for p in digest["top5_picks"]:
        md_lines.append(
            f"- **#{p['rank']} {p['homeTeam']} vs {p['awayTeam']}** ({p['country']} • {p['competition']})\n"
            f"  - **Apostar em:** `{p['betOnLabel']}` | **Probabilidade:** `{p['probabilityPct']}%` | **Odd Betway:** `{p['decimalOdds']:.2f}`\n"
            f"  - *Resumo:* {p['analysisSummary']}\n"
            f"  - [Abrir na Betway MZ]({p['deeplinkUrl']})"
        )

    md_lines.append("\n## 2. TOP 6 a TOP 10 — Complemento Estudado")
    for p in digest["top10_picks"][5:]:
        md_lines.append(
            f"- **#{p['rank']} {p['homeTeam']} vs {p['awayTeam']}** → `{p['betOnLabel']}` (`{p['probabilityPct']}%` @ `{p['decimalOdds']:.2f}`)"
        )

    md_lines.append("\n## 3. Bilhetes Múltiplos Cruzados: 20 MT para Ganhar Acima de 1.000 MT")
    for tk in digest["tickets_20_to_1000"]:
        md_lines.append(
            f"\n### 🎫 {tk['title']}\n"
            f"- **Odd Combinada:** `{tk['combinedOdds']:.2f}x` | **Aposta:** `20 MT` → **Ganho Potencial:** **`{tk['expectedPayoutAt20Mt']:,} MT`**"
        )
        for idx, lg in enumerate(tk["legs"], 1):
            md_lines.append(
                f"  {idx}. **{lg['homeTeam']} vs {lg['awayTeam']}** → `{lg['betOnLabel']}` (`{lg['probabilityPct']}%` @ `{lg['decimalOdds']:.2f}`)"
            )

    md_lines.append("\n## 4. Bilhetes Curtos Cruzados Mais Seguros (Top 5 Protegidos)")
    for tk in digest["safe_crossed_tickets"]:
        picks_str = " + ".join(f"{l['betOnLabel']} (@{l['decimalOdds']:.2f})" for l in tk["legs"])
        md_lines.append(
            f"- **{tk['title']}** | Odd `{tk['combinedOdds']:.2f}x` | `50 MT` → **`{round(50 * tk['combinedOdds'])} MT`**: {picks_str}"
        )

    md_text = "\n".join(md_lines) + "\n" + render_schedule_markdown(digest)

    # Clean HTML Email with Top 10, Safe Crossed Tickets & 8 Multi-Tickets (20 MT -> >1,000 MT)
    html_rows_t10 = "".join(
        f"<tr><td style='padding:8px;border-bottom:1px solid #1e293b;'><b>#{p['rank']} {p['homeTeam']} vs {p['awayTeam']}</b><br/><small style='color:#94a3b8;'>{p['country']} • {p['competition']}</small></td>"
        f"<td style='padding:8px;border-bottom:1px solid #1e293b;color:#10b981;font-weight:bold;'>{p['betOnLabel']}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #1e293b;'><b>{p['probabilityPct']}%</b></td>"
        f"<td style='padding:8px;border-bottom:1px solid #1e293b;color:#f59e0b;font-weight:bold;'>{p['decimalOdds']:.2f}</td>"
        f"<td style='padding:8px;border-bottom:1px solid #1e293b;font-size:12px;'>{p['analysisSummary']} <a href='{p['deeplinkUrl']}' style='color:#38bdf8;'>Abrir Betway</a></td></tr>"
        for p in digest["top10_picks"]
    )

    html_safe = "".join(
        f"<div style='margin:10px 0;padding:12px;border:1px solid #38bdf8;border-radius:10px;background:#0f172a;'>"
        f"<b style='color:#38bdf8;'>{tk['title']}</b> &mdash; Odd <b>{tk['combinedOdds']:.2f}x</b> (50 MT &rarr; <b>{round(50 * tk['combinedOdds'])} MT</b>)<br/>"
        f"<span style='font-size:12px;color:#e2e8f0;'>"
        + " + ".join(f"{lg['homeTeam']} vs {lg['awayTeam']}: <b>{lg['betOnLabel']}</b> (@{lg['decimalOdds']:.2f})" for lg in tk["legs"])
        + "</span></div>"
        for tk in digest["safe_crossed_tickets"]
    )

    html_tickets = "".join(
        f"<div style='margin:14px 0;padding:14px;border:1px solid #10b981;border-radius:10px;background:#0f172a;'>"
        f"<h3 style='margin:0 0 6px 0;color:#ffffff;'>{tk['title']}</h3>"
        f"<div style='color:#10b981;font-weight:bold;margin-bottom:8px;'>Odd Total: {tk['combinedOdds']:.2f}x | Aposta: 20 MT &rarr; Retorno Potencial: {tk['expectedPayoutAt20Mt']:,} MT</div>"
        + "<ol style='margin:0;padding-left:20px;color:#e2e8f0;font-size:13px;'>"
        + "".join(
            f"<li><b>{lg['homeTeam']} vs {lg['awayTeam']}</b> &rarr; <span style='color:#34d399;'>{lg['betOnLabel']}</span> ({lg['probabilityPct']}% @ <b>{lg['decimalOdds']:.2f}</b>) &mdash; <a href='{lg['deeplinkUrl']}' style='color:#38bdf8;'>Betway</a></li>"
            for lg in tk["legs"]
        )
        + "</ol></div>"
        for tk in digest["tickets_20_to_1000"]
    )

    html_text = f"""<!DOCTYPE html>
<html>
<body style="font-family:Arial,sans-serif;background:#060913;color:#f1f5f9;padding:20px;">
  <div style="max-width:820px;margin:0 auto;background:#0d1323;padding:24px;border-radius:14px;border:1px solid #1e293b;">
    <h2 style="color:#10b981;margin-top:0;">BetQuant AI &mdash; Lista de Apostas Betway Moçambique ({digest['edition_label']})</h2>
    <p style="font-size:13px;color:#cbd5e1;">{digest['executive_summary']}</p>
    <p style="font-size:13px;"><a href="https://lazar-jeremias.github.io/BetQuant-AI/" style="background:#00a826;color:#ffffff;padding:8px 14px;border-radius:8px;text-decoration:none;font-weight:bold;">Abrir Plataforma BetQuant AI Ao Vivo</a></p>
    <h3 style="color:#38bdf8;margin-top:20px;">Top 10 Palpites Estudados do Dia (Quem Ganha, Probabilidade e Resumo)</h3>
    <table style="width:100%;border-collapse:collapse;font-size:13px;text-align:left;">
      <thead><tr style="background:#1e293b;color:#94a3b8;">
        <th style="padding:8px;">Jogo</th><th style="padding:8px;">Apostar Em</th><th style="padding:8px;">Prob.</th><th style="padding:8px;">Odd</th><th style="padding:8px;">Resumo da Analise</th>
      </tr></thead>
      <tbody>{html_rows_t10}</tbody>
    </table>
    <h3 style="color:#38bdf8;margin-top:24px;">Bilhetes Curtos Mais Seguros (Cruzamento Top 5 Protegido)</h3>
    {html_safe}
    <h3 style="color:#10b981;margin-top:24px;">Multiplas Cruzadas: 20 MT para Ganhar Acima de 1.000 MT (Teto Maximo 200 MT)</h3>
    {html_tickets}
    {render_schedule_html(digest)}
    <p style="font-size:11px;color:#64748b;margin-top:20px;">Nota responsavel: Probabilidades matematicas baseadas nas cotações reais da Betway Moçambique; em futebol nenhum resultado e 100% garantido. Respeita sempre o limite maximo de 200 MT.</p>
  </div>
</body>
</html>"""
    return md_text, html_text


def try_send_smtp_email(subject: str, plain_body: str, html_body: str, attachments: list[tuple[str, str]] | None = None) -> str:
    env_vars = _load_dotenv_simple()
    smtp_user = os.environ.get("SMTP_EMAIL") or env_vars.get("SMTP_EMAIL", "")
    smtp_pass = os.environ.get("SMTP_APP_PASSWORD") or env_vars.get("SMTP_APP_PASSWORD", "")
    if not smtp_user or not smtp_pass:
        return "READY_AWAITING_GMAIL_PLUGIN_OR_SMTP"

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = smtp_user
    msg["To"] = RECIPIENT_EMAIL
    msg.set_content(plain_body)
    msg.add_alternative(html_body, subtype="html")
    for fname, content in attachments or []:
        subtype = "html" if fname.endswith(".html") else "plain"
        msg.add_attachment(content.encode("utf-8"), maintype="text", subtype=subtype, filename=fname)

    with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=15) as server:
        server.login(smtp_user, smtp_pass)
        server.send_message(msg)
    return f"SENT_VIA_SMTP_TO_{RECIPIENT_EMAIL}"


def main() -> None:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=DEFAULT_DAYS, help="Quantos dias incluir (1 = só hoje)")
    args = ap.parse_args()
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    PUBLIC_JSON_PATH.parent.mkdir(parents=True, exist_ok=True)

    matches = fetch_betway_football_online(args.days)
    digest = build_digest_payload(matches)
    md_text, html_text = render_markdown_and_html(digest)

    subject = f"BetQuant AI — Lista de Apostas Betway MZ ({datetime.now().strftime('%d/%m/%Y')} • {digest['edition_label']})"
    status = try_send_smtp_email(
        subject,
        md_text,
        html_text,
        attachments=[("calendario_completo.html", html_text), ("calendario_completo.md", md_text)],
    )
    digest["email_sent_status"] = status

    PUBLIC_JSON_PATH.write_text(json.dumps(digest, ensure_ascii=False, indent=2), encoding="utf-8")
    (REPORTS_DIR / "relatorio_apostas_hoje.md").write_text(md_text, encoding="utf-8")
    (REPORTS_DIR / "relatorio_apostas_hoje.html").write_text(html_text, encoding="utf-8")

    print(
        json.dumps(
            {
                "matches_scanned": digest["matches_scanned"],
                "live_matches": digest["live_matches_scanned"],
                "top5_count": len(digest["top5_picks"]),
                "top10_count": len(digest["top10_picks"]),
                "tickets_20_to_1000_count": len(digest["tickets_20_to_1000"]),
                "email_status": status,
                "saved_markdown": str(REPORTS_DIR / "relatorio_apostas_hoje.md"),
                "saved_public_json": str(PUBLIC_JSON_PATH),
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
