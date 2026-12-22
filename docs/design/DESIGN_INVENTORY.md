# Design inventory

The visual source of truth is `app-refs/` (Figma exports). This file lists what each image contains, the sizes used for screenshot comparison, the design language, and the gaps that need new designs. When the owner adds images, add rows here.

## 1. Reference images and comparison sizes

| Folder | Device | Image size | Compare at | Notes |
|---|---|---|---|---|
| `android-legacy-phone/` | Xperia M2 class, Android 4.4.4 | 360x640 | `w360dp-h640dp-mdpi` | Includes the KitKat status bar (top 24 px) and navigation bar (bottom 48 px). Ignore those areas |
| `android-modern-phone/` | Pixel 8 class, Android 15+ | 412x915 | `w412dp-h915dp-mdpi` | Includes the status bar and the gesture bar |
| `android-tablet/` | Galaxy Tab S9 class | 1280x800 | `w1280dp-h800dp-mdpi` | Includes the status bar |
| `desktop-windows/` | Windows 11 laptop | 1392x912 with transparent shadow | 1280x800 window at offset x=56, y=32 | Linux uses the same layout (see Q-09) |

## 2. Screens

### Android legacy phone

| Image | Screen | Contents and behavior |
|---|---|---|
| `01-nearby.png` | Nearby (tab 1) | Title "Nearby", subtitle "Visible as <device> · <Wi-Fi name>", settings icon. Chip "Clipboard sync". Header "DEVICES · 4" with Refresh. Device rows: icon tile by kind with a status dot (online, offline), name, subtitle "<OS> · <network> · <Trusted or New device>", round send button. Offline trusted device dimmed with "Last seen 2 h ago" and a chevron. "Pair a new device" with QR icon. Bottom navigation: Nearby, Transfers, Clipboard, Files |
| `02-send-to-device-sheet.png` | Send sheet | Bottom sheet over dimmed Nearby. Header "Send to <device>", "Trusted · end-to-end encrypted". Four option cards: Files ("Any type, any size"), Folder ("Streams instantly"), Photos & videos ("From the gallery", blue icon), Clipboard ("Text or link", purple icon). Footer "Browse with built-in file manager" |
| `03-built-in-file-manager.png` | File manager | Back, "Select files", path subtitle, search and grid icons. Storage chips "Internal · 5.1 GB free" and "SD card". Breadcrumb and "Select all". Rows with checkbox, colored type tile (folder, image, video, audio, PDF, APK), name, metadata (items and size, or type, size and time). Selected rows highlighted. Bottom bar "4 selected · 1.52 GB · 1 folder, 3 files", Clear, Send |
| `04-share-to-from-share-sheet.png` | Share to | Back, "Send 3 items", "Shared from Gallery · 254 MB". Thumbnails and summary. "CHOOSE A DEVICE" with "Pair new". Device rows, the chosen one outlined with a check. Primary "Send to <device>". Footer lock "Direct over Wi-Fi · end-to-end encrypted" |
| `05-sending.png` | Sending | Back, "Sending to <device>", overflow menu. Badges "E2E encrypted", "Resumable". Progress ring with percent. "<item> · 812 MB of 1.27 GB", "6.8 MB/s · about 1 min left". Tiles: Files sent, Speed, Elapsed. Current file with its own bar. Pause (outline) and Cancel (destructive) |
| `06-incoming-request-new-device.png` | Incoming request, new device | Dialog: "<device> wants to send", "<OS> · <IP>", amber "New" badge. Item card (folder, files, size). SAS box "Does <device> show the same code?" with "482 913". Checkbox "Trust this device". Decline and Accept. Footer "Saves to Download/WDT · 5.1 GB free" |
| `07-clipboard.png` | Clipboard (tab 3), automatic sync | Title, "Synced with 3 devices", search and overflow. Card "Sync clipboard" with switch and "Links open automatically". Filter chips All, Links, Text, Images. Items: Link (Open, Copy), Text (Copy, Share), each with kind, source device and age |
| `08-pair-a-device.png` | Pair | Segmented Show code / Scan code. QR code with logo. "OR ENTER THIS CODE" six boxes "482–913". "Expires in 1:52". Footer about key exchange. Copy changes per Q-10 |
| `09-settings.png` | Settings | Device card (name, OS, IP). RECEIVING: Visibility, Auto-accept trusted, Save to. CLIPBOARD: Sync clipboard, Open links automatically. NETWORK & SECURITY (cut off, see gaps) |

### Android modern phone

