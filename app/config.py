"""Configuration read once from environment variables, never baked into the image."""

import os
import socket
from dataclasses import dataclass, field


def _list(name: str, default: str) -> list[str]:
    return [part.strip() for part in os.getenv(name, default).split(",") if part.strip()]


@dataclass(frozen=True)
class Settings:
    db_host: str = field(default_factory=lambda: os.getenv("DB_HOST", "localhost"))
    db_port: int = field(default_factory=lambda: int(os.getenv("DB_PORT", "5432")))
    db_name: str = field(default_factory=lambda: os.getenv("DB_NAME", "lunchline"))
    db_user: str = field(default_factory=lambda: os.getenv("DB_USER", "lunchline"))
    db_password: str = field(default_factory=lambda: os.getenv("DB_PASSWORD", ""))
    menu_items: list[str] = field(
        default_factory=lambda: _list("MENU_ITEMS", "borscht,varenyky,chicken-kyiv,greek-salad")
    )
    pickup_slots: list[str] = field(
        default_factory=lambda: _list("PICKUP_SLOTS", "12:00,12:15,12:30,12:45,13:00,13:15,13:30")
    )
    # Meals the kitchen can prepare for one pickup time on one day.
    slot_capacity: int = field(default_factory=lambda: int(os.getenv("SLOT_CAPACITY", "40")))
    log_level: str = field(default_factory=lambda: os.getenv("LOG_LEVEL", "INFO").upper())
    # On EC2 the user data passes the instance id and AZ; in Kubernetes the pod name is the hostname.
    instance_name: str = field(default_factory=lambda: os.getenv("INSTANCE_NAME") or socket.gethostname())
    app_version: str = field(default_factory=lambda: os.getenv("APP_VERSION", "dev"))

    @property
    def conninfo(self) -> str:
        return (
            f"host={self.db_host} port={self.db_port} dbname={self.db_name} "
            f"user={self.db_user} password={self.db_password} connect_timeout=3"
        )


settings = Settings()
