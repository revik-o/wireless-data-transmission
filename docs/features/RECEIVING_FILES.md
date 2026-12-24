# Feature: files that do not fit

Owner: `wdt-architect`. Decisions D-86 point 16 (owner answer Q-68) and D-87 point 1. The rules are in PROTOCOL.md 7.6 and section 8. This document says what both users see. The texts are provisional English. The designer finalizes them (DESIGN_INVENTORY.md G16), and they are externalized in English, Russian and Ukrainian (D-33).

## Rule

A file of any size is accepted when it fits the free space and the file system of the save folder. No limit refuses a file because it is big. The limit on unfinished entries (PROTOCOL.md section 8) counts entries, never bytes, and is never shown as "File too large".

## What the users see

`{sender}` and `{receiver}` are device names, sizes are shown in the units of the system.

| Situation | What happens | Receiver sees | Sender sees |
|---|---|---|---|
| The total is known and does not fit when the offer arrives | Decision `insufficientStorage`, the transfer ends as failed on both sides (7.6 step 1). The receiver is not asked to accept | "File too large" ("Files too large" for several items). "{sender} wants to send {total}. The save folder has {available} free. Free up {missing} or choose another folder, then ask {sender} to send again." Action: Change save folder | The same title. "{receiver} has {available} free. This transfer needs {required} there." With `availableBytes` 0: "{receiver} does not have enough free space. This transfer needs {required} there." Action: Send again |
| The total is not known yet, for example a folder that is still being counted | Accepted. The next row applies when the space runs out | nothing | nothing |
| The space runs out during the transfer | Pause `insufficientStorage`. The verified data stays, the receiver checks every 10 seconds and goes on by itself (7.6 step 3) | "Not enough space on this device: {missing} more needed. The transfer continues when space is free." Actions: Choose another folder, Cancel | "{receiver} has no space left. The transfer continues when space is free there." Action: Cancel |
| One file is larger than the file system allows, for example 4 GB on a FAT32 card | That entry fails with `fileTooLargeForDestination`, all others go on (7.6 step 2). The end is "completed with N failed items" | "File too large". "{file} has {size}. {storage} holds files up to {limit}." Without a known limit: "{storage} cannot hold a file of this size." Action: Change save folder | "File too large". "{file} is too large for the storage of {receiver}." Action: Send again |

- `{required}` and `{available}` are `requiredBytes` and `availableBytes` of the decision. `{missing}` is `requiredBytes` minus `availableBytes`, and during a pause the bytes still to be allocated plus the reserve minus the free space. `requiredBytes` has the reserve of 128 MiB in it, so the numbers always explain the refusal. A receiver that does not trust the sender sends `availableBytes` 0, "not told" (PROTOCOL.md 7.6 step 1); its own user always sees the measured value.
- During a pause the sender shows no amount, because `transferPause` has none.
- A file that failed for its size is final in this transfer. "Send again" makes a new transfer after the receiver has changed the folder. There is no "save to internal storage" for a single file of a running transfer.
- Clipboard transfers follow PROTOCOL.md 7.11: an image that does not fit is not delivered, without an error on the sender.

## Defaults for behaviour that no document had

Neither needs a message, a field or a change of the state machine.

1. Warning before Accept. When the platform tells the largest file size of the save folder's file system, the incoming request marks each listed item whose `sizeBytes` is above it: "Too large for {storage}". The user can change the folder, accept without that file, or decline. Where the platform does not tell it, the entry fails at its start as in the table. An offer lists at most 100 items, and the size of an item is optional, so the mark is a help and never the check itself. On Android API 19 the file system type decides; which call tells it on each level is a research task for the work package.
2. Another folder during a storage pause. The driver reports the old folder as gone and the new one as returned (`storageStateChanged`). Every entry with a `.wdtpart` file in the old folder then counts as lost and starts over in the new one, and the old files are deleted (PROTOCOL.md 7.6 steps 4 and 7). Published files stay where they are. The user is told before: "Files that are not finished start again in the new folder."

## Work packages

| Work | Package |
|---|---|
| `errorCode`, `requiredBytes`, `availableBytes`, missing bytes and entry size reach the app; default 2 in the driver | WP-1.6, WP-1.7 |
| Largest file size of the save folder, on Android and on the desktop | WP-2.3, WP-1.6 |
| State and texts on Android, the mark in the incoming request | WP-2.4, WP-2.5, WP-2.6, WP-2.7 |
| The same on the desktop | WP-3.2, WP-3.4, WP-3.5 |
| Tests with a full disk and a FAT32 image, both users' messages included | WP-2.11, WP-3.9 |

## The reserve

A transfer whose total is known is refused when less than 128 MiB would stay free, so a photo of 5 MB is refused on a phone with 100 MB free. The reserve keeps room for the journal and for other apps. It stays at 128 MiB, and the message shows what is missing (owner answer Q-69).
