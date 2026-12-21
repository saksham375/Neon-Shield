from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    # Kafka
    kafka_bootstrap_servers: str = "localhost:9092"
    kafka_raw_topic: str = "raw-threat-stream"
    kafka_classified_topic: str = "classified-attacks"
    kafka_consumer_group: str = "neon-shield-classifiers"

    # Redis
    redis_url: str = "redis://localhost:6379"
    redis_cache_ttl: int = 3600  # 1 hour

    # TimescaleDB
    timescale_url: str = "postgresql://neon:shield@localhost:5432/neonshield"

    # MaxMind
    maxmind_db_path: str = "./data/GeoLite2-City.mmdb"

    # AbuseIPDB
    abuseipdb_api_key: str = ""
    abuseipdb_base_url: str = "https://api.abuseipdb.com/api/v2"

    # Cloudflare
    cloudflare_api_token: str = ""
    cloudflare_zone_id: str = ""
    cloudflare_base_url: str = "https://api.cloudflare.com/client/v4"

    # ML
    ml_model_path: str = "./libs/ml/models/xgboost_v1.pkl"
    ml_confidence_threshold: float = 0.7
    ml_critical_threshold: float = 0.9

    # WebSocket
    socketio_cors_origins: str = "*"
    socketio_ping_timeout: int = 60
    socketio_ping_interval: int = 25

    # Rate Limiting
    rate_limit_per_ip: int = 50  # WebSocket connections per IP
    api_rate_limit_per_minute: int = 1000

    # Data Retention
    raw_data_retention_days: int = 7
    metadata_retention_days: int = 90
    ip_anonymization_days: int = 30

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
