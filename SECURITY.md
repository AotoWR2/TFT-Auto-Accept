# Verifying TFT Queue

> [!WARNING]
> **v1.0 installer** — On 14 December 2026, McAfee Scanner flagged both identical installer downloads as `Ti!2F6FF4BC824C` on [VirusTotal (1/60)](https://www.virustotal.com/gui/file/2f6ff4bc824ce9d04c80aa076b7c2f930eab02d53b2fd370b8baddce3fefb8a6). The cause is unresolved. Avoid running the installer pending review. The [ZIP report (0/60)](https://www.virustotal.com/gui/file/4c29f0db80a4180ae4806a97d3ff4d08719cbb51f8853313f8e9b06edc646fb1) does not cover every file inside the archive.

Use the [official release](https://github.com/AotoWR2/TFT-Auto-Accept/releases/latest) and scan the downloaded file with your antivirus before opening it. Keep Windows security protections enabled. TFT Queue can read local log files, capture the screen, move the pointer and click. Only run software you trust.

## Check the downloaded bytes

Use [Verify your download](https://aotowr2.github.io/TFT-Auto-Accept/#verify) for the latest release. The page requests public release information from GitHub and computes SHA-256 inside your browser. The file stays on your computer. VirusTotal links look up the published digest and do not submit your file.

Alternatively run this in PowerShell in your Downloads folder, replacing the name if necessary.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\TFTQueue-Setup-x64.exe
```

Compare the entire value against the SHA-256 digest on GitHub for that exact version. If it differs, do not run it. A match establishes file identity. It cannot establish that the program is safe or authorized by Riot.

## Original v1.0 release

Microsoft Defender found no threats in these two files or the verified extracted portable folder on 14 December 2026. Both public installer names have the same digest. The original Windows binaries are unsigned and were built locally before GitHub Actions was added. Later test builds have different digests.

| Download | SHA-256 and VirusTotal lookup |
| --- | --- |
| Installer | [`2f6ff4bc824ce9d04c80aa076b7c2f930eab02d53b2fd370b8baddce3fefb8a6`](https://www.virustotal.com/gui/file/2f6ff4bc824ce9d04c80aa076b7c2f930eab02d53b2fd370b8baddce3fefb8a6) |
| Portable ZIP | [`4c29f0db80a4180ae4806a97d3ff4d08719cbb51f8853313f8e9b06edc646fb1`](https://www.virustotal.com/gui/file/4c29f0db80a4180ae4806a97d3ff4d08719cbb51f8853313f8e9b06edc646fb1) |

A lookup can return no report. Detection results can change over time and no scanner can guarantee safety.

## GitHub-built downloads

The [Windows workflow](https://github.com/AotoWR2/TFT-Auto-Accept/actions/workflows/windows.yml) runs tests, builds the installer and portable ZIP and checks that the packaged guide opens. ClamAV scans the installer, ZIP and extracted portable files in a separate offline container. Main and release tag pushes produce [GitHub attestations](https://github.com/AotoWR2/TFT-Auto-Accept/attestations). Verify a workflow-built file using GitHub CLI.

```powershell
gh attestation verify .\TFTQueue-Setup-x64.exe --repo AotoWR2/TFT-Auto-Accept --signer-workflow AotoWR2/TFT-Auto-Accept/.github/workflows/windows.yml
```

Check the source commit against the release tag. Attestations record build origin. They do not provide Windows Authenticode signing.

See the [Code signing policy](SIGNING.md) and [future SignPath setup](security/signpath/README.md).

## Maintainers

- Store a valid [VirusTotal API key](https://docs.virustotal.com/reference/public-vs-premium-api) in the Actions repository secret `VT_API_KEY`. Respect the license and quota. Public submissions can be shared with security partners. Only tag files intended for public distribution.
- To scan the existing v1.0 binaries, run the Windows workflow from main with **scan_v1** selected. The workflow checks both SHA-256 values against [the original manifest](security/v1.0.sha256) before submission. No published assets are overwritten.
- Update the app, packaging version and release notes together before pushing a new matching version tag such as `v1.1`. The workflow submits the installer and ZIP to VirusTotal on a version tag push. Pull requests and ordinary main builds do not submit files.
- Missing credentials, failed checks, timeouts, mismatched hashes, empty results or any malicious or suspicious verdict block the automated draft. Review scan results, tag, artifact attestations and release notes before manually publishing. Keep the stable installer name. Manual releases outside this workflow bypass these checks.
- When changing Python dependencies, regenerate `requirements-build.lock` with reviewed SHA-256 hashes for Windows x64 Python 3.12 wheels, including the build tools and transitive dependencies.

## Report an issue

Please avoid posting secrets, personal logs or screenshots containing account information in public issues. For a suspected malicious download, include the release tag, file digest and scanner result.

## Building v1.1

Use a clean project directory with Python 3.12 x64 and Inno Setup 6. The build hashes each staged file, compiles the corresponding checks into Setup and checks the portable archive against the staged files. These checks detect packaging errors and corruption. They cannot authenticate the publisher of an unsigned installer.

The default build is unsigned. To sign locally, use a trusted code-signing certificate with a private key in the Windows personal certificate store and the timestamp URL supplied by its provider.

```powershell
./build.ps1 -SigningThumbprint $thumbprint -TimestampServer $timestampUrl
```

With those options the build requires valid timestamped Authenticode signatures on the application and installer. Keep private keys outside the repository. The hosted build currently uses GitHub provenance only.

Before publishing, validate the candidate against a real TFT ready check in Test mode and review scan results. The warning for the original v1.0 installer remains unresolved.
