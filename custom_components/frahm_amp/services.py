"""Register Frahm media-player actions."""

import probatio

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import config_validation as cv, service

from .const import DOMAIN


@callback
def async_setup_services(hass: HomeAssistant) -> None:
    for name, fields in (
        ("synchronize_volume", ("level",)),
        ("configure_volume", ("limit", "delay_ms")),
        ("invalidate_volume", ()),
        ("toggle_mute", ()),
        ("cycle_eq", ()),
    ):
        service.async_register_platform_entity_service(
            hass, DOMAIN, name, entity_domain="media_player", func=f"async_{name}",
            schema={probatio.Required(field): cv.positive_int for field in fields},
        )
