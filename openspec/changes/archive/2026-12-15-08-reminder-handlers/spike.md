# Spike: 08-reminder-handlers

## 1.2 Dependency

- Lock versions (`uv.lock`): `pyside6-addons` 6.12.1, `pyside6-essentials` 6.12.1 (same version).
- Import check: `from PySide6.QtMultimedia import QMediaPlayer, QAudioOutput, QMediaDevices` printed `ok`.
- Installed size of `PySide6-Addons` 6.12.1 (sum of the file sizes in its `RECORD`, 1260 files): 101.10 MB.
- FFmpeg libraries installed under `PySide6/` (size in bytes):
  - `avcodec-63.dll` 14125880
  - `avformat-63.dll` 2856760
  - `avutil-61.dll` 1166136
  - `swresample-7.dll` 242488
  - `swscale-10.dll` 1265976
- Multimedia plugins, `PySide6/plugins/multimedia/`:
  - `ffmpegmediaplugin.dll` 770360
  - `windowsmediaplugin.dll` 315192
- Licence of the FFmpeg libraries: not stated in the installed files. Searched: `pyside6_addons-6.12.1.dist-info/licenses/LicenseRef-Qt-Commercial.txt` (the Qt commercial licence note, no FFmpeg mention), `pyside6_essentials-6.12.1.dist-info/licenses/` (same file), the SPDX and CycloneDX files in `pyside6_addons-6.12.1.dist-info/sboms/` (no match for ffmpeg, libav or avcodec), and the text files in `PySide6/`. The package metadata states the Qt for Python licence only: `License-Expression: LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only` (`METADATA`).

## 1.4 Dialog focus (owner)

Run `uv run python spikes/reminder_handlers/spike.py` as described in its docstring.

  1. Start the spike, then click into Notepad (or a chat) and keep typing, including Enter,
     until the dialog has appeared. Expect: the text and Enter go to Notepad, the dialog stays
     open, the log says "shown ... active=False".
  2. Click a bare spot of the dialog. Expect: "activate requested" and active=True.
  3. Press Tab, Up/Down, Enter or Space on a focused button, Esc. Expect: a focus border, N
     changes, buttons answer, Esc answers "got it". Note any key that does nothing.
  4. Show it again (tray menu), click the desktop. Expect: the dialog stays open.


Result (2026-12-14, owner, Windows 10):
- F1 pass: typing and Enter stayed in Notepad while the dialog appeared; the dialog stayed open.
- F2 pass: the dialog stayed on top and open while the owner kept typing elsewhere.
- F4 pass: Tab moves focus with a visible ring. The spike logs a key on the control that had focus when it was pressed (the one being left), so `key 16777217 on Got it` (16777217 = Tab) is followed by focus on the next control. The real dialog will log the control that gets focus.
- F6 pass: after a click, Enter and Space trigger the focused control.
- F8 pass: clicking the desktop leaves the dialog open.
- Not reported: F3's log values, F5 (Up/Down), F7 (Esc), F9 (fullscreen game), F10 (second monitor).

## 1.5 Audio (owner)

Run `uv run python spikes/reminder_handlers/spike.py` as described in its docstring.

  1. Headset not connected: tray "Play <file>". Note the device in the log, whether you hear it,
     and the "ms to playing" value.
  2. Connect the headset, wait 10 s, play again. Expect: the log names the headset and the sound
     comes out there. Note if it still plays on the speakers.
  3. Disconnect the headset and play again. Expect: the speakers; note any error line.
  4. Play the first file right after starting the spike. Note the delay of that first play.


Result (partial, 2026-12-14, owner's run, headset connected):
- `398661__psykoosiossi__chime.wav` (24-bit PCM, 48 kHz, stereo) played on the headset, which was the default output. Device-name and brand details stay in chat.
- First play: `LoadedMedia` after 31 ms, `PlayingState` after 125 ms. Below the 1 s limit, so the default tone need not be preloaded.
- Later plays logged `LoadedMedia after 9688 ms` and `6703 ms`. That was a spike bug: the clock started after `setSource`, which reports `LoadedMedia` at once for the same source, so it measured from the previous play. The real start was 0 ms. Fixed on 2026-12-14 (clock before `setSource`, `stop()` first); not yet re-run.
- The third play logged no `playing` line; whether it was heard is not recorded.
- FFmpeg printed `av1_mf`/`hevc_mf` "could not find any MFT" lines at the first play: it probes video encoders when it starts. No effect on audio.
- Second run (2026-12-14, fixed spike), owner: A5 and A6 pass. After the headset was disconnected the sound came from the speakers, and after it reconnected it came from the headset again. So setting the output device on every play (D3) works.
- Not reported: the timing values of the rerun (A1, A2), the OGG files (A3), replacing a playing tone (A4), hands-free mode (A7), loudness (A8, belongs to 2.4), MP3 and FLAC (A9, only for change 09's custom tones).

## 1.6 Toast (owner)

Run `uv run python spikes/reminder_handlers/spike.py` as described in its docstring.

  1. Tray "Show toast". Note: does it appear, with the tile icon, title and text?
  2. Does Windows play its own sound with it? Does clicking it log "toast clicked"?
  3. Repeat with Focus Assist on (priority only / alarms only). Note whether it is hidden.

Result (2026-12-14, owner, screenshot in chat):
- T1 pass: the toast appeared with the title `Example Buds — 14%` and the text "Your 15% reminder".
  - Icon: the spike's stand-in info icon, because the spike passes `tray.icon()`. The app passes its level tile (D4), so the real icon is still to be seen in check 11.1.
  - The toast header reads "Python": Windows names the sending process, here `python.exe`. A packaged exe (change 11) shows its own name, or the name set by an AppUserModelID. Noted for change 11.
- T5 pass: Focus Assist hides it, as expected (design D4 accepts this).
- Not reported: T2 (whether Windows plays its own sound), T3 (click logs "toast clicked"), T4, T6.

## 1.7 Summary

2026-12-14:
- **Dialog focus (D5) works on Windows 10.** The dialog appears on top without taking focus, and keys keep going to the window the owner types in. After a click it takes keyboard input, and clicking elsewhere does not close it. The mouse-only fallback is not needed.
- **Audio (D3) works.** QtMultimedia plays through the current default output and follows the headset when it disconnects and reconnects. The first play takes 125 ms, so nothing is loaded in advance.
- **Toast (D4) works.** Focus Assist hides it, which D4 accepts. For change 11: the toast header names the process ("Python" when run from source).
- Not reported, and not needed for the gate: Esc, Up/Down, fullscreen, second monitor, the OGG playback, whether Windows plays its own sound with the toast, and toast clicks. OGG playback is checked again in 2.4, and the rest in checks 11.1 to 11.3.

Gate 1.7 approved by the owner on 2026-12-14. Groups 9 and 10 may start.
