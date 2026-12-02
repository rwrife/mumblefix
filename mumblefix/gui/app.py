"""Tkinter one-knob interface for live audio enhancement."""

from queue import Empty, Queue
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from mumblefix.config import load_config
from mumblefix.core.bypass import BypassControl
from mumblefix.core.presets import PRESET_INTENSITIES
from mumblefix.gui.settings import Settings, load_settings, save_settings, settings_path
from mumblefix.io.active_app import LiveProfileResolver
from mumblefix.io.stream import run_live


class Application:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.path = settings_path()
        self.config = load_config()
        default_preset = self.config.default_preset
        default_settings = Settings(self.config.intensity_for(default_preset), default_preset)
        self.settings = load_settings(self.path, default_settings)
        self.intensity = self.settings.intensity
        self.intensity_lock = threading.Lock()
        self.bypass_control = BypassControl()
        self.stop_event = threading.Event()
        self.events: Queue[tuple[str, str]] = Queue()
        self.save_job: str | None = None
        self.icon = None
        self.hotkey_listener = None
        self.tray_ready = False
        self.engine = threading.Thread(target=self.start_engine, name="mumblefix-audio", daemon=True)

        root.title("mumblefix")
        root.attributes("-topmost", True)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.hide)
        frame = ttk.Frame(root, padding=16)
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="Turn down the explosions, turn up the mumbling").pack()
        ttk.Label(frame, text="Quiet Night").pack(side="left", pady=(12, 0))
        ttk.Label(frame, text="Full Cinema").pack(side="right", pady=(12, 0))
        self.position = tk.DoubleVar(value=1 - self.settings.intensity)
        ttk.Scale(frame, from_=0, to=1, variable=self.position, command=self.on_slider, length=320).pack(fill="x", pady=8)
        self.label = ttk.Label(frame)
        self.label.pack()
        self.status = ttk.Label(frame, text="Starting live audio…")
        self.status.pack(pady=(4, 8))
        bypass_controls = ttk.Frame(frame)
        bypass_controls.pack(pady=(0, 8))
        self.bypass_status = ttk.Label(bypass_controls, text="ON")
        self.bypass_status.pack(side="left", padx=6)
        ttk.Button(bypass_controls, text="Toggle bypass (Ctrl+Alt+B)", command=self.toggle_bypass).pack(side="left")
        self.hotkey_status = ttk.Label(frame, text="")
        self.hotkey_status.pack()
        buttons = ttk.Frame(frame)
        buttons.pack(pady=8)
        for preset in PRESET_INTENSITIES:
            ttk.Button(buttons, text=preset.title(), command=lambda name=preset: self.select_preset(name)).pack(
                side="left", padx=3
            )
        ttk.Button(frame, text="Quit", command=self.quit).pack()
        self.update_label()
        self.start_hotkey()
        self.start_tray()
        self.engine.start()
        root.after(100, self.poll_events)

    def current_intensity(self) -> float:
        with self.intensity_lock:
            return self.intensity

    def set_intensity(self, value: float) -> None:
        with self.intensity_lock:
            self.intensity = value

    def update_label(self) -> None:
        name = self.settings.preset or "custom"
        self.label.configure(text=f"{name.title()} · {self.settings.intensity:.0%}")

    def change_settings(self, settings: Settings) -> None:
        self.settings = settings
        self.set_intensity(settings.intensity)
        self.update_label()
        if self.save_job is not None:
            self.root.after_cancel(self.save_job)
        self.save_job = self.root.after(250, self.persist)

    def on_slider(self, value: str) -> None:
        intensity = round(1 - float(value), 4)
        preset = next(
            (name for name in PRESET_INTENSITIES if abs(self.config.intensity_for(name) - intensity) < 0.005),
            None,
        )
        self.change_settings(Settings(intensity, preset))

    def select_preset(self, preset: str) -> None:
        intensity = self.config.intensity_for(preset)
        self.position.set(1 - intensity)
        self.change_settings(Settings(intensity, preset))

    def persist(self) -> bool:
        self.save_job = None
        try:
            save_settings(self.path, self.settings)
        except OSError as error:
            messagebox.showerror("Cannot save settings", f"{self.path}\n{error}", parent=self.root)
            return False
        return True

    def start_engine(self) -> None:
        try:
            profile_resolver = LiveProfileResolver(self.config) if self.config.profiles else None
            run_live(
                self.settings.preset or self.config.default_preset,
                self.current_intensity(),
                self.config.default_device,
                512,
                stop_event=self.stop_event,
                intensity_provider=self.current_intensity,
                status_callback=lambda message: self.events.put(("status", message)),
                profile_resolver=profile_resolver,
                bypass_control=self.bypass_control,
            )
        except (OSError, RuntimeError, ValueError) as error:
            self.stop_event.set()
            self.events.put(("error", str(error)))

    def start_tray(self) -> None:
        try:
            import pystray
            from PIL import Image, ImageDraw

            if not pystray.Icon.HAS_MENU:
                raise RuntimeError("The system tray does not support a show/hide menu")
            image = Image.new("RGB", (64, 64), "#202830")
            draw = ImageDraw.Draw(image)
            draw.rounded_rectangle((27, 8, 37, 56), radius=4, fill="white")
            draw.ellipse((20, 20, 44, 44), fill="#50b878")
            self.icon = pystray.Icon(
                "mumblefix",
                image,
                "mumblefix",
                menu=pystray.Menu(
                    pystray.MenuItem("Show", lambda *_: self.events.put(("show", "")), default=True),
                    pystray.MenuItem("Hide", lambda *_: self.events.put(("hide", ""))),
                    pystray.MenuItem("Quit", lambda *_: self.events.put(("quit", ""))),
                ),
            )
            self.icon.run_detached(setup=self.tray_setup)
        except (ImportError, OSError, RuntimeError) as error:
            self.events.put(("tray-error", str(error)))

    def start_hotkey(self) -> None:
        try:
            from pynput import keyboard

            self.hotkey_listener = keyboard.GlobalHotKeys({"<ctrl>+<alt>+b": self.toggle_bypass})
            self.hotkey_listener.start()
        except (ImportError, OSError, RuntimeError) as error:
            self.events.put(("hotkey-error", str(error)))

    def toggle_bypass(self) -> None:
        enabled = self.bypass_control.toggle()
        self.events.put(("bypass", "BYPASS" if enabled else "ON"))

    def tray_setup(self, icon) -> None:
        try:
            icon.visible = True
        except (OSError, RuntimeError) as error:
            self.events.put(("tray-error", str(error)))
        else:
            self.events.put(("tray-ready", ""))

    def poll_events(self) -> None:
        try:
            while True:
                event, message = self.events.get_nowait()
                if event == "status":
                    self.status.configure(text=message)
                elif event == "error":
                    self.status.configure(text="Live audio stopped")
                    messagebox.showerror("Live audio unavailable", message, parent=self.root)
                elif event == "show":
                    self.show()
                elif event == "hide":
                    self.hide()
                elif event == "quit":
                    if self.quit():
                        return
                elif event == "tray-ready":
                    self.tray_ready = True
                elif event == "tray-error":
                    self.tray_ready = False
                    messagebox.showerror("System tray unavailable", message, parent=self.root)
                elif event == "bypass":
                    self.bypass_status.configure(text=message)
                elif event == "hotkey-error":
                    self.hotkey_status.configure(text=f"Global hotkey unavailable: {message}")
        except Empty:
            pass
        if self.root.winfo_exists():
            self.root.after(100, self.poll_events)

    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()

    def hide(self) -> None:
        if self.tray_ready:
            self.root.withdraw()
        else:
            self.status.configure(text="Tray unavailable; use Quit to exit")

    def quit(self) -> bool:
        if self.save_job is not None:
            self.root.after_cancel(self.save_job)
            self.save_job = None
        if not self.persist():
            return False
        self.stop_event.set()
        if self.icon is not None:
            self.icon.stop()
        if self.hotkey_listener is not None:
            self.hotkey_listener.stop()
        self.engine.join(timeout=2)
        self.root.destroy()
        return True


def main() -> None:
    from tkinter import messagebox

    root = tk.Tk()
    try:
        Application(root)
    except (OSError, ValueError) as error:
        messagebox.showerror("Cannot start mumblefix", str(error), parent=root)
        root.destroy()
        return
    root.mainloop()
