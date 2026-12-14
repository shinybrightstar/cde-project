import json

import pytest

from cdebite_pipeline.secrets import parse_postgres_secret, supabase_credentials


def test_parse_json_with_alias_keys():
    creds = parse_postgres_secret(
        json.dumps(
            {
                "HOST": "db.x.supabase.co",
                "port": "6543",
                "database": "postgres",
                "username": "u",
                "password": "p",
            }
        )
    )
    assert (creds.host, creds.port, creds.dbname, creds.user, creds.password) == (
        "db.x.supabase.co",
        6543,
        "postgres",
        "u",
        "p",
    )


def test_parse_uri_with_encoded_password():
    creds = parse_postgres_secret("postgresql://user:p%40ss@host:5432/mydb")
    assert creds.password == "p@ss" and creds.dbname == "mydb" and creds.port == 5432


def test_missing_key_raises():
    with pytest.raises(ValueError, match="host"):
        parse_postgres_secret(json.dumps({"user": "u", "password": "p"}))


def test_garbage_raises_without_echoing_secret():
    with pytest.raises(ValueError) as err:
        parse_postgres_secret("not-json-supersecret")
    assert "supersecret" not in str(err.value)


def test_repr_hides_password():
    creds = parse_postgres_secret(json.dumps({"host": "h", "user": "u", "password": "hunter2"}))
    assert "hunter2" not in repr(creds)


def test_env_vars_take_precedence_over_ssm(monkeypatch):
    monkeypatch.setenv("PG_HOST", "localhost")
    monkeypatch.setenv("PG_PASSWORD", "x")
    creds = supabase_credentials("/unused", "eu-central-1")
    assert creds.host == "localhost"