| Image | Screen | Differences from legacy |
|---|---|---|
| `01-nearby.png` | Nearby | Extra chip "Quick Share" (D-18). A device row can show a progress ring ("42"). "ACTIVE TRANSFER" section with a card: item, direction, pause, bar, "812 MB of 1.27 GB", "11.4 MB/s · 38 s left" |
| `02-android-share-sheet.png` | System share sheet (not our UI) | Shows the goal for sharing shortcuts: one shortcut per trusted device with a WDT badge, and WDT among the apps |
| `03-clipboard-android-10-plus.png` | Clipboard, one-tap mode | Blue info banner about the Android 10 limit. Primary "Send current clipboard". Items: Link, Image (preview with "Screenshot · 1080×2400 · 412 KB", Save, Copy), Code (monospace block, Copy, Share) |

### Android tablet

| Image | Screen | Contents |
|---|---|---|
| `01-nearby-two-pane.png` | Nearby with Activity | Navigation rail (logo, Nearby, Transfers, Clipboard, Files, Devices, settings at the bottom). Left: device list with selection. Right: "Activity" with "Send files", drop zone with "Choose files" and "Choose folder", TRANSFERS cards with History link (in progress, delivered), CLIPBOARD cards with Open link |
| `02-files-three-pane.png` | Files | Rail. Left: STORAGE (Internal, SD card) and PLACES (Download with count, DCIM, Documents, Music, Movies). Middle: breadcrumb, "Search in DCIM", list and grid toggles, selectable rows. Right: "Send to", "4 items · 1.52 GB", device list, "Send 4 items", "Clear selection" |

### Desktop (Windows reference, Linux shares the layout)

| Image | Screen | Contents |
|---|---|---|
| `01-nearby.png` | Nearby | Title bar: logo, "WDT", version badge, search "Search devices, files, clipboard", pill "Visible to everyone · 9:42" (countdown), refresh, pin (always on top), notifications, window controls. Sidebar with counters: Nearby, Transfers, Clipboard, Devices; Settings; own device card with IP. Main: "Nearby devices", "<network> · 4 devices · drop anywhere", Pair device, Send files. Device tiles: trusted, drop target (dashed, "Drop to send"), in progress ("42% · 112 MB/s"), offline. Drop zone with Choose files and Choose folder. Right panel: TRANSFERS with History (in progress, delivered, paused in amber), CLIPBOARD with Open |
| `02-incoming-request.png` | Incoming request | Modal: "<device> wants to send 3 items", OS and IP, "Trusted" badge, item list with sizes, "Save to Downloads\WDT · 182 GB free" with Change, "Always accept from <device>", Decline, "Accept · <total>". Toast bottom right: "Link from Pixel 8", Open, Copy, close |
| `03-transfer-details.png` | Transfer details | Back to Transfers. Title with badges "E2E encrypted", "Streaming folder". "To <device> · <OS> · started 14:02 · Wi-Fi 6". Pause, Cancel. Total bar "412.6 GB of 1.02 TB", "40%". Tiles: Speed with sparkline and peak, Time left with ETA, Files "182,331 / 401,226" with "indexing continues in parallel", Integrity "Verified" with "BLAKE3 per 8 MiB chunk". Cards: Streams immediately, Parallel streams ×4, Resumable. Table NAME, KIND, SIZE, STATUS (Sending 63%, Queued, Sent) |
| `04-clipboard.png` | Clipboard | List with filters and clear-all (trash). Detail: "Link from <device>", "Received 2 min ago · opened in your default browser", link preview card, Open in browser, Copy, Send to. "When a link arrives": three radio options. Switch "Never sync passwords & codes" |
| `05-devices-and-pairing.png` | Devices | "Trusted devices can send to you without a prompt...", Export keys. Rows: name, "<OS> · <network> · paired <date> · seen <when>", "SHA-256 <fingerprint>", Trusted badge, menu. Right: "Pair a new device", Show code / Scan code, QR, code boxes, expiry, "How pairing works" card |
| `06-settings.png` | Settings | "Changes apply instantly and sync to nothing". General: device name, theme Dark/Light/System, launch at sign-in. Receiving: visibility Everyone/Trusted only/Hidden, save to, auto-accept. Clipboard: sync, open incoming links, never sync passwords. Network: relay (off), port 47001, Quick Share compatibility |
| none | Startup splash | Decided by the owner (Q-36, D-57 point 6), not a design gap: no reference image exists. An empty title bar strip on the canvas, then the owner's logo (plate `#191919`, white glyph, 128 px) above "Wireless Data Transmission" in `title.large`, centered. The design reviewer checks it against the title bar lockup |

Title bar lockup as built (WP-0.4h, owner request OR-6): the bare white glyph of the owner's logo and "WDT". `01-nearby.png` shows a white disc with a dark glyph and a "v2.0" badge. The bare glyph is the owner's choice and stays; the version badge comes with the real title bar in WP-3.1.

