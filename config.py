from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Settings(BaseSettings):
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    openai_embedding_model: str = "text-embedding-3-small"

    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_user: str = "root"
    mysql_password: str = "password"
    mysql_database: str = "customer_support_ai"

    chroma_dir: str = "./.chroma"
    chroma_collection: str = "customer-support-knowledge"

    n8n_webhook_url: str = "http://localhost:5678/webhook/customer-support-escalation"
    default_support_email: str = "mw99746@gmail.com"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    @property
    def mysql_url(self) -> str:
        return str(
            URL.create(
                drivername="mysql+pymysql",
                username=self.mysql_user,
                password=self.mysql_password,
                host=self.mysql_host,
                port=self.mysql_port,
                database=self.mysql_database,
            )
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
