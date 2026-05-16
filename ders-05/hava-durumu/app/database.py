from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "Hava Durumu"
    debug: bool = False
    cache_ttl_saniye: int = 600   # 10 dakika

    model_config = {"env_file": ".env", "case_sensitive": False}


settings = Settings()