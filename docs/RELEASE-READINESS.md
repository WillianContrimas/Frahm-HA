# v0.1.0 release readiness

**Status: local candidate prepared. Publication and Marketplace submission are pending owner approval, CI results, and a live bundle check.**

| Area | Status |
| --- | --- |
| Public identity | Proposed repository `WillianContrimas/Frahm-HA`; maintainer `@WillianContrimas`. The MIT notice credits Frahm HA contributors. |
| Marketplace package | One `custom_components/frahm_amp` package. Manifest and launch version are 0.1.0. Bundled JavaScript, locale files, and original artwork ship with it. |
| Documentation | English and Brazilian Portuguese setup, dashboard migration, control limits, and connection troubleshooting. |
| Local validation | 8 Python tests passed, 2 Home Assistant Core tests skipped because the local environment lacks compatible Core, and 6 Node card tests passed. Python compilation and the diagnostic CLI help also passed. |
| Hosted validation | HACS and Hassfest workflows are configured without ignores. Hosted runs still need the repository. Core-import and setup smoke tests are part of the test job. |
| Verified hardware | Local power, relative volume and manual 0–30 synchronization, mute toggle, EQ preset cycling, and Bluetooth/AUX/Optical/FM/USB selection. |
| Pending hardware | SD selection, playback, direct EQ preset selection, and stable mute-state reporting. |
| Runtime check | Confirm installation, the bundled resource route, updating the existing card, authentication, and state recovery on a live Home Assistant instance before publishing. |
| Credentials and Git | No Git repository or history was present in the inspected workspace. The review archive is built from an explicit public allowlist. Private captures, obsolete metadata, and the reference artwork are quarantined outside that allowlist. The diagnostic script takes device information at runtime. |
| Submission | Proposed title, scope, metadata and checklist in [RELEASING.md](RELEASING.md). No push, release, or external PR was made. |

The v0.1.0 package includes the verified EQ cycle command. SD and named preset selection still require compatible LAN commands before they can be exposed for this model.
