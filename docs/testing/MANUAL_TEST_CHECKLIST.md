# Manual test checklist

For the project owner at checkpoints. The orchestrator copies the relevant section into `docs/plan/checkpoints/H<n>.md` with download links. Mark each step Pass or Fail, and add a note for every Fail.

Steps marked (lab) are guided by `python3 tools/transfer-lab/device_campaign.py --checkpoint H<n>`. It prompts for each physical action, collects traces and diagnostics from every device over adb and `wdt-cli`, and fills in the expected results it can check by itself. Every transfer in these steps must end verified, with no duplicate or partial files left in the destination (`.wdtpart` files are allowed only while a transfer is paused).

Devices: Xperia M2 (Android 4.4.4, legacy APK), a modern Android phone (modern APK), optionally a tablet, ThinkPad (Windows 11), Workstation (Debian 13, KDE Plasma, Wayland).

## H1: phones (about 45 minutes)

| # | Step | Expected | Pass/Fail | Note |
|---|---|---|---|---|
| 1.1 | Install the legacy APK on the Xperia M2 and the modern APK on the modern phone. Open both | Both start; first-run screens are understandable | | |
| 1.2 | Same Wi-Fi network. Watch Nearby on both, and on the computer with `wdt-cli discover` | Each device sees the others within 10 seconds | | |
| 1.3 | On Android 17 (if available): deny local network access, then grant it | Clear explanation when denied; discovery works after granting | | |
| 1.4 | Pair the two phones by QR code | Paired without typing; both show Trusted | | |
| 1.5 | Pair a phone with the computer through the six-digit code | Same code on both; trusted after confirming | | |
| 1.6 | Send 3 photos from the gallery share sheet on the modern phone to the Xperia | Request appears; files land in Download/WDT and open | | |
| 1.7 | Send a folder with at least 1,000 files from the Xperia to the computer | Sending starts at once; all files arrive; folder structure kept | | |
| 1.8 | During a large transfer, turn Wi-Fi off for 20 seconds, then on | Transfer resumes by itself and completes; files verified | | |
| 1.9 | Kill the app during a transfer, open it again | Transfer resumes from where it stopped | | |
| 1.10 | Note the speeds shown for: Xperia to computer, modern phone to computer | Values written in the note column | | |
| 1.11 | Screen off for 10 minutes with receiving on, then send to that phone | The request still arrives (notification) | | |
| 1.12 | (lab) During a large transfer to the Xperia, walk out of Wi-Fi range for about a minute, then come back | "Waiting for ..." while away; continues by itself within 10 seconds of reconnecting | | |
| 1.13 | (lab) Send a 2 GB file to the Xperia with the screen off the whole time | Completes; the phone did not stop Wi-Fi | | |
| 1.14 | (lab) Xperia with an SD card as save location (if it has one): send a 5 GB file | That file fails with a clear "larger than 4 GB, FAT32" message; other files in the same transfer arrive | | |
| 1.15 | (lab) Fill the modern phone's storage until less than 500 MB is free, then send it 1 GB | Pauses with "not enough space"; continues by itself after you delete something | | |
| 1.16 | (lab) Switch the modern phone between two Wi-Fi networks of the same router (2.4 and 5 GHz) during a transfer | Continues by itself | | |

## H2: desktop (about 60 minutes)

| # | Step | Expected | Pass/Fail | Note |
|---|---|---|---|---|
| 2.1 | Install on Windows 11 (installer) and Debian (deb) | Installs; starts; tray icon visible | | |
| 2.2 | Windows firewall: first start on a private network | No firewall prompt, or a clear one; discovery works | | |
| 2.3 | Drag a folder onto a phone tile | "Drop to send" highlight; transfer starts | | |
| 2.4 | Receive from the Xperia while the window is minimized | Notification, and the modal when opened | | |
| 2.5 | Open transfer details during a large folder transfer | Speed graph, ETA, file table live; pause and resume work | | |
| 2.6 | Devices screen: check fingerprints against the phone's own value | Fingerprints match | | |
| 2.7 | Settings: theme Dark, Light, System; visibility countdown | Applies instantly; Everyone switches back after 10 minutes | | |
| 2.8 | Computer to computer over Ethernet or Wi-Fi 6, a 10 GB file | Speed noted; file verified | | |
| 2.9 | Open three WP commits on `v2.0.0-AI-agents` and skim the code | Readable; follows your style rules | | |
| 2.10 | (lab) Close the ThinkPad lid during a transfer from a phone for 2 minutes, then open it | Continues by itself after wake | | |
| 2.11 | (lab) Restart the router during a transfer between the two computers | Continues by itself once the network is back | | |
| 2.12 | (lab) Set the Windows network to Public, then send to the ThinkPad | Clear explanation of the firewall block with a button to fix it; works after switching back to Private | | |
| 2.13 | (lab) On Linux, send a folder that contains names like `a:b.txt`, `CON.txt` and `name.` to Windows | Arrives with mapped names; the details show the original and saved names | | |
| 2.14 | (lab) Pull the USB drive that is the save location on Linux during a transfer, then plug it back in | Pauses with "storage removed"; continues after remount | | |
| 2.15 | (lab) Turn on a VPN on the modern phone and send to the computer | Works, or a clear message names the VPN | | |

## H3: calls, clipboard and integration (about 45 minutes)

| # | Step | Expected | Pass/Fail | Note |
|---|---|---|---|---|
| 3.1 | Copy text on the Xperia | Appears on the computer within 2 seconds | | |
| 3.2 | Copy a link on the modern phone (Android 10+) and press "Send current clipboard" | Arrives; link handling follows the setting | | |
| 3.3 | Copy a password from a password manager on each device | Never arrives anywhere | | |
| 3.4 | Windows: right-click a file, "Send with WDT"; also Send To | Device picker opens with the file; sends | | |
| 3.5 | Linux: right-click in your file manager, "Send with WDT" | Same as 3.4 | | |
| 3.6 | Share a web page from a phone browser to the computer | Arrives as a link | | |
| 3.7 | Linux: pair the phone over Bluetooth, then call the phone | Call shown on the computer; answer there; audio through the computer | | |
| 3.8 | Windows: call the phone | Call shown; Answer answers on the phone; message explains audio stays on the phone | | |
| 3.9 | Decline from the computer; reply by SMS (if enabled) | Works, or the action is hidden where unsupported | | |
| 3.10 | Copy files on one device, pick Copy on the entry on another device, then paste | Nothing transfers at the first copy; after the pick the entry shows progress, then the paste inserts the files (D-71) | | |

## H4: release candidate (about 2 hours)

Repeat H1 to H3 on the release builds, then:

| # | Step | Expected | Pass/Fail | Note |
|---|---|---|---|---|
| 4.1 | Fresh install on every device, with no data from earlier builds | First run works end to end | | |
| 4.2 | Upgrade from the previous checkpoint build | Trust and history kept | | |
| 4.3 | One million small files (generated) from computer to computer | Completes; UI stays responsive | | |
| 4.4 | Quick Share compatibility (if built): send from a phone without WDT to the computer | Arrives | | |
| 4.5 | Relay (if built): two devices on different networks | Transfer works through the relay | | |
| 4.6 | Uninstall on Windows and Linux | Context menus and autostart entries removed | | |
| 4.7 | (lab) Full reliability campaign: every L4 step of `docs/testing/TRANSFER_RELIABILITY.md` | The campaign report shows zero integrity problems | | |
| 4.8 | Read the 12-hour soak report attached to the checkpoint file | Meets the service levels in TRANSFER_RELIABILITY.md section 8 | | |
