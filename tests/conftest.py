import pytest

from devpulse.settings import _ENV_KEYS


@pytest.fixture(autouse=True)
def _isolate_settings_env(monkeypatch):
    # Real environment variables override .env; keep the developer's shell out of tests.
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
