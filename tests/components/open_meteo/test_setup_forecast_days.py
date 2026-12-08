"""Tests for forecast day selection during initial setup."""

from unittest.mock import AsyncMock

import pytest

from homeassistant.components.open_meteo.const import CONF_FORECAST_DAYS, DOMAIN
from homeassistant.components.weather import (
    DOMAIN as WEATHER_DOMAIN,
    SERVICE_GET_FORECASTS,
)
from homeassistant.components.zone import ENTITY_ID_HOME
from homeassistant.config_entries import SOURCE_USER
from homeassistant.const import ATTR_ENTITY_ID, CONF_ZONE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType


@pytest.mark.parametrize(
    ("forecast_days", "expected_count"),
    [
        pytest.param("3", 3, id="three-days"),
        pytest.param("5", 5, id="five-days"),
    ],
)
@pytest.mark.freeze_time("2021-11-24T03:00:00+00:00")
async def test_initial_setup_forecast_days_service(
    hass: HomeAssistant,
    mock_open_meteo: AsyncMock,
    forecast_days: str,
    expected_count: int,
) -> None:
    """Test that the forecast limit selected during setup affects daily output."""

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_USER},
    )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        user_input={
            CONF_ZONE: ENTITY_ID_HOME,
            CONF_FORECAST_DAYS: forecast_days,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY

    config_entry = result["result"]

    assert config_entry.data == {CONF_ZONE: ENTITY_ID_HOME}
    assert config_entry.options == {CONF_FORECAST_DAYS: forecast_days}

    await hass.async_block_till_done()

    response = await hass.services.async_call(
        WEATHER_DOMAIN,
        SERVICE_GET_FORECASTS,
        {
            ATTR_ENTITY_ID: "weather.test_home",
            "type": "daily",
        },
        blocking=True,
        return_response=True,
    )

    forecasts = response["weather.test_home"]["forecast"]

    assert len(forecasts) == expected_count
