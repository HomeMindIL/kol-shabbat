"""Shared fixtures. The Home Assistant tests need pytest-homeassistant-custom-component."""

import pytest

try:
    import pytest_homeassistant_custom_component  # noqa: F401

    HAS_HA = True
except ImportError:  # engine tests still run without Home Assistant
    HAS_HA = False

if HAS_HA:

    @pytest.fixture(autouse=True)
    def auto_enable_custom_integrations(enable_custom_integrations):
        yield
