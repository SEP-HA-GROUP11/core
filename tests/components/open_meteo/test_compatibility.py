"""Compatibility tests for legacy Open-Meteo config entries (QS1)."""

from unittest.mock import AsyncMock

import pytest

from homeassistant.components.open_meteo.const import CONF_FORECAST_DAYS, DOMAIN
from homeassistant.components.weather import (
    DOMAIN as WEATHER_DOMAIN,
    SERVICE_GET_FORECASTS,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, CONF_ZONE
from homeassistant.core import HomeAssistant

from tests.common import MockConfigEntry


@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_legacy_entry_without_forecast_days_option(
    hass: HomeAssistant,
    mock_open_meteo: AsyncMock,
) -> None:
    """Test that a legacy entry without options loads and returns full forecasts."""
    legacy_entry = MockConfigEntry(
        title="Home",
        domain=DOMAIN,
        data={CONF_ZONE: "zone.home"},
        options={},
        unique_id="zone.home",
    )
    legacy_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(legacy_entry.entry_id)
    await hass.async_block_till_done()

    assert legacy_entry.state is ConfigEntryState.LOADED
    assert legacy_entry.version == 1
    assert legacy_entry.data == {CONF_ZONE: "zone.home"}
    assert legacy_entry.options == {}

    daily_response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.home",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )
    hourly_response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.home",
            "type": "hourly",
        },
        blocking=True,
        return_response=True,
    )

    daily_forecasts = daily_response["weather.home"]["forecast"]
    hourly_forecasts = hourly_response["weather.home"]["forecast"]

    assert len(daily_forecasts) == 7
    assert len(hourly_forecasts) > 0
    assert CONF_FORECAST_DAYS not in legacy_entry.options

@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_legacy_entry_matches_explicit_all_option(
    hass: HomeAssistant,
    mock_open_meteo: AsyncMock,
) -> None:
    """Test that a legacy entry with no option matches explicit 'all' forecast output."""
    hass.states.async_set(
        "zone.explicit_all",
        "0",
        {
            "latitude": 51.5074,
            "longitude": -0.1278,
            "radius": 100,
            "friendly_name": "Explicit All",
        },
    )

    legacy_entry = MockConfigEntry(
        title="Home",
        domain=DOMAIN,
        data={CONF_ZONE: "zone.home"},
        options={},
        unique_id="zone.home",
    )
    explicit_all_entry = MockConfigEntry(
        title="Explicit All",
        domain=DOMAIN,
        data={CONF_ZONE: "zone.explicit_all"},
        options={CONF_FORECAST_DAYS: "all"},
        unique_id="zone.explicit_all",
    )

    legacy_entry.add_to_hass(hass)
    explicit_all_entry.add_to_hass(hass)

    if legacy_entry.state is ConfigEntryState.NOT_LOADED:
        assert await hass.config_entries.async_setup(legacy_entry.entry_id)
    if explicit_all_entry.state is ConfigEntryState.NOT_LOADED:
        assert await hass.config_entries.async_setup(explicit_all_entry.entry_id)
    await hass.async_block_till_done()

    assert legacy_entry.state is ConfigEntryState.LOADED
    assert explicit_all_entry.state is ConfigEntryState.LOADED

    legacy_daily = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.home",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )
    explicit_daily = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.explicit_all",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )

    assert (
        legacy_daily["weather.home"]["forecast"]
        == explicit_daily["weather.explicit_all"]["forecast"]
    )
    assert legacy_entry.version == 1
    assert legacy_entry.data == {CONF_ZONE: "zone.home"}
    assert legacy_entry.options == {}
