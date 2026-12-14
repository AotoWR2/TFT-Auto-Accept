# Code signing policy

**TFT Queue 1.1 is unsigned.** No SignPath certificate or endorsement is claimed. GitHub build attestations record the source and build workflow. They do not authenticate a Windows publisher.

## Responsibilities

[AotoWR2](https://github.com/AotoWR2) is the author, reviewer of external changes, and release approver. Contributors submit changes through pull requests. The maintainer reviews source, build scripts, dependency changes and packaging before release. Anyone with signing responsibilities must use multi-factor authentication on GitHub and SignPath.

## Signing scope

Only the project's own TFTQueue.exe and TFTQueue-Setup-x64.exe are eligible for a signing request. Dependencies retain their original licenses and signatures. Each request must be tied to a reviewed tag and a verifiable GitHub Actions build. The approver must check the commit, product, version, file names and scan results before manually approving signing. The final installer and portable ZIP must be checked again after packaging. Do not silently replace published assets.

If the project is accepted, the intended signing service is [SignPath.io](https://about.signpath.io/) through [SignPath Foundation](https://signpath.org/). This policy will identify the actual certificate provider when the first signed release is available.

## Privacy policy

TFT Queue reads the selected local game log and processes images and optional Windows OCR locally. The app can bring the client forward, move the pointer and click. The app has no analytics or file upload feature. It saves the selected button crop, settings and diagnostics in `%LOCALAPPDATA%\TFTQueue`. Windows may contact certificate services to validate Riot's signature. See the [Microsoft Privacy Statement](https://privacy.microsoft.com/privacystatement).

The [website](https://aotowr2.github.io/TFT-Auto-Accept/) uses GitHub Pages and fetches public release metadata from GitHub. Selected files are hashed locally in the browser. The release workflow submits public release candidates to VirusTotal, where samples may be shared with security partners. Report links open VirusTotal using the public release hashes. See [GitHub privacy](https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement) and [VirusTotal privacy](https://cloud.google.com/terms/secops/privacy-notice).

## Installation and removal

Setup installs under the current Windows account, creates a Start menu entry and offers a desktop shortcut. The portable ZIP needs no installation. Quit from the tray before uninstalling via Windows Settings → Apps or removing the portable folder. Settings remain until you remove the data folder above.

See [Security and verification](SECURITY.md) for checksums, build provenance, and known issues.
