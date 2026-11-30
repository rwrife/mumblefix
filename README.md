# 🔊 mumblefix

**Turn down the explosions, turn up the mumbling.**

A tiny, single-purpose tool that fixes the most-complained-about audio problem of the streaming
era: whispered dialogue you can't hear, then explosions that wake the whole house. `mumblefix`
applies speech-focused dynamic-range compression, a gentle dialogue-clarity EQ, and a true-peak
limiter — controlled by **exactly one knob**, from *Quiet Night* to *Full Cinema*.

No 40-band equalizer. No driver-config text files. No cloud. Just make the voices audible.

> Status: File and live processing are available; the one-knob desktop GUI is available as an optional install. See [`PLAN.md`](./PLAN.md) for the roadmap.

## Install and test

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```bash
uv sync --group dev
uv run mumblefix --version
uv run mumblefix hello
uv run pytest
```

Install the optional desktop app with `uv sync --extra gui --group dev`, then launch it with
`uv run mumblefix-gui`. It starts live processing automatically and remembers the last preset and
intensity. Toggle level-matched bypass in the app or press **Ctrl+Alt+B** to compare the original
audio; the global hotkey requires the GUI extra.

## Why

- The #1 movie-audio gripe on the internet: dialogue too quiet, effects too loud.
- Existing fixes are either browser-only (Quiet Movie), file-only batch converters
  (Midnight Mode), or big fiddly EQ suites (Equalizer APO, FxSound).
- `mumblefix` is ruthlessly one-job: **the "just make the voices audible" button.**

## Planned usage

```bash
# Process a WAV, MP3, MKV, or MP4 audio track to WAV
mumblefix movie.mkv -o movie.fixed.wav --preset night
mumblefix movie.mkv -o movie.bypass.wav --bypass-preview

# Keep dialogue natural while compressing effects
mumblefix movie.mkv -o movie.fixed.wav --preset night --vad on

# Clamp sudden loudness jumps
mumblefix movie.mkv -o movie.fixed.wav --commercial-guard on --commercial-sensitivity 1.2

# Dial it in by hand (0 = full cinema, 1 = aggressive night mode)
mumblefix movie.mkv -o out.wav --intensity 0.7

# Inspect configuration and run a no-write analysis
mumblefix presets
mumblefix profiles
mumblefix --list-devices
mumblefix movie.mkv --dry-run --preset night

```

WAV input works without extra system tools. Install `ffmpeg` and add it to `PATH` to decode MP3,
MKV, MP4, and other ffmpeg-supported inputs. Output is always WAV.

On Windows or Linux, live mode captures the system output monitor and plays the processed audio to
the selected output device:

```bash
mumblefix devices
mumblefix live --preset tv --output-device "Headphones"
mumblefix live --preset night --vad on
mumblefix live --preset tv --bypass

mumblefix live --preset tv --commercial-guard on
```

Use a different output device (such as headphones) if the original audio is still audible from
the capture device. Linux live mode requires a PulseAudio/PipeWire monitor source. At 48 kHz,
`--blocksize 512` represents 10.7 ms per audio block; total latency depends on the system audio
buffers. Increase the block size if the audio underruns.

Speech-aware compression is enabled by default for the `night` preset and can be controlled with
`--vad on|off`. It uses WebRTC VAD; speech blocks retain a natural dynamic range, while effects
blocks use the full compression setting.

The optional commercial-blast guard watches short-term RMS loudness for jumps over a 6 dB threshold
and fades its extra reduction back as the new level settles. Set `--commercial-sensitivity` from
0.5 (less sensitive) to 2 (more sensitive); the default is 1.

Live bypass switches at the next audio block without restarting the stream and RMS-matches the raw
audio to the processed block. `--bypass` starts the CLI in bypass; `--bypass-preview` writes an
RMS-matched original-audio preview in file mode.

Build the standalone, windowed executable on Windows with `build_gui.ps1`; it writes
`dist/mumblefix-gui.exe`.

## Configuration

Settings are loaded from `~/.mumblefix.toml`. Command-line `--intensity` overrides a per-preset
intensity, which overrides `default_intensity`, which overrides the built-in preset. Example:

```toml
default_device = "Headphones"
default_preset = "night"
default_intensity = 0.6
target_dbfs = -24

[presets.night]
intensity = 0.9
```

`mumblefix presets` shows effective preset levels. `--dry-run` reports the input RMS loudness
estimate, estimated compressor gain reduction, and output target without writing a file.

Per-app profiles can select a preset automatically in live mode. Windows matches the foreground
process executable; Linux matches active PulseAudio/PipeWire stream process names. Add mappings to
`~/.mumblefix.toml`:

```toml
[profiles."vlc.exe"]
preset = "cinema"
intensity = 0.2

[profiles.firefox]
preset = "night"
intensity = 0.9
```

Use the identifiers shown by `mumblefix profiles`; if detection is unavailable or no profile
matches, live mode uses the configured default preset and intensity.

## Presets

- **`night`** — aggressive compression, quiet-friendly target. Kids asleep, thin walls.
- **`tv`** — balanced everyday clarity boost.
- **`cinema`** — near-bypass; only tames the worst peaks.

## Non-goals

Not an audiophile EQ, not a media player, not a cloud service. See [`PLAN.md`](./PLAN.md#9-out-of-scope-deliberately-not-building).

## License

MIT
