# mumblefix — PLAN

> Turn down the explosions, turn up the mumbling.

## 1. Pitch

`mumblefix` is a tiny, single-purpose desktop tool that fixes the single most-complained-about
audio problem of the streaming era: **whispered dialogue you can't hear, followed by explosions
that wake the house.** It sits on your live PC audio, applies speech-focused dynamic-range
compression + a gentle dialogue-clarity EQ + a brick-wall limiter, and gives you exactly **one
knob** — a slider from *Quiet Night* to *Full Cinema*. No 40-band equalizer. No driver-config
text files. No cloud. Just make the voices audible.

## 2. Trend inspiration

What I saw scanning the web (July 2026):

- **AskReddit "tiny inconveniences that should've been solved by now"** — the #6 top complaint was
  literally *"Music volume in movies that's much louder than the dialogue"* with a pile-on about
  *"commercials blaring louder than the feature show."*
  <https://www.buzzfeed.com/claudiasantos/modern-everyday-inconveniences>
- **r/audio: "Night mode / Loudness Normalization / Dynamic Range Compression"** — user asks
  *"Is there a system-wide software solution for Windows 10 or 11? I can't find anything
  universal."* — confirmed unmet demand.
  <https://www.reddit.com/r/audio/comments/16o2ogf/night_mode_loudness_normalization_dynamic_range/>
- **"How to fix very low dialogue but very loud sound effects (PC)"** — a whole genre of
  troubleshooting posts pointing people at VLC compressor settings and driver hacks.
  <https://thetechylife.com/how-do-you-fix-very-low-dialogue-but-very-loud-sound-effects-pc/>
- **2026 local-first / anti-cloud movement** — ~7% of 9,300 analyzed "I wish there was an app for
  this" Reddit posts explicitly demanded local-only, offline tools.
  <https://digitalbiztalk.com/article/what-9300-reddit-posts-reveal-about-app-gaps-in-2026>
- Prior-art that proves the appetite but leaves a gap: **Quiet Movie** (Chrome extension,
  browser-only), **Midnight Mode Audio** (offline WAV batch converter), **FxSound / Equalizer APO /
  Peace** (powerful but general-purpose and fiddly).

## 3. Why it's different

| Existing thing | What it does | Why `mumblefix` is different |
|---|---|---|
| **Quiet Movie** (Chrome ext) | Dialogue boost, but only for a browser tab | Works on **any** output — VLC, the Netflix desktop app, games, a movie file — not just Chrome |
| **Midnight Mode Audio** (GitHub) | Batch-processes movie **files** → exports WAV | **Real-time** on whatever's already playing; you don't pre-render anything |
| **FxSound / DeskFX** | Full EQ + bass boost suite | Ruthlessly single-purpose: **one knob**, one job. No preset zoo, no bass gimmicks |
| **Equalizer APO / Peace** | System-wide EQ via APO driver + config files | **Zero driver install for v1** (loopback capture, not an APO chain); no text-file editing |
| **WALE** | Equalizes volume *between apps* | Fixes dynamic range *within* one stream (quiet-vs-loud moments), the actual movie problem |
| **VLC Night Mode** | Compressor, but only inside VLC | Player-agnostic; also targets a saner default than VLC's -31 LUFS whisper-quiet mode |

