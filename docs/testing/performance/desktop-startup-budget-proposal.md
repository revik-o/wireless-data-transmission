# Proposal: desktop startup budgets after the first baseline

Status: proposal from WP-0.4e. The architect decides, by a status note on D-58 and a row in PERFORMANCE.md section 10. No budget was edited.

Data: `desktop-startup-baseline.json` (20 warm runs, release build of the skeleton, agent host, Xephyr with KWin, software rendering, WebKitGTK 2.54.3) and `desktop-startup-baseline-recording.json` (5 warm runs with the FFmpeg recording).

| Id | Warm budget | Median | 90th percentile | Largest of 20 |
|---|---|---|---|---|
| DS1 | 200 ms | 114 ms | 118 ms | 120 ms |
| DS2 | 400 ms | 211 ms | 217 ms | 237 ms |
| DS3 | 700 ms | 242 ms | 250 ms | 263 ms |
| DS4 | 1,000 ms | 433 ms | 444 ms | 456 ms |
| DS5 | 0 frames | 0 frames in 5 recorded runs | | largest light share 0.46% against the 2% limit |

## Proposal

1. Keep all four warm budgets unchanged. The skeleton uses 57%, 53%, 35% and 43% of them at the median, but it has a stand-in node, a placeholder screen and no Nearby snapshot. WP-3.1, WP-3.2 and WP-3.3 add real work to DS3 and DS4, and WP-3.2 puts the node start behind readiness. Tightening now would be a guess; the margin is the room those packages spend. Re-measure after WP-3.3 and decide again then.
2. Keep the cold budgets unchanged. No cold run was possible (dropping the page cache needs root, Q-22).
3. Keep DS5 at zero frames. The splash's own light pixels (logo and name) are 0.46% of the window, so the 2% limit has a margin of about 4 times, and a white window background reached 100%.
4. Lower the default tolerance between DS2 and the first non-canvas frame from 100 ms to 50 ms. The 5 recorded runs show the frame 1 to 18 ms after the paint mark, which is the presentation delay behind the paint timing entry. Five runs are few; the tolerance is a harness option, so changing it needs no decision.
5. Record that the first frame that shows the window is about 147 ms after the process spawn, about 30 ms after `windowCreated`, in the recordings (frames are 16.7 ms apart). A budget on the first window frame is not proposed, because DS1 already bounds the cause.

## Limits of these numbers

- Software rendering under Xephyr, not a GPU. A GPU-accelerated X11 or Wayland session can differ in DS2 and DS4.
- One host. The reference devices of PERFORMANCE.md section 2 (RD-L, RD-W) are measured at H2.
- The build is the skeleton. The numbers are a floor for later packages, not a forecast.
