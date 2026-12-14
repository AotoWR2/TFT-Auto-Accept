# TFT Queue 1.0

> [!WARNING]
> **v1.0 installer** — On 14 December 2026, McAfee Scanner flagged both identical installer downloads as `Ti!2F6FF4BC824C` on [VirusTotal (1/60)](https://www.virustotal.com/gui/file/2f6ff4bc824ce9d04c80aa076b7c2f930eab02d53b2fd370b8baddce3fefb8a6). The cause is unresolved. Avoid running the installer pending review. The [ZIP report (0/60)](https://www.virustotal.com/gui/file/4c29f0db80a4180ae4806a97d3ff4d08719cbb51f8853313f8e9b06edc646fb1) does not cover every file inside the archive.

TFT Queue watches the standalone TFT client’s local log for a queue pop, finds your captured Accept button and checks whether the match was accepted. This release packages the queue behavior tested in v0.9.

## Windows 10 and 11 x64

Quit any older copy from the system tray first. Your saved capture and settings carry over on the same PC.

- **TFTQueue-1.0-Setup-x64.exe** installs for your Windows account and adds a Start menu entry.
- **TFTQueue-1.0-portable-x64.zip** runs without installation. Extract the whole ZIP and open TFTQueue.exe.
- **SHA256SUMS.txt** lists the checksums for both downloads.

Both editions include Python. The executables are unsigned, so Windows may show a warning.

## First use

Press **F1** for the illustrated guide. Capture Accept on your own PC and try Test mode before allowing clicks. Monitoring starts off and Test mode starts enabled each time you launch. Press **F9** to stop monitoring.

Keep TFT visible for best results. The app can bring TFT forward and move the pointer. In live testing, TFT accepted without focus after becoming visible. Fully covered and minimized operation remains unreliable.

This is an unofficial tool. Review Riot’s terms before using automation.
