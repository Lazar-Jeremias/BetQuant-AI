"""Centralized application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Typed environment settings with safe quantitative defaults."""

    app_name: str = "BetQuant AI — Sports Betting Intelligence Platform"
    app_env: str = "development"
    database_url: str = f"sqlite:///{(ROOT_DIR / 'betquant.db').as_posix()}"

    # Target market focus: Mozambique / Betway MZ reference link
    bookmaker_name: str = "Betway Mozambique"
    bookmaker_target_url: str = (
        "https://www.betway.co.mz/?btag=P60801-PR1232-CM30410-TS196077"
    )
    default_currency: str = "MZN"

    # Autonomous Scheduler & Execution Policy
    # AUTONOMOUS_PAPER: runs autonomous virtual bets immediately upon +EV & risk approval
    # BETWAY_ASSISTED: queues tickets for explicit human confirmation + 1-click Betway link
    # OFFICIAL_API: submits via authorized exchange/broker REST API when configured
    execution_mode: str = "AUTONOMOUS_PAPER"
    scheduler_auto_start: bool = True
    scheduler_sync_interval_minutes: int = 15
    scheduler_agent_cycle_minutes: int = 10

    # Conservative Risk Management Parameters
    initial_bankroll: float = 50000.0
    kelly_fraction: float = 0.25
    max_stake_pct: float = 0.03
    max_daily_exposure_pct: float = 0.12
    daily_stop_loss_pct: float = 0.08
    weekly_stop_loss_pct: float = 0.15
    max_consecutive_losses: int = 5
    min_expected_value: float = 0.03
    min_confidence_score: float = 0.58

    # Optional external API keys
    football_data_api_key: str = ""
    the_odds_api_key: str = ""
    official_exchange_api_url: str = ""
    official_exchange_api_token: str = ""
    webhook_alert_url: str = ""

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
