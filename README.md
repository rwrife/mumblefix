# 🔊 mumblefix

**Turn down the explosions, turn up the mumbling.**

A tiny, single-purpose tool that fixes the most-complained-about audio problem of the streaming
era: whispered dialogue you can't hear, then explosions that wake the whole house. `mumblefix`
applies speech-focused dynamic-range compression, a gentle dialogue-clarity EQ, and a true-peak
limiter — controlled by **exactly one knob**, from *Quiet Night* to *Full Cinema*.

No 40-band equalizer. No driver-config text files. No cloud. Just make the voices audible.

> Status: 🚧 early. See [`PLAN.md`](./PLAN.md) for the roadmap.

## Install and test

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```bash
uv sync --group dev
uv run mumblefix --version
uv run mumblefix hello
uv run pytest
```

## Why

- The #1 movie-audio gripe on the internet: dialogue too quiet, effects too loud.
- Existing fixes are either browser-only (Quiet Movie), file-only batch converters
  (Midnight Mode), or big fiddly EQ suites (Equalizer APO, FxSound).
- `mumblefix` is ruthlessly one-job: **the "just make the voices audible" button.**

## Planned usage

```bash
# File mode (v0.1): fix a movie's audio track
mumblefix movie.mkv -o movie.fixed.wav --preset night

# Dial it in by hand (0 = full cinema, 1 = aggressive night mode)
mumblefix movie.mkv -o out.wav --intensity 0.7

# Live mode (v0.4): fix whatever's playing right now
mumblefix live --preset tv
```

## Presets

- **`night`** — aggressive compression, quiet-friendly target. Kids asleep, thin walls.
- **`tv`** — balanced everyday clarity boost.
- **`cinema`** — near-bypass; only tames the worst peaks.

## Non-goals

Not an audiophile EQ, not a media player, not a cloud service. See [`PLAN.md`](./PLAN.md#9-out-of-scope-deliberately-not-building).

## License

MIT
