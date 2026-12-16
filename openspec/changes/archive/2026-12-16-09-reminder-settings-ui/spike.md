# Spike: tone probe (change 09, tasks 1.2–1.4)

Run by the owner on Windows 10 with `spikes/tone_probe/probe.py`. File names are generic; no personal paths.

## Native file picker (`--pick`, 2026-12-15)

The Windows file dialog opened. It returned the chosen MP3 with the filter `Audio files (*.wav *.ogg *.flac *.mp3)`.

## Durations per format

Owner's run on Windows 10, 2026-12-15 (Qt multimedia with its FFmpeg backend). Every file reported its duration at `LoadedMedia`, 7–94 ms after `setSource`; the first file took longest (backend start). No later `durationChanged` changed a value.

| File | Format | Duration at `LoadedMedia` | Result |
|---|---|---|---|
| chime.wav | WAV PCM 24-bit | 1287 ms | ok |
| synth.ogg | OGG Vorbis | 1783 ms | ok |
| marimba.wav | WAV PCM 16-bit | 2000 ms | ok |
| bird.ogg | OGG Vorbis | 437 ms | ok |
| ethereal.wav | WAV PCM 24-bit | 3000 ms | ok |
| hum.wav | WAV PCM 16-bit | 952 ms | ok |
| chord.flac | FLAC 24-bit | 1090 ms | ok |
| a song (owner's file) | MP3, LAME, 128 kb/s constant bitrate | 291692 ms | ok, would be rejected as too long |
| broken.wav (text) | none | none | `FormatError` and `InvalidMedia` after 6 ms |

## Gate 1.4

Passed. All four formats report a duration at `LoadedMedia`, so D6 step 4 needs no fallback; the 5 s timeout is only a guard. A damaged file fails fast with `InvalidMedia`. Not covered: a variable-bitrate MP3 (none at hand); if FFmpeg estimates its duration, the estimate is used, and owner check 9.4 can try one.