## 3. Design language

Official values come from the owner's Figma export: `design/tokens.json` and `design/icons/`, explained in `DESIGN_TOKENS.md`. Never use colors sampled from the screenshots.

- Palette: neutral grays from `#ffffff` to `#08080a`, plus blue, violet, amber and red. Dark theme drawn in every screen; light theme defined in the tokens.
- Type: Inter for UI (Display 40, Headline 28, Title 20/16/14, Body 16/14/12, Label 16/14/12, Overline 11 uppercase), JetBrains Mono for codes (26/13/11). Legacy Android: text appearances cannot carry a line height below API 28, so each layout sets the generated line height on its text views with `app:lineHeight`; API 19 and 20 draw no letter spacing, because `android:letterSpacing` exists from API 21.
- Icons: an original 24 px outline set with a 1.75 px stroke, 75 icons.
- Shapes: radii 4, 8, 12, 16, 20, 28 and full; 4 dp grid; tonal surfaces with 1 dp borders on Android, two shadows on desktop.
- Motion: 120 ms and 200 ms, no looping animations.
- App icon, from the owner's existing logo (OR-6; desktop in WP-0.4h, Android in WP-0.6c, `android/app/README.md`): plate `#191919`, white glyph. Android adaptive icon: flat background color, the glyph at scale 1.0 of the 108 dp canvas (its farthest point 25.2 dp from the center, inside the 33 dp safe circle), and the monochrome layer reuses the foreground. Legacy square icon: a rounded plate of 40 of 48 dp with a transparent margin. Legacy round icon: a full circle.
- Named color exceptions: literal colors outside the tokens, each kept by a test. Desktop (`token-literals.spec.ts`): `#191919` logo plate, `#ffffff` logo glyph, `#cc3333` close button hover (a primitive no theme token uses). Android (`android/app/src/main/res/values/launcher_icon_colors.xml`): `launcher_icon_background` `#191919` and `launcher_icon_glyph` `#FFFFFF`, the same two logo colors.

## 4. Gaps: designs to request from the owner

| ID | Missing design |
|---|---|
| G1 | Light theme for every screen. Light theme tokens now exist in `design/tokens.json`; light screens are still needed for review. |
| G2 | Phone screens not drawn: Transfers tab and history, modern Files tab, Devices on phones, modern versions of Send sheet, Sending, Incoming request, Pair and Settings (or confirmation that they follow the legacy layouts at 412dp width) |
| G3 | Scan code (camera) screens on phones; whether the desktop "Scan code" tab uses a webcam or is hidden |
| G4 | Sender waiting for a new device to accept, showing the same SAS code |
| G5 | Receiver-side progress, completed, failed, declined and cancelled states; errors (disk full, connection lost, resuming); empty states (no devices, Wi-Fi off, local network permission denied, empty clipboard, no transfers) |
| G6 | Permission explanation screens: local network (Android 17), notifications, all files access, phone and contacts, camera, battery optimization |
| G7 | First run: device name, visibility, permissions |
| G8 | Calls: desktop incoming call toast and call window; per-device call settings |
| G9 | Desktop: "Send to device" picker window for context menus, tray menu, Transfers list page, History, small window sizes, Linux window chrome |
| G10 | Android notifications (receiver status, incoming request, progress, completed), Quick Settings tile, app shortcuts |
| G11 | App icon: built from the owner's existing logo for Android (adaptive, monochrome, legacy PNG sizes) and the desktop (`.ico`, Linux PNG sizes) in WP-0.4h and WP-0.6c. Still wanted from the owner: the logo mark and the icon layers as source SVGs in `design/brand/` |
| G12 | Tablet: Clipboard, Transfers, Devices and Settings screens |
| G13 | Android Settings "NETWORK & SECURITY" section (cut off in legacy 09) |
| G14 | Sub-screens: Quick Share compatibility, relay, port |
| G15 | Pairing copy update per Q-10, also "How pairing works" on desktop |
| G16 | Transfer waiting and recovery states from `docs/testing/TRANSFER_RELIABILITY.md` section 7: waiting for device, paused for storage, storage removed, item too large for the card, share again, network blocks devices, Windows Public network, completed with failed items (with saved-as names), network self-test result |
| G17 | Startup and placeholder views drawn without a reference (WP-0.4f, WP-0.6a, WP-0.6b reviews): the desktop startup failure view (D-57 point 10), the placeholder screen that stands in for Nearby until WP-3.3, the language picker, the Android placeholder home screen and launch view, the title bar alone, and the hover and pressed states of the window controls |

Until a gap is filled, engineers follow the closest existing screen and the design reviewer marks the result "provisional".
