# TFT Queue 1.1

This Windows release checks the TFT client's Riot signature and executable metadata before interacting with the window. It also checks for overlapping windows during capture, validates saved button images and ignores malformed or unrelated queue messages.

## Install or upgrade

Quit TFT Queue from the tray before upgrading. Choose **TFTQueue-Setup-x64.exe** for a per-user installation or extract the entire **TFTQueue-1.1-portable-x64.zip**. Both editions require Windows 10 or 11 x64. Keep Windows PowerShell available for signature checks.

Open the guide with **F1** and try **Test mode** first. If your previous capture fails validation, capture Accept again. Keep TFT visible. Covered or minimized windows can still fail. Press **F9** to stop monitoring.

## Security and verification

The Windows files are unsigned. The installer verifies the SHA-256 digest of each installed file. Check the release manifest and scan reports before running the app. A scan cannot guarantee safety. The v1.0 installer warning remains unresolved and applies to a different file.

[Code signing policy](https://github.com/AotoWR2/TFT-Auto-Accept/blob/main/SIGNING.md) · [Verification instructions](https://github.com/AotoWR2/TFT-Auto-Accept/blob/main/SECURITY.md) · [MIT license](https://github.com/AotoWR2/TFT-Auto-Accept/blob/v1.1/LICENSE)

TFT Queue is an independent project. Riot Games has not approved this automation. Use may carry account risk. Review [Riot’s terms](https://www.riotgames.com/en/terms-of-service) before using it.
