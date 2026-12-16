"""
Betway Mozambique Real-Time Public Sportsbook Feed Collector.

Reads ONLY unauthenticated public catalog endpoints exposed by betway.co.mz
(permitted by https://www.betway.co.mz/robots.txt -> User-agent: * / Allow: /):
- /sportsapi/br/v1/BetBook/LiveInPlay/
- /sportsapi/br/v1/BetBook/Highlights/
- /sportsapi/br/v1/BetBook/Upcoming/
- /sportsapi/br/v1/Feeds/RegionsAndLeagues/{sportId}?countryCode=MZ

Security & Compliance:
- NEVER reads, stores, or transmits user phone numbers or passwords.
- NEVER logs into bookmaker accounts or submits automated real-money bets.
- NEVER bypasses CAPTCHAs, authentication, or access controls.
- Attaches official Betway MZ pre-filled Bet Slip deep-links (?btag=...&outcomeId=...)
  so the human operator reviews and confirms every bet in their own browser.
"""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import re
from typing import Any
from urllib.parse import quote

import httpx

from app.config import get_settings
from app.domain.entities.models import (
    DataProvenance,
    DataQualityStatus,
    MatchEntity,
    MatchStatus,
    OddsQuote,
    SportType,
    TeamStatsSnapshot,
    utc_now,
)


BETWAY_MZ_API_BASE = "https://www.betway.co.mz/sportsapi/br/v1"


def _normalize_team_key(name: str) -> str:
    cleaned = re.sub(r"\b(fc|afc|cf|sc|ac|ud|cd|club|deportivo|united|utd)\b", "", name.lower())
    return re.sub(r"[^a-z0-9]", "", cleaned)


