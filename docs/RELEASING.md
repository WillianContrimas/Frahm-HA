# Release and Marketplace review

Source repository: `WillianContrimas/Frahm-HA`. Maintainer: `@WillianContrimas`.

Suggested GitHub description: **Unofficial local Home Assistant integration and dashboard card for the Frahm SLIM 4500 IoT amplifier.**

GitHub topics: `home-assistant`, `home-assistant-integration`, `hacs`, `frahm`, `tuya`, `lovelace`. Keep Issues enabled.

## Before publication

1. Obtain explicit owner approval. Publish from a clean initial Git history containing only the reviewed public files. This workspace arrived without a Git repository. A separate clone, remote, backup, or chat history is outside this audit.
2. Keep `.private/`, hardware snapshots, Home Assistant storage, keys, account tokens and diagnostic logs out of commits and release assets. The earlier Tuya key was shared during diagnosis. Treat it as disclosed and replace it separately if desired.
3. Confirm the chosen copyright attribution in `LICENSE`. TinyTuya is MIT and is installed as an external dependency. The card keeps a private logo option. The shipped project artwork is original.
4. Run the [HACS action](https://www.hacs.xyz/docs/publish/action/) without ignores, Hassfest, and the test job. Verify installation, updates, UI setup, and the bundled dashboard module on Home Assistant Core 2026.12.2. Check the relative and synchronized volume controls, approved inputs, mute, network recovery and card refresh.
5. After those checks pass, create the full GitHub release `v0.1.0` using [CHANGELOG.md](../CHANGELOG.md). Keep the manifest version aligned.

## Catalog submission draft

- Target `hacs/default`, file `integration`, on a new branch from the upstream default branch.
- Insert `"WillianContrimas/Frahm-HA"` in the sorted JSON list. The card ships in the integration, so one integration listing suffices.
- Proposed PR title: **Add Frahm Amplifier integration**.
- Proposed summary: **Unofficial local Tuya 3.4 control for the Frahm SLIM 4500 IoT. Includes a bundled theme-aware media player card and persisted estimated volume.**
- Use the [current upstream PR template](https://github.com/hacs/default/blob/master/.github/PULL_REQUEST_TEMPLATE.md). Leave all unverified checks unchecked. Add the public release URL and links to the passing HACS and Hassfest runs when they exist. Do not request a review.

[Marketplace publishing guide](https://contributors.home-assistant.io/marketplace/guides/integrations/) · [Catalog inclusion checklist](https://www.hacs.xyz/docs/publish/include/)
