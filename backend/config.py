import os
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
    env_file=os.path.join(
        os.path.dirname(os.path.abspath(__file__)),
        ".env",
    ),
    env_file_encoding="utf-8",
    case_sensitive=False,
    extra="ignore",
    )

    # Server
    history_days: int = Field(default=90, ge=1, le=3650)
    history_rows: int = Field(default=100, ge=0, le=10000)
    history_field_bytes: int = Field(default=65536, ge=1024, le=1048576)
    history_query_limit: int = Field(default=500, ge=1, le=10000)
    history_thread_limit: int = Field(default=100, ge=1, le=1000)
    history_message_limit: int = Field(default=400, ge=2, le=4000)
    sensitive_field_names: tuple[str, ...] = Field(default=(), max_length=100)
    auth_db_dsn: str = ""
    auth_pepper: str = ""
    auth_secure_cookies: bool = True
    google_client_id: str = ""
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from: str = ""

    host: str = "0.0.0.0"
    port: int = 8000
    env: str = Field(default="development", alias="ENV")

    # PostgreSQL
    db_host: str = Field(default="localhost", alias="DB_HOST")
    db_port: int = Field(default=5432, alias="DB_PORT")
    db_name: str = Field(default="sql_ai_agent", alias="DB_NAME")
    db_user: str = Field(default="postgres", alias="DB_USER")
    db_password: str = Field(default="", alias="DB_PASSWORD")

    # GROQ
    groq_api_key:  str = Field(
        default="",
        alias="GROQ_API_KEY"
    )

    # Query safety
    max_result_rows: int = Field(
        default=500,
        ge=0, le=10000,
        alias="MAX_RESULT_ROWS"
    )
    frontend_url: str = Field(
    default="http://localhost:5173",
    alias="FRONTEND_URL"
    )
    allow_destructive_queries: bool = Field(
    default=False,
    alias="ALLOW_DESTRUCTIVE_QUERIES"
    )
    query_timeout_seconds: int = Field(
    default=15,
    alias="QUERY_TIMEOUT_SECONDS"
    )

    agent_max_iterations: int = Field(
        default=10,
        alias="AGENT_MAX_ITERATIONS"
    )
    agent_max_tool_calls: int = Field(default=20, ge=1, le=100)
    agent_context_chars: int = Field(default=64000, ge=4000, le=250000)
    verification_timeout_seconds: int = Field(default=5, ge=1, le=60)
    verification_max_rows: int = Field(default=2000, ge=1, le=20000)
    execution_slots: int = Field(default=16, ge=1, le=128)

    agent_timeout_seconds: int = Field(
        default=60,
        alias="AGENT_TIMEOUT_SECONDS"
    )


    @property
    def db_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.db_user}:{self.db_password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}"
        )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
