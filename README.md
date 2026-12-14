# TFT Auto Accept for Teamfight Tactics

> [!WARNING]
> **v1.0 installer** — On 14 December 2026, McAfee Scanner flagged both identical installer downloads as `Ti!2F6FF4BC824C` on [VirusTotal (1/60)](https://www.virustotal.com/gui/file/2f6ff4bc824ce9d04c80aa076b7c2f930eab02d53b2fd370b8baddce3fefb8a6). The cause is unresolved. Avoid running the installer pending review. The [ZIP report (0/60)](https://www.virustotal.com/gui/file/4c29f0db80a4180ae4806a97d3ff4d08719cbb51f8853313f8e9b06edc646fb1) does not cover every file inside the archive.

[![Download latest Windows installer (x64)](download.svg)](https://github.com/AotoWR2/TFT-Auto-Accept/releases/latest/download/TFTQueue-Setup-x64.exe)

[Code signing policy](SIGNING.md) · [MIT license](LICENSE) · [Verify your download](https://aotowr2.github.io/TFT-Auto-Accept/#verify) · [Scan history and VirusTotal links](SECURITY.md) · [Windows builds](https://github.com/AotoWR2/TFT-Auto-Accept/actions/workflows/windows.yml)

**TFT Queue** is a free Windows tool that automatically accepts matches in the standalone Teamfight Tactics client. You join the queue yourself. When a match is found, the tool checks the local TFT log, finds your captured Accept button on screen and clicks it if you’ve enabled automatic clicks.

[Website and setup guide](https://aotowr2.github.io/TFT-Auto-Accept/) · [Latest release](https://github.com/AotoWR2/TFT-Auto-Accept/releases/latest) · [FAQ](#faq)

![TFT Queue 1.0 on first launch](preview.png)

## Install on Windows 10 or 11 x64

Use the download button above for the latest Windows installer. Setup installs for the current Windows user with a Start menu entry and optional desktop shortcut. Python is bundled. The executable is unsigned.

For portable use, extract the portable ZIP from the [latest release](https://github.com/AotoWR2/TFT-Auto-Accept/releases/latest) completely. Keep the executable beside its `_internal` folder. Exit any older copy from the tray first. Both editions share the same local settings.

## First queue

Select **?** or press **F1** for the four-step illustrated guide. Its second page shows the capture area, then your own saved button once configured.

![Button selection example](guide-preview.png)

1. Keep TFT visible. Choose **Capture Accept on next queue pop** and queue manually.
2. Drag a rectangle around Accept on the frozen screenshot, including the text and border. The real queue timer continues. Accept the first match yourself.
3. Enable **Auto-accept** with **Test mode** checked. Look for `TEST: Accept located` during the next queue pop. You still need to accept manually.
4. Switch monitoring off, uncheck Test mode and switch monitoring on again to allow clicks. Activity reports whether TFT confirmed acceptance.

**F8** captures a visible TFT window while monitoring is off. **F9** stops monitoring. Closing the window hides it in the tray. Use **Quit** to exit. Each launch starts inactive with Test mode enabled.

## FAQ

### Does TFT auto accept work with the standalone client?

Yes. TFT Queue reads the standalone client’s local log. It doesn’t support the League of Legends client.

### Can I try it without automatic clicks?

Yes. Leave Test mode checked and enable Auto-accept. The Activity panel reports when it finds the button. You still need to accept the match yourself.

### Does TFT need to stay in the foreground?

TFT can be visible without focus. Minimized and fully covered windows are unreliable. Keep TFT visible and the desktop unlocked for best results.

### Do I need Python?

The Windows installer and portable ZIP include Python. You only need to install Python separately to run or build from source.

## Limitations and data

- Keep TFT visible and the desktop unlocked. Restoring a minimized window can fail. The app can take focus and move your mouse. Run both apps with normal permissions where possible.
- Capture the button on each PC. Repeat after changing language, UI scale or appearance if detection fails. Each attempt requires a stable visual match. The tool rechecks the log and button during hover. It retries only while Accept remains visible and stable, until half a second before the reported deadline (9.5 seconds maximum). If the pointer moves, the tool re-aims once after verification and skips the press if it still misses. Holding mouse buttons or modifier keys pauses input. A fresh confirmation or cancellation stops retries. If the confirmation line is missing, Windows OCR checks the central popup area locally for an explicit accepted message in English, German, French or Spanish. Recognition depends on installed OCR languages and the actual wording. Disappearance alone never counts as success. A fresh log event is still required to start monitoring a popup.
- The default log is `%LOCALAPPDATA%\TFT\Saved\Logs\TFT.log`. Use **Choose TFT log** if needed. No Riot API credentials are required.
- The capture, preferences and diagnostics stay under `%LOCALAPPDATA%\TFTQueue`. Clear empties the visible activity list. Uninstall through Windows Settings → Apps. Remove the settings folder separately to reset the profile.
- This is an unofficial project with no Riot Games endorsement. Check [Riot's terms](https://www.riotgames.com/en/terms-of-service) before using automation.

## v1.1 safety checks

The current source requires a valid Riot signature and matching executable metadata for TFT. It checks these through Windows PowerShell with profiles disabled. Verification may take a moment after TFT starts or updates. If Windows cannot verify the client, the app waits without clicking. A renamed or unsigned client is unsupported.

Use a local .log file. The monitor accepts only fresh standalone lobby messages for a new popup. Corrupt settings or invalid button images may require a new capture. Window overlays can prevent detection. The app checks for overlap before and after reading client pixels and can fall back to a window-only image. Keep unrelated windows off the client during setup. Press F9 to stop.

## Run and build from source

Use Windows x64, Python 3.12 x64 with the Python launcher, and PowerShell. Run `./run.ps1` to create the virtual environment, install dependencies and start the app.

Run the suite with `./.venv/Scripts/python.exe -m unittest discover -s tests -v`. The tests use simulated logs and mocked mouse input.

To build both downloads, install Inno Setup 6 and run `./build.ps1`. The script runs the tests, bundles the app with PyInstaller and generates the installer and portable ZIP in `dist/`. For releases, follow the [security and publishing instructions](SECURITY.md#maintainers). The workflow checks both downloads and prepares a draft for review.

## Background use

The tool requests restoration and foreground focus on a fresh ready check. If TFT is visible without focus, it scans the visible client area and checks that TFT owns the target. For a covered window it tries a window-only capture. Both background paths send messages only to the TFT window. Activity includes scan numbers, elapsed time and capture mode. The expected button size is checked first, with periodic full searches across all scales. Activity labels this as “TFT window (background)”. The game may return a blank image or ignore window messages. A minimized client still has to restore. Keep TFT visible for the most reliable operation.

Live tests of the same queue logic in v0.9 confirmed acceptance while TFT was visible without focus. In the covered-window test, TFT became visible before acceptance. Acceptance while fully covered or minimized remains unverified.

## License and third-party software

The [MIT license](LICENSE) covers original TFT Queue code. Third-party components and Riot Games assets and trademarks remain subject to their own terms.

The Windows packages include dependency notices and license texts in the `licenses` folder. These apply to their respective components.
