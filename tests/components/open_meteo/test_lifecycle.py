"""Tests for the Open-Meteo integration lifecycle."""

from datetime import timedelta
from unittest.mock import AsyncMock

from open_meteo import OpenMeteoConnectionError
import pytest

from homeassistant.components.open_meteo.const import CONF_FORECAST_DAYS, DOMAIN
from homeassistant.components.weather import (
    DOMAIN as WEATHER_DOMAIN,
    SERVICE_GET_FORECASTS,
)
from homeassistant.config_entries import ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, CONF_ZONE
from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from tests.common import MockConfigEntry, async_fire_time_changed


@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_forecast_days_restored_on_startup(
    hass: HomeAssistant,
    mock_open_meteo: AsyncMock,
) -> None:
    """Test that a previously saved forecast limit is restored on startup."""

    config_entry = MockConfigEntry(
        title="Home",
        domain=DOMAIN,
        data={CONF_ZONE: "zone.home"},
        options={CONF_FORECAST_DAYS: "3"},
        unique_id="zone.home",
    )
    config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    assert config_entry.state is ConfigEntryState.LOADED
    assert config_entry.options == {CONF_FORECAST_DAYS: "3"}

    response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.home",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )

    forecasts = response["weather.home"]["forecast"]
    assert len(forecasts) == 3


@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_forecast_days_multiple_entries(
    hass: HomeAssistant,
    mock_open_meteo: AsyncMock,
) -> None:
    """Test that different config entries have independent forecast limits."""

    hass.states.async_set(
        "zone.work",
        "0",
        {
            "latitude": 51.5074,
            "longitude": -0.1278,
            "radius": 100,
            "friendly_name": "Work",
        },
    )

    home_entry = MockConfigEntry(
        title="Home",
        domain=DOMAIN,
        data={CONF_ZONE: "zone.home"},
        options={CONF_FORECAST_DAYS: "3"},
        unique_id="zone.home",
    )

    work_entry = MockConfigEntry(
        title="Work",
        domain=DOMAIN,
        data={CONF_ZONE: "zone.work"},
        options={CONF_FORECAST_DAYS: "all"},
        unique_id="zone.work",
    )

    home_entry.add_to_hass(hass)
    work_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(home_entry.entry_id)
    await hass.async_block_till_done()

    assert home_entry.state is ConfigEntryState.LOADED
    assert work_entry.state is ConfigEntryState.LOADED

    home_response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.home",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )

    work_response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.work",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )

    home_forecasts = home_response["weather.home"]["forecast"]
    work_forecasts = work_response["weather.work"]["forecast"]

    assert len(home_forecasts) == 3
    assert len(work_forecasts) == 7


@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_reload_failure(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_open_meteo: AsyncMock,
) -> None:
    """Test that a connection failure during reload triggers a setup retry."""

    mock_config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED

    mock_open_meteo.forecast.side_effect = OpenMeteoConnectionError

    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY

    assert mock_config_entry.data == {CONF_ZONE: "zone.home"}
    assert mock_config_entry.options == {}


@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_reload_recovery(
    hass: HomeAssistant,
    mock_config_entry: MockConfigEntry,
    mock_open_meteo: AsyncMock,
) -> None:
    """Test that the integration recovers when the external API becomes available."""

    mock_config_entry.add_to_hass(hass)

    assert await hass.config_entries.async_setup(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED

    mock_open_meteo.forecast.side_effect = OpenMeteoConnectionError

    await hass.config_entries.async_reload(mock_config_entry.entry_id)
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.SETUP_RETRY

    mock_open_meteo.forecast.side_effect = None

    async_fire_time_changed(
        hass,
        dt_util.utcnow() + timedelta(seconds=60),
    )
    await hass.async_block_till_done()

    assert mock_config_entry.state is ConfigEntryState.LOADED

    response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.home",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )

    forecasts = response["weather.home"]["forecast"]
    assert forecasts
