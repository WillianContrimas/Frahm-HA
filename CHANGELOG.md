# Changelog

## v0.1.1

- Use plain model text and a generic audio icon on the dashboard card. Older card configurations with a custom logo now display the standard header.

## v0.1.0

Initial public release candidate of the unofficial Frahm 4500 IoT integration.

- Configure the amplifier in the Home Assistant UI using a LAN address, device ID, and local key.
- Control power, relative volume, mute toggle, Bluetooth, AUX, Optical, FM, and USB over the local network.
- Synchronize the estimated volume on the native 0–30 scale. The estimate and volume settings persist across Home Assistant restarts.
- Choose polling or persistent event-driven mode. The latter supports unsolicited updates, configurable idle heartbeat, and optional periodic polling.
- Use the theme-aware Frahm dashboard card bundled with the integration.
- Press **EQ** to advance the amplifier's equalizer preset.

SD selection and playback commands remain unverified. The amplifier does not reliably report the audible mute state or identify the active EQ preset.

Existing development installations keep the same integration domain and configuration entry. The public version numbering starts at v0.1.0. If your development install reports a higher version, use the manual replacement steps in the README for the first public upgrade.
