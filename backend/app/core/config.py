from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Tuple

from pydantic_settings import BaseSettings, SettingsConfigDict


BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent
DEFAULT_DATASET_DIR = PROJECT_ROOT / "dataset"

# Reference delivery coordinates (city centers) when a user has not set custom lat/lng.
CITY_DEFAULT_COORDS: Dict[str, Tuple[float, float]] = {
    "Bengaluru": (12.9716, 77.5946),
    "Mumbai": (19.0760, 72.8777),
    "Delhi": (28.6139, 77.2090),
    "Hyderabad": (17.3850, 78.4867),
    "Chennai": (13.0827, 80.2707),
    "Pune": (18.5204, 73.8567),
}


def get_city_coords(city: str | None) -> Tuple[float, float]:
    if not city:
        return CITY_DEFAULT_COORDS["Bengaluru"]
    for name, coords in CITY_DEFAULT_COORDS.items():
        if name.lower() == city.strip().lower():
            return coords
    return CITY_DEFAULT_COORDS["Bengaluru"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_DIR / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'twiggy.db').as_posix()}"

    # Security / JWT
    jwt_secret_key: str = "dev-only-change-me-in-production-twiggy-genie-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440  # 24 hours

    # Server
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    commerce_api_base_url: str = "http://127.0.0.1:8000"

    # MCP
    mcp_server_url: str = "http://127.0.0.1:8000/mcp"
    mcp_port: int = 8001

    # Commerce rules
    average_delivery_speed_kmh: float = 25.0  # City scooter speed assumption (km/h)
    base_pickup_buffer_minutes: float = 4.0   # Rider pickup & handoff buffer
    confirmation_ttl_seconds: int = 600       # 10 minutes
    delivery_fee_rupees: float = 30.0
    free_delivery_threshold: float = 499.0
    high_value_threshold: float = 2000.0
    order_stage_seconds: int = 15

    # Dataset
    dataset_dir: str = str(DEFAULT_DATASET_DIR)

    # LLM Provider
    llm_provider: str = "auto"  # auto | gemini | groq
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # Optional offline simulator toggle for running tests/evals without an external LLM key.
    # Never enabled silently in production; API responses clearly mark provider mode.
    allow_deterministic_fallback: bool = False

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_llm_provider(self) -> str:
        pref = (self.llm_provider or "auto").strip().lower()
        if pref == "gemini":
            return "gemini" if self.gemini_api_key else "none"
        if pref == "groq":
            return "groq" if self.groq_api_key else "none"
        if self.gemini_api_key:
            return "gemini"
        if self.groq_api_key:
            return "groq"
        return "none"


settings = Settings()
