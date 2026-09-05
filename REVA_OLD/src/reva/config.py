"""Global configuration for Reva, loaded from environment variables and .env file."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class RevaSettings(BaseSettings):
    """Central configuration — every setting is overridable via environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="REVA_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── Server ────────────────────────────────────
    host: str = "127.0.0.1"
    port: int = 8000
    debug: bool = True

    # ── Ollama (LLM) ─────────────────────────────
    ollama_host: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_embedding_model: str = "nomic-embed-text"

    # ── Voice ─────────────────────────────────────
    whisper_model_size: str = "base"
    whisper_compute_type: str = "int8"
    whisper_language: str = "auto"
    tts_model: str = "en_US-amy-medium"
    vad_threshold: float = 0.55
    silence_duration_ms: int = 700

    # ── Memory ────────────────────────────────────
    chroma_path: str = "./data/chroma"
    sqlite_path: str = "./data/sqlite/reva.db"

    # ── Data Directories ─────────────────────────
    data_dir: str = "./data"
    voice_models_dir: str = "./data/voice/models"
    log_dir: str = "./data/logs"

    def ensure_directories(self) -> None:
        """Create all required data directories if they don't exist."""
        for dir_path in [
            self.data_dir,
            self.chroma_path,
            Path(self.sqlite_path).parent,
            self.voice_models_dir,
            self.log_dir,
        ]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)


# Singleton — import this everywhere
settings = RevaSettings()

