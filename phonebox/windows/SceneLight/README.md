# SceneLight for Netflix in Edge

The PhoneBox Netflix button and the Windows taskbar shortcut both run `Toggle-AppWindow.ahk netflix-window`. One hidden watcher follows the dedicated Edge window. It exits when the window closes. The Node process checks its parent and returns the lighting to its previous mode on shutdown.

## Setup

1. Install AutoHotkey v2 and Node.js 22.15 or later with native WebSocket support. Set `SKYDIMO_NODE` to the full path of node.exe if the bundled runtime used by the launcher is unavailable.
2. Keep this folder beside Toggle-AppWindow.ahk or set `Directory` under `[SceneLight]` in SceneLight.ini beside the script to the absolute folder path. Use the same path and capitalization when loading the extension. The process derives the unpacked extension ID from that Windows path.
3. In the dedicated NetflixEdge profile enable extension developer mode. If needed, load the unpacked `edge` subfolder in edge://extensions. Sign in to Netflix. Close the setup window and use the Netflix shortcut.
4. Start SkyDimo before Netflix. This adapter expects SK0L27 on COM3, output out1, 96 LEDs. Supported starting effects are ScreenMirror, AudioVisualizer and AudioSync. Power-off, paused and custom effects are left alone. If you manually change the effect or SkyDimo restarts, reopen Netflix to start a new session.

## Behaviour and limits

The extension uses the visible Netflix timeline preview interface and collects one average RGB value per five seconds of the episode, up to 90 seconds ahead. Small changes in player layout and preview availability can affect timing. No second video stream is opened. Preview controls can appear briefly. If no preview is available, moving the pointer over the player can help. Alt+Shift+L toggles sampling for the episode when the player has keyboard focus.

Only color, timing and playback flags go to the local listener at 127.0.0.1:37691. Its Origin check filters browser requests but does not authenticate local processes. The watcher writes a temporary focus flag in this directory. The bridge yields when another app takes focus, including a media player such as Kodi. No Kodi API is required. The Netflix app window should be the only window in this dedicated profile.

Missing updates for 5.5 seconds release the strip. After an abrupt process or hardware failure, select the desired mode in SkyDimo manually. To disable the integration, close Netflix, disable the extension in NetflixEdge and move this folder out of the configured location.

## Tests

Run `node test.cjs` for offline tests. To test switching, start a film from the pinned shortcut, minimize and restore it using PhoneBox, then close it. Check for one local listener during playback, the previous effect while minimized and no listener or focus file after close. The optional `node skydimo.cjs test` drives the actual strip through three dim colors.
