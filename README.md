# Frahm Amplifier for Home Assistant

[Português (Brasil)](docs/README.pt-BR.md) · [Release notes](CHANGELOG.md)

An **unofficial community integration** for the Frahm SLIM 4500 IoT. It adds a local media player and a theme-aware Lovelace card. This project is independent of Frahm, Tuya, and Home Assistant.

![Frahm dashboard card in Home Assistant](docs/images/frahm-card.png)

## Compatibility

- Home Assistant Core 2026.12.2 or newer. Development hardware testing used Home Assistant OS and a Frahm SLIM 4500 IoT with Tuya LAN protocol 3.4.
- Home Assistant needs LAN access to the amplifier on TCP 6668. The integration uses UDP broadcasts on ports 6666, 6667, and 7000 to recover a changed IP address.
- You need the amplifier's private LAN address, Tuya device ID, and local key. Obtain the credentials from your own Tuya setup, for example through [TinyTuya's documented key retrieval](https://github.com/jasonacox/tinytuya#setup-wizard---getting-local-keys). The integration uses no cloud API at runtime. The device's behavior with WAN access blocked after a cold boot has not been verified.

## Installation

**Marketplace / HACS custom repository.** After the repository is published, add `WillianContrimas/Frahm-HA` as an **Integration** custom repository and install Frahm Amplifier. Catalog availability depends on approval of the listing.

**Manual installation.** Copy the complete `custom_components/frahm_amp` folder to `<config>/custom_components/frahm_amp` and restart Home Assistant. Include the `frontend`, `brand`, and `translations` folders.

Go to **Settings → Devices & services → Add integration → Frahm Amplifier**. Enter the LAN address, device ID, and local key. Setup validates the credentials with a LAN status read. To change a known address, use **Reconfigure** on the existing entry.

Existing development installations use the same domain and entity registry. If the version picker treats v0.1.0 as older than a development build, use the manual replacement procedure for this transition. Keep your existing integration entry.

## Dashboard card

The integration installs and updates the card file. In **Settings → Dashboards → Resources**, add the URL below as a **JavaScript module**. If you used a development copy under `/local/`, edit the existing resource URL to this one. Refresh the dashboard after an upgrade.

```text
/frahm_amp/frahm-amplifier-card.js
```

Add **Frahm Amplifier** and pick your entity in the visual editor. Alternatively, use YAML with your actual entity ID.

```yaml
type: custom:frahm-amplifier-card
entity: media_player.frahm_4500_iot
```

An existing `logo_url` option can still point to a privately supplied reference image. The public distribution uses an original community icon and carries no manufacturer artwork.

## Controls and limitations

| Feature | Support |
| --- | --- |
| Power | On, standby, and reported power state |
| Inputs | Bluetooth, AUX, Optical, FM, USB. USB requires readable media. |
| Volume | Relative steps and an estimated 0–30 level after manual synchronization |
| Mute | Toggle action. The amplifier does not reliably report audible mute state. |
| EQ | The **EQ** button advances one preset. The amplifier does not report the active preset. |
| SD and playback | LAN commands still require hardware verification on this model. |

To synchronize, open the card gear, enter the physical amplifier's current volume (0–30), and select **Synchronize**. This sends no volume command. Once synchronized, the slider and step buttons use the same estimate. Re-synchronize after volume changes made outside Home Assistant. An uncertain write clears the estimate. The settings also let you configure a maximum and command interval. An unknown estimate keeps relative steps available, except an upward step under a custom maximum below 30.

## Connection settings and support

In **Settings → Devices & services → Frahm Amplifier → Configure**, choose default polling or persistent event-driven mode. In persistent mode, set the polling interval to `0` to rely on unsolicited updates, on-demand reads, and the idle heartbeat. Start with the 12-second heartbeat. If an external change does not reach Home Assistant, enable an occasional status poll. Both modes retry failed reads with backoff and can rediscover a changed address.

Before reporting connectivity problems, collect a short debug log for `custom_components.frahm_amp`. Remove device IDs, addresses, local keys, and credentials before sharing. To compare audible network noise, keep amplifier settings fixed and compare five-second polling, persistent five-second polling, and persistent mode with polling disabled. Frahm logs include UTC timestamps and Tuya frame direction and command IDs. Keep TinyTuya packet debugging off.

For diagnostics from a separate LAN computer, install TinyTuya and run `python read_frahm_dps.py --host <LAN-address> --device-id <Tuya-device-ID>`. Enter your key at the prompt. The script keeps it in memory for that run. Suspend other local Tuya clients during the test and use Enter for read-only snapshots. The explicitly named `test` commands send a single device write.

See [release preparation](docs/RELEASING.md), [release notes](CHANGELOG.md), and the [MIT license](LICENSE). TinyTuya is an independently distributed MIT dependency. Brand and product names belong to their respective owners.
