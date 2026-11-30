import pytest


@pytest.fixture(autouse=True)
def internal_service_settings(monkeypatch):
    monkeypatch.setenv('AI_SERVICE_JWT_KEY', 'ab' * 32)
    monkeypatch.setenv('LANGSMITH_TRACING', 'false')
