"""Unit tests for sagai_mid.config."""

from __future__ import annotations

import pytest

from sagai_mid.config import Settings


class TestSettings:
    def test_explicit_creation(self):
        s = Settings(
            openai_api_key="sk-test-123",  # type: ignore[arg-type]
            openai_model="gpt-4o-mini",
            llm_temperature=0.5,
            llm_max_retries=5,
            llm_request_timeout=60.0,
            ensemble_runs=5,
            cache_enabled=False,
            log_level="DEBUG",
        )
        assert s.openai_api_key.get_secret_value() == "sk-test-123"
        assert s.openai_model == "gpt-4o-mini"
        assert s.llm_temperature == 0.5
        assert s.llm_max_retries == 5
        assert s.cache_enabled is False

    def test_default_values(self):
        s = Settings(openai_api_key="sk-test")  # type: ignore[arg-type]
        assert s.openai_model == "gpt-4o"
        assert s.llm_temperature == 0.0
        assert s.llm_max_retries == 3
        assert s.llm_request_timeout == 30.0
        assert s.ensemble_runs == 3
        assert s.cache_enabled is True
        assert s.log_level == "INFO"

    def test_secret_str_not_in_repr(self):
        s = Settings(openai_api_key="sk-secret-key-12345")  # type: ignore[arg-type]
        repr_str = repr(s)
        assert "sk-secret-key-12345" not in repr_str
        assert "**********" in repr_str

    def test_from_env_vars(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setenv("OPENAI_API_KEY", "sk-from-env")
        monkeypatch.setenv("OPENAI_MODEL", "gpt-4o-mini")
        monkeypatch.setenv("LLM_TEMPERATURE", "0.7")
        monkeypatch.setenv("CACHE_ENABLED", "false")

        s = Settings()  # type: ignore[call-arg]
        assert s.openai_api_key.get_secret_value() == "sk-from-env"
        assert s.openai_model == "gpt-4o-mini"
        assert s.llm_temperature == 0.7
        assert s.cache_enabled is False

    def test_missing_api_key_raises(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        # Also prevent .env file from being read by setting a non-existent path
        with pytest.raises(Exception):  # noqa: B017
            Settings(_env_file="/nonexistent/.env")  # type: ignore[call-arg]
