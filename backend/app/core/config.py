"""Application settings with strict offline-first defaults."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: str = "development"
    database_url: str = "sqlite:///./runtime/resqvision.db"
    secret_key: str = "replace_for_local_dev"

    model_provider: str = "ollama"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_chat_model: str = "qwen2.5-coder:7b-instruct-q4_K_M"
    ollama_embed_model: str = "nomic-embed-text"
    allow_remote_inference: bool = False
    allow_auto_model_pull: bool = False

    upload_dir: Path = Path("./runtime/uploads")
    overlay_dir: Path = Path("./runtime/overlays")
    report_dir: Path = Path("./runtime/reports")
    exposure_dir: Path = Path("./runtime/exposure")
    india_gis_dir: Path = Path("./ml/data/india_gis")
    knowledge_dir: Path = Path("./knowledge")
    ml_checkpoint_path: Path = Path("./ml/checkpoints/unet_flood_baseline.pt")
    external_data_dir: Path = Path("/Volumes/SANDISK USB/ResQIndia_Data")
    max_upload_mb: int = 15
    max_image_pixels: int = 25_000_000

    @staticmethod
    def safe_exists(path: Path) -> bool:
        try:
            return path.exists()
        except OSError:
            return False

    @property
    def has_external_data(self) -> bool:
        return self.safe_exists(self.external_data_dir)

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    def ensure_runtime_dirs(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.overlay_dir.mkdir(parents=True, exist_ok=True)
        self.report_dir.mkdir(parents=True, exist_ok=True)
        self.exposure_dir.mkdir(parents=True, exist_ok=True)
        if self.database_url.startswith("sqlite:///"):
            db_path = Path(self.database_url.replace("sqlite:///", "", 1))
            db_path.parent.mkdir(parents=True, exist_ok=True)


settings = Settings()