class BetwayMozambiquePublicCollector:
    """Real-time collector for public Betway Mozambique live & upcoming games and decimal odds."""

    def __init__(self) -> None:
        self.settings = get_settings()
        self._sem = asyncio.Semaphore(3)

    def build_outcome_deeplink(self, outcome_id: str | int | None) -> str:
        base = self.settings.bookmaker_target_url.strip() or "https://www.betway.co.mz/"
        if not outcome_id:
            return base
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}outcomeId={quote(str(outcome_id))}"

    async def fetch_regions_and_leagues(self, sport_id: str = "soccer") -> list[dict[str, Any]]:
        url = f"{BETWAY_MZ_API_BASE}/Feeds/RegionsAndLeagues/{sport_id}?countryCode=MZ"
        headers = {"User-Agent": "BetQuantAI-PublicCatalogReader/1.0", "Accept": "application/json"}
        try:
            async with httpx.AsyncClient(timeout=12.0, headers=headers, follow_redirects=True) as client:
                resp = await client.get(url)
            if resp.status_code == 200:
                return resp.json().get("regions") or []
        except Exception:
            pass
        return []

    async def fetch_betway_matches(
        self,
        standings_lookup: dict[str, TeamStatsSnapshot] | None = None,
    ) -> list[MatchEntity]:
        standings_lookup = standings_lookup or {}
        norm_lookup = {_normalize_team_key(k): v for k, v in standings_lookup.items() if _normalize_team_key(k)}

        headers = {"User-Agent": "BetQuantAI-PublicCatalogReader/1.0", "Accept": "application/json"}
        queries: list[tuple[str, str, SportType, int, int, list[str]]] = [
            ("LiveInPlay", "soccer", SportType.FOOTBALL, 0, 50, ["[Win/Draw/Win]", "[Both Teams To Score]", "[Double Chance]"]),
            ("Highlights", "soccer", SportType.FOOTBALL, 0, 50, ["[Win/Draw/Win]", "[Both Teams To Score]", "[Double Chance]"]),
            ("Upcoming", "soccer", SportType.FOOTBALL, 0, 50, ["[Win/Draw/Win]", "[Both Teams To Score]", "[Double Chance]"]),
            ("Upcoming", "soccer", SportType.FOOTBALL, 50, 50, ["[Win/Draw/Win]", "[Both Teams To Score]"]),
            ("LiveInPlay", "tennis", SportType.TENNIS, 0, 30, ["[Match Winner]"]),
            ("Upcoming", "tennis", SportType.TENNIS, 0, 30, ["[Match Winner]"]),
        ]

        by_event_id: dict[str, MatchEntity] = {}
        async with httpx.AsyncClient(timeout=14.0, headers=headers, follow_redirects=True) as client:
            tasks = [
                self._fetch_feed_page(
                    client=client,
                    feed_type=ft,
                    sport_id=sp_id,
                    sport_type=sp_type,
                    skip=skip,
                    take=take,
                    market_types=mkts,
                    standings_lookup=standings_lookup,
                    norm_lookup=norm_lookup,
                )
                for (ft, sp_id, sp_type, skip, take, mkts) in queries
            ]
            pages = await asyncio.gather(*tasks, return_exceptions=True)

        for page in pages:
            if not isinstance(page, list):
                continue
            for entity in page:
                prev = by_event_id.get(entity.match_id)
                if prev is None:
                    by_event_id[entity.match_id] = entity
                else:
                    # Merge additional market quotes or live status if duplicated across Highlights & Upcoming
                    if entity.status == MatchStatus.LIVE:
                        prev.status = MatchStatus.LIVE
                        prev.status_detail = entity.status_detail or prev.status_detail
                        prev.home_score = entity.home_score
                        prev.away_score = entity.away_score
                    existing_keys = {(q.market, q.selection) for q in prev.odds_quotes}
                    for q in entity.odds_quotes:
                        if (q.market, q.selection) not in existing_keys:
                            prev.odds_quotes.append(q)

        return list(by_event_id.values())

    async def _fetch_feed_page(
        self,
        client: httpx.AsyncClient,
        feed_type: str,
        sport_id: str,
        sport_type: SportType,
        skip: int,
        take: int,
        market_types: list[str],
        standings_lookup: dict[str, TeamStatsSnapshot],
        norm_lookup: dict[str, TeamStatsSnapshot],
    ) -> list[MatchEntity]:
        mkt_qs = "".join(f"&marketTypes={quote(m, safe='')}" for m in market_types)
        url = (
            f"{BETWAY_MZ_API_BASE}/BetBook/{feed_type}/"
            f"?countryCode=MZ&sportId={sport_id}&Skip={skip}&Take={take}"
            f"&cultureCode=en-US&isEsport=false&boostedOnly=false{mkt_qs}"
        )
        async with self._sem:
            resp = await client.get(url)
        if resp.status_code != 200:
            return []

        data = resp.json()
        events = data.get("events") or []
        if not events:
            return []

        markets_by_event: dict[int, list[dict[str, Any]]] = {}
        for m in data.get("markets") or []:
            if m.get("isSuspended") or m.get("isActive") is False:
                continue
            ev_id = int(m.get("eventId", 0))
            markets_by_event.setdefault(ev_id, []).append(m)

        outcomes_by_market: dict[str, list[dict[str, Any]]] = {}
        for o in data.get("outcomes") or []:
            if o.get("isTradingActive") is False or o.get("shouldDisplay") is False:
                continue
            m_id = str(o.get("marketId") or o.get("originalMarketId") or "")
            outcomes_by_market.setdefault(m_id, []).append(o)

        price_by_outcome: dict[str, float] = {}
        for p in data.get("prices") or []:
            oid = str(p.get("outcomeId") or "")
            dec = p.get("priceDecimal")
            if oid and isinstance(dec, (int, float)) and float(dec) > 1.01:
                price_by_outcome[oid] = round(float(dec), 3)

        score_by_event: dict[int, dict[str, Any]] = {}
        for s in data.get("scores") or []:
            ev_id = int(s.get("eventId", 0))
            if ev_id:
                score_by_event[ev_id] = s

        now = utc_now()
        entities: list[MatchEntity] = []

        for ev in events:
            if not ev.get("shouldDisplay", True):
                continue
            region_low = str(ev.get("region") or "").lower()
            league_low = str(ev.get("league") or "").lower()
            if "esoccer" in region_low or "esoccer" in league_low or "simulated" in league_low:
                continue
            ev_id = int(ev.get("eventId", 0))
            if not ev_id:
                continue

            home_team = (ev.get("homeTeam") or "").strip()
            away_team = (ev.get("awayTeam") or "").strip()
            if not home_team or not away_team:
                raw_name = str(ev.get("name") or "")
                if " vs. " in raw_name:
                    home_team, away_team = [x.strip() for x in raw_name.split(" vs. ", 1)]
                elif " vs " in raw_name:
                    home_team, away_team = [x.strip() for x in raw_name.split(" vs ", 1)]
                else:
                    continue

            epoch = ev.get("expectedStartEpoch")
            if isinstance(epoch, (int, float)) and epoch > 1000000:
                kickoff = datetime.fromtimestamp(float(epoch), tz=timezone.utc)
            else:
                kickoff = now

            is_live = bool(ev.get("isLive")) or feed_type == "LiveInPlay"
            is_finished = bool(ev.get("isFinished"))
            mins_until = (kickoff - now).total_seconds() / 60.0

            if is_finished:
                status = MatchStatus.FINISHED
            elif is_live:
                status = MatchStatus.LIVE
            elif 0 <= mins_until <= 60:
                status = MatchStatus.STARTING_SOON
            else:
                status = MatchStatus.SCHEDULED

            score_obj = score_by_event.get(ev_id)
            home_score: int | None = None
            away_score: int | None = None
            status_detail = feed_type
            if score_obj:
                arr = score_obj.get("score") or []
                if len(arr) >= 2:
                    try:
                        home_score = int(arr[0])
                        away_score = int(arr[1])
                    except (TypeError, ValueError):
                        pass
                st_txt = str(score_obj.get("state") or "")
                tm_val = score_obj.get("time")
                status_detail = f"{st_txt} ({tm_val}')" if (st_txt and tm_val is not None) else (st_txt or feed_type)

            quotes = self._extract_betway_quotes(
                event_id=ev_id,
                home_team=home_team,
                away_team=away_team,
                sport_type=sport_type,
                markets=markets_by_event.get(ev_id, []),
                outcomes_by_market=outcomes_by_market,
                price_by_outcome=price_by_outcome,
            )

            h_stats = self._match_team_stats(home_team, standings_lookup, norm_lookup)
            a_stats = self._match_team_stats(away_team, standings_lookup, norm_lookup)

            notes: list[str] = [f"Betway MZ Event #{ev_id} ({feed_type})"]
            if h_stats and h_stats.played > 0 and a_stats and a_stats.played > 0 and quotes:
                q_status = DataQualityStatus.VERIFIED
            elif quotes:
                q_status = DataQualityStatus.PARTIAL
                notes.append("Live Betway MZ odds verified; Empirical Bayes league prior applied where table stats partial.")
            else:
                q_status = DataQualityStatus.DEGRADED

            match_id = f"betway-mz:{ev_id}"
            entities.append(
                MatchEntity(
                    match_id=match_id,
                    external_id=str(ev_id),
                    sport=sport_type,
                    competition=str(ev.get("league") or "Betway Competition"),
                    competition_code=str(ev.get("leagueId") or sport_id),
                    country=str(ev.get("region") or "International"),
                    home_team=home_team,
                    away_team=away_team,
                    kickoff_utc=kickoff,
                    status=status,
                    status_detail=status_detail,
                    home_score=home_score,
                    away_score=away_score,
                    venue="",
                    home_stats=h_stats,
                    away_stats=a_stats,
                    odds_quotes=quotes,
                    provenance=DataProvenance(
                        source=f"Betway Moçambique Live Feed ({feed_type})",
                        collected_at=now,
                        match_identifier=match_id,
                        quality_status=q_status,
                        last_updated=now,
                        notes=notes,
                    ),
                )
            )
        return entities

    def _extract_betway_quotes(
        self,
        event_id: int,
        home_team: str,
        away_team: str,
        sport_type: SportType,
        markets: list[dict[str, Any]],
        outcomes_by_market: dict[str, list[dict[str, Any]]],
        price_by_outcome: dict[str, float],
    ) -> list[OddsQuote]:
        quotes: list[OddsQuote] = []
        now = utc_now()
        h_low = home_team.lower()
        a_low = away_team.lower()

        for m in markets:
            m_id = str(m.get("marketId") or "")
            m_name = str(m.get("name") or "")
            outs = sorted(outcomes_by_market.get(m_id, []), key=lambda x: int(x.get("index", 0)))
            if not outs:
                continue

            if m_name == "[Win/Draw/Win]":
                for o in outs:
                    oid = str(o.get("outcomeId") or "")
                    price = price_by_outcome.get(oid)
                    if not price:
                        continue
                    oname = str(o.get("name") or o.get("displayName") or "").strip().lower()
                    idx = int(o.get("index", 0))
                    if oname in ("draw", "empate", "x") or idx == 99:
                        sel = "DRAW"
                    elif idx == 98 or h_low in oname or oname in h_low:
                        sel = "HOME"
                    elif idx == 100 or a_low in oname or oname in a_low:
                        sel = "AWAY"
                    else:
                        continue
                    quotes.append(
                        OddsQuote(
                            bookmaker="Betway Mozambique",
                            market="1X2",
                            selection=sel,
                            decimal_odds=price,
                            open_decimal_odds=price,
                            implied_probability=round(1.0 / price, 4),
                            source=f"Betway MZ Live (outcomeId={oid})",
                            bookmaker_url=self.build_outcome_deeplink(oid),
                            recorded_at=now,
                        )
                    )

            elif m_name == "[Both Teams To Score]":
                for o in outs:
                    oid = str(o.get("outcomeId") or "")
                    price = price_by_outcome.get(oid)
                    if not price:
                        continue
                    oname = str(o.get("name") or o.get("displayName") or "").strip().lower()
                    sel = "BTTS_YES" if oname in ("yes", "sim") else ("BTTS_NO" if oname in ("no", "não", "nao") else "")
                    if not sel:
                        continue
                    quotes.append(
                        OddsQuote(
                            bookmaker="Betway Mozambique",
                            market="BTTS",
                            selection=sel,
                            decimal_odds=price,
                            open_decimal_odds=price,
                            implied_probability=round(1.0 / price, 4),
                            source=f"Betway MZ Live (outcomeId={oid})",
                            bookmaker_url=self.build_outcome_deeplink(oid),
                            recorded_at=now,
                        )
                    )

            elif m_name == "[Match Winner]" and sport_type != SportType.FOOTBALL:
                for pos, o in enumerate(outs[:2]):
                    oid = str(o.get("outcomeId") or "")
                    price = price_by_outcome.get(oid)
                    if not price:
                        continue
                    sel = "HOME" if pos == 0 else "AWAY"
                    quotes.append(
                        OddsQuote(
                            bookmaker="Betway Mozambique",
                            market="MONEYLINE",
                            selection=sel,
                            decimal_odds=price,
                            open_decimal_odds=price,
                            implied_probability=round(1.0 / price, 4),
                            source=f"Betway MZ Live (outcomeId={oid})",
                            bookmaker_url=self.build_outcome_deeplink(oid),
                            recorded_at=now,
                        )
                    )

        return quotes

    @staticmethod
    def _match_team_stats(
        team_name: str,
        exact_lookup: dict[str, TeamStatsSnapshot],
        norm_lookup: dict[str, TeamStatsSnapshot],
    ) -> TeamStatsSnapshot:
        low = team_name.lower()
        if low in exact_lookup:
            return exact_lookup[low]
        nkey = _normalize_team_key(team_name)
        if nkey and nkey in norm_lookup:
            return norm_lookup[nkey]
        for cand_key, snap in norm_lookup.items():
            if len(nkey) >= 5 and (nkey in cand_key or cand_key in nkey):
                return snap
        return TeamStatsSnapshot(team_id=team_name, team_name=team_name, played=0, elo_rating=1500.0)
