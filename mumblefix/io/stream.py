"""System-audio loopback and playback for live processing."""

import sys
import threading
import time
from types import ModuleType
from collections.abc import Callable

import numpy as np

from mumblefix.core.presets import resolve_intensity
from mumblefix.core.vad import VoiceActivityDetector
from mumblefix.core.commercial_guard import CommercialBlastGuard
from mumblefix.core.bypass import BypassControl
from mumblefix.io.active_app import LiveProfileResolver
from mumblefix.processor import level_matched_bypass, process_live_block


def _soundcard() -> ModuleType:
    try:
        import soundcard
    except (ImportError, OSError) as error:
        raise RuntimeError(f"audio devices are unavailable: {error}") from error
    return soundcard


def get_loopback_microphone(speaker, soundcard_module: ModuleType | None = None):
    sc = soundcard_module or _soundcard()
    if sys.platform.startswith("win"):
        try:
            return sc.get_microphone(speaker.name, include_loopback=True)
        except RuntimeError as error:
            raise RuntimeError(f"WASAPI loopback is not available for {speaker.name}: {error}") from error

    if sys.platform.startswith("linux"):
        microphones = sc.all_microphones(include_loopback=True)
        loopbacks = [mic for mic in microphones if "monitor" in mic.name.casefold() or "loopback" in mic.name.casefold()]
        matching = [mic for mic in loopbacks if speaker.name.casefold() in mic.name.casefold()]
        if matching:
            return matching[0]
        if loopbacks:
            return loopbacks[0]
        raise RuntimeError("No PulseAudio/PipeWire monitor source found; enable a monitor source and try again")

    raise RuntimeError("Live loopback mode is supported on Windows (WASAPI) and Linux (PulseAudio/PipeWire) only")


def list_devices() -> list[str]:
    sc = _soundcard()
    lines = ["Output devices:"]
    lines.extend(f"  {speaker.name}" for speaker in sc.all_speakers())
    lines.append("Loopback input devices:")
    for microphone in sc.all_microphones(include_loopback=True):
        if "monitor" in microphone.name.casefold() or "loopback" in microphone.name.casefold():
            lines.append(f"  {microphone.name}")
    return lines


def process_stream(
    recorder,
    player,
    intensity: float | Callable[[], float],
    sample_rate: int,
    blocksize: int,
    stop: threading.Event,
    vad_detector: VoiceActivityDetector | None = None,
    commercial_guard: CommercialBlastGuard | None = None,
    profile_resolver: Callable[[], tuple[str, float] | None] | None = None,
    default_preset: str = "tv",
    vad_enabled: bool | None = None,
    bypass_control: BypassControl | None = None,
) -> None:
    active_profile: tuple[str, float] | None = None
    next_profile_check = 0.0
    while not stop.is_set():
        now = time.monotonic()
        if profile_resolver is not None and now >= next_profile_check:
            active_profile = profile_resolver()
            next_profile_check = now + 1.0
        default_intensity = intensity() if callable(intensity) else intensity
        active_preset, active_intensity = active_profile or (default_preset, default_intensity)
        block = np.asarray(recorder.record(numframes=blocksize), dtype=np.float32)
        if block.size == 0:
            continue
        if block.ndim == 1:
            block = np.repeat(block[:, np.newaxis], 2, axis=1)
        elif block.shape[1] > 2:
            block = block[:, :2]
        use_vad = active_preset == "night" if vad_enabled is None else vad_enabled
        speech = vad_detector.process(block) if vad_detector is not None and use_vad else False
        processed = process_live_block(block, sample_rate, active_intensity, speech_present=speech)
        if commercial_guard is not None:
            processed = commercial_guard.process_block(processed, sample_rate)
        if bypass_control is not None and bypass_control.enabled:
            processed = level_matched_bypass(block, processed)
        player.play(processed)


def run_live(
    preset: str,
    intensity: float | None,
    output_device: str | None,
    blocksize: int,
    vad: bool | None = None,
    commercial_guard: bool = False,
    commercial_sensitivity: float = 1.0,
    profile_resolver: LiveProfileResolver | None = None,
    stop_event: threading.Event | None = None,
    intensity_provider: Callable[[], float] | None = None,
    status_callback: Callable[[str], None] | None = None,
    bypass_control: BypassControl | None = None,
) -> None:
    sc = _soundcard()
    level = resolve_intensity(preset, intensity)
    speaker = sc.default_speaker() if output_device is None else sc.get_speaker(output_device)
    microphone = get_loopback_microphone(sc.default_speaker(), sc)
    sample_rate = 48000
    stop = stop_event if stop_event is not None else threading.Event()
    use_vad = vad is True or (
        vad is None and (preset == "night" or (profile_resolver is not None and profile_resolver.has_night_profile))
    )
    detector = VoiceActivityDetector(sample_rate) if use_vad else None
    guard = CommercialBlastGuard(commercial_sensitivity) if commercial_guard else None
    message = f"Live processing with {microphone.name} → {speaker.name}; press Ctrl-C to stop."
    if status_callback is None:
        print(message)
    else:
        status_callback(message)
    try:
        with microphone.recorder(samplerate=sample_rate, blocksize=blocksize) as recorder, speaker.player(
            samplerate=sample_rate, blocksize=blocksize
        ) as player:
            process_stream(
                recorder,
                player,
                intensity_provider if intensity_provider is not None else level,
                sample_rate,
                blocksize,
                stop,
                detector,
                guard,
                profile_resolver,
                preset,
                vad,
                bypass_control,
            )
    except KeyboardInterrupt:
        stop.set()