Positioning: **the "just make the voices audible" button.** Opinionated defaults, honest about the
tradeoff (compression flattens the mix — that's the point at night).

## 4. MVP scope (v0.1)

The smallest genuinely-useful thing:

- **File mode first (works on every OS, day one):** `mumblefix movie.mkv -o movie.fixed.wav`
  extracts audio, applies the dialogue chain, writes a normalized track. Proves the DSP core with
  zero audio-plumbing risk.
- **The DSP chain:** speech-band EQ tilt (gentle presence lift ~1–4 kHz, slight low-mid tame) →
  dynamic-range compressor (attack/release tuned for speech, target ≈ -24 LUFS) → true-peak
  limiter so nothing clips.
- **One knob:** a single `--intensity 0.0..1.0` (or a slider in the GUI later) that scrolls
  smoothly from *Quiet Night* (aggressive DRC, low target) to *Full Cinema* (near-bypass).
- **Three presets** built on that knob: `night`, `tv`, `cinema`.
- **CLI-first**, cross-platform, no cloud, no telemetry.

## 5. Tech stack

Boring, fast, cross-platform:

- **Python 3.11** — fastest path to a working DSP tool; huge audio ecosystem.
- **numpy / scipy.signal** — filters, biquads, envelope math. Battle-tested, no surprises.
- **soundfile / pydub + ffmpeg** — decode/encode audio and demux from video containers.
- **sounddevice (PortAudio)** — real-time capture/playback for the live mode (M4+).
- **click** — clean, tiny CLI.
- Package manager: **uv** for fast, reproducible installs.

Justification: the hard part is DSP correctness, not UI. Python + numpy gets a correct, tweakable
chain shipping today; we can port hot loops to a compiled backend later if latency demands it.

## 6. Architecture

```
mumblefix/
  core/
    dsp.py        # the chain: eq_tilt() -> compressor() -> limiter(); pure numpy, unit-testable
    presets.py    # night/tv/cinema -> concrete DSP params; intensity knob interpolation
    loudness.py   # LUFS/RMS measurement + gain targeting
  io/
    decode.py     # ffmpeg/soundfile: file or video -> float32 samples
    encode.py     # samples -> wav/flac
    stream.py     # (M4) WASAPI/PortAudio loopback capture -> process -> output device
  cli.py          # click entrypoint: file mode + live mode
  gui/            # (M6) one-slider tray/window app
```

Key idea: **`core/dsp.py` is a pure function on numpy blocks.** File mode and live mode are just two
different ways to feed it blocks, so the audio quality is identical in both.

## 7. Milestones (each shippable)

1. **M1 — Scaffold + hello-world.** Repo skeleton, `uv` project, `mumblefix --version`,
   `mumblefix hello` prints and exits 0. CI runs `pytest` (one trivial test).
2. **M2 — DSP core.** `core/dsp.py` compressor + limiter + speech-EQ tilt as pure numpy functions,
   with unit tests on synthetic signals (proves gain reduction on loud bursts, presence lift on a
   tone). No I/O yet.
3. **M3 — File mode.** `mumblefix in.(wav|mp3|mkv|mp4) -o out.wav --intensity 0.7` end-to-end:
   decode → chain → LUFS-target → encode. `--preset night|tv|cinema`.
4. **M4 — Live loopback mode.** `mumblefix live` captures the default output (WASAPI loopback on
   Windows; monitor source on PulseAudio/PipeWire) and plays the processed stream to a chosen
   device with low latency.
5. **M5 — Config + adjustable presets.** `~/.mumblefix.toml`, `--list-devices`, per-preset overrides,
   a `--dry-run` that just prints measured loudness/gain-reduction stats.
6. **M6 — One-knob GUI.** A minimal always-on-top slider (Quiet Night ↔ Full Cinema) + preset
   buttons, wired to the live engine. Tray icon, remembers last setting.

## 8. Backlog / future features (v0.2+)

1. **Auto-ducking of non-speech** — sidechain the music/effects bus down when speech is detected.
2. **Speech detection (VAD)** — only compress hard when there's *no* dialogue, so quiet talky
   scenes stay natural (ML-free WebRTC VAD first).
3. **Per-app profiles** — remember "cinema for Plex, night for YouTube" and switch automatically.
4. **Global hotkeys** — nudge intensity up/down without leaving the movie.
5. **A/B bypass toggle** — instantly compare processed vs. raw to hear what it's doing.
6. **Loudness meter overlay** — tiny live LUFS + gain-reduction readout.
7. **Commercial-blast guard** — detect sudden loudness jumps (ad breaks) and clamp them.
8. **Virtual output device** — install an optional loopback sink so *every* app routes through it
   automatically (the "true system-wide" upgrade).
9. **EQ presets for hearing profiles** — "hard-of-hearing", "small laptop speakers", "earbuds".
10. **macOS support via BlackHole / ScreenCaptureKit audio** for the live path.
11. **Headroom/night schedule** — auto-enable night mode after 10pm.
12. **Portable single-file build** (PyInstaller) so non-devs can just double-click it.

## 9. Out of scope (deliberately NOT building)

- A full parametric equalizer or "audiophile" bass/spatial suite — that's FxSound's job.
- A media player. We process audio; we don't play your video.
- Any cloud upload, account, or telemetry. Ever. Local-only is a feature.
- Kernel-mode / signed audio drivers for v1 (loopback capture avoids this).
- Music mastering / DJ loudness matching — different problem, different tool.
- Mobile apps. Desktop-only for now.
