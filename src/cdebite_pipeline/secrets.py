"""Runtime secret resolution. Values are never logged or written to disk."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from urllib.parse import unquote, urlparse

from cdebite_pipeline.log import get_logger

log = get_logger(__name__)


@dataclass(frozen=True)
class PostgresCredentials:
    host: str
    port: int
    dbname: str
    user: str
    password: str
    sslmode: str = "require"

    def __repr__(self) -> str:  # keep the password out of logs and tracebacks
        return (
            f"PostgresCredentials(host={self.host!r}, port={self.port}, "
            f"dbname={self.dbname!r}, user={self.user!r})"
        )


_KEY_ALIASES = {
    "host": ("host", "hostname", "db_host", "endpoint"),
    "port": ("port", "db_port"),
    "dbname": ("dbname", "database", "db_name", "db"),
    "user": ("user", "username", "db_user"),
    "password": ("password", "db_password", "pass"),
}


def parse_postgres_secret(raw: str) -> PostgresCredentials:
    """Accept either a JSON document (with common key spellings) or a postgres:// URI."""
    raw = raw.strip()
    if raw.startswith(("postgres://", "postgresql://")):
        u = urlparse(raw)
        return PostgresCredentials(
            host=u.hostname or "",
            port=u.port or 5432,
            dbname=(u.path or "/postgres").lstrip("/") or "postgres",
            user=unquote(u.username or ""),
            password=unquote(u.password or ""),
        )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(
            "Supabase secret is neither JSON nor a postgres:// URI; check the SSM parameter format"
        ) from exc
    lowered = {str(k).lower(): v for k, v in data.items()}

    def pick(field: str, default: str | None = None) -> str:
        for alias in _KEY_ALIASES[field]:
            if lowered.get(alias) not in (None, ""):
                return str(lowered[alias])
        if default is not None:
            return default
        raise ValueError(f"Supabase secret is missing a '{field}' key (checked {_KEY_ALIASES[field]})")

    return PostgresCredentials(
        host=pick("host"),
        port=int(pick("port", "5432")),
        dbname=pick("dbname", "postgres"),
        user=pick("user"),
        password=pick("password"),
    )


def get_ssm_parameter(name: str, region: str) -> str:
    import boto3  # imported lazily so unit tests don't need AWS libraries configured

    client = boto3.client("ssm", region_name=region)
    log.info("Reading SSM parameter %s in %s", name, region)
    return client.get_parameter(Name=name, WithDecryption=True)["Parameter"]["Value"]


def supabase_credentials(parameter_name: str, region: str) -> PostgresCredentials:
    """Credentials from the PG_* environment variables if set, otherwise from AWS SSM."""
    if os.environ.get("PG_HOST"):
        log.info("Using Postgres credentials from PG_* environment variables")
        return PostgresCredentials(
            host=os.environ["PG_HOST"],
            port=int(os.environ.get("PG_PORT", "5432")),
            dbname=os.environ.get("PG_DATABASE", "postgres"),
            user=os.environ.get("PG_USER", "postgres"),
            password=os.environ.get("PG_PASSWORD", ""),
            sslmode=os.environ.get("PG_SSLMODE", "require"),
        )
    return parse_postgres_secret(get_ssm_parameter(parameter_name, region))
