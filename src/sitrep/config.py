from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    model_config = {"env_prefix": "SITREP_", "env_file": ".env", "extra": "ignore"}

    database_url: str = "postgresql+asyncpg://sitrep:sitrep@localhost:15432/sitrep"
    database_url_sync: str = "postgresql://sitrep:sitrep@localhost:15432/sitrep"
    redis_url: str = "redis://localhost:16379/0"
    celery_broker_url: str = "redis://localhost:16379/1"

    session_ttl_minutes: int = 30
    claim_ttl_minutes: int = 30
    escalation_timeout_minutes: int = 15
    escalation_max_rounds: int = 5
    reaper_interval_seconds: int = 60

    server_host: str = "0.0.0.0"
    server_port: int = 8000

    cors_origins: str = "http://localhost:13000,http://localhost:5173"

    project_name: str = "Sitrep"

    def get_cors_origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
