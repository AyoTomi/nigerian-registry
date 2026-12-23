from pydantic import SecretStr
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    postgres_host: str = "localhost"
    postgres_user: str = "registry"
    postgres_password: SecretStr = SecretStr("")
    postgres_db: str = "registry"
    openalex_api_key: SecretStr = SecretStr("")
    frontend_origin: str = "http://localhost:5173"


settings = Settings()
