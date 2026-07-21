"""macOS-inspired no-console UI for the Logitech battery reader."""

from __future__ import annotations

import ctypes
from pathlib import Path
import queue
import sys
import threading
import tkinter as tk

from battery_reader import BatteryReaderError, BatteryReading, read_batteries


WINDOW_BG = "#F4F4F6"
CARD_BG = "#FFFFFF"
TEXT = "#1D1D1F"
MUTED = "#86868B"
TRACK = "#E8E8ED"
BLUE = "#0A84FF"
GREEN = "#30D158"
AMBER = "#FF9F0A"
RED = "#FF453A"

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000
SW_HIDE = 0
SW_SHOW = 5
SW_MINIMIZE = 6
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020


def enable_dpi_awareness() -> None:
    """Keep the compact UI sharp and correctly sized on scaled displays."""

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


enable_dpi_awareness()


def resource_path(relative: str) -> Path:
    root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return root / relative


def geometry_position(x: int, y: int) -> str:
    """Return valid Tk geometry coordinates, including negative monitors."""

    x_part = f"+{x}" if x >= 0 else str(x)
    y_part = f"+{y}" if y >= 0 else str(y)
    return f"{x_part}{y_part}"


def compact_device_name(name: str) -> str:
    """Keep the model name while removing generic marketing suffixes."""

    for suffix in (
        " Wireless Gaming Mouse",
        " Wired Gaming Mouse",
        " Gaming Mouse",
        " Wireless Mouse",
    ):
        if name.casefold().endswith(suffix.casefold()):
            compact = name[: -len(suffix)].strip()
            if compact:
                return compact
    return name


def rounded_rectangle(
    canvas: tk.Canvas,
    x1: float,
    y1: float,
    x2: float,
    y2: float,
    radius: float,
    **kwargs: object,
) -> int:
    points = [
        x1 + radius,
        y1,
        x2 - radius,
        y1,
        x2,
        y1,
        x2,
        y1 + radius,
        x2,
        y2 - radius,
        x2,
        y2,
        x2 - radius,
        y2,
        x1 + radius,
        y2,
        x1,
        y2,
        x1,
        y2 - radius,
        x1,
        y1 + radius,
        x1,
        y1,
    ]
    return canvas.create_polygon(points, smooth=True, splinesteps=28, **kwargs)


class BatteryApp(tk.Tk):
    WIDTH = 440
    HEIGHT = 330

    def __init__(self) -> None:
        super().__init__()
        self.title("罗技鼠标电量")
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}")
        self.resizable(False, False)
        self.configure(bg=WINDOW_BG, highlightthickness=0)
        self.overrideredirect(True)
        self._center_window()
        self._set_app_identity()

        self._result_queue: queue.Queue = queue.Queue()
        self._refreshing = False
        self._readings: list[BatteryReading] = []
        self._selected_index = 0
        self._drag_origin = (0, 0)
        self._drag_active = False
        self._native_hwnd_value = 0

        self.canvas = tk.Canvas(
            self,
            width=self.WIDTH,
            height=self.HEIGHT,
            bg=WINDOW_BG,
            bd=0,
            highlightthickness=0,
        )
        self.canvas.pack(fill="both", expand=True)
        self._draw_static_ui()
        self._bind_window_controls()

        self.bind("<Escape>", lambda _event: self.destroy())
        self.bind("<F5>", lambda _event: self.refresh())
        self.bind("<Return>", lambda _event: self.refresh())
        self.bind("<Left>", lambda _event: self._cycle_device(-1))
        self.bind("<Right>", lambda _event: self._cycle_device(1))
        self.after(50, self._apply_native_window_style)
        self.after(150, self.refresh)
        self.after(220, self._poll_result)

    def _set_app_identity(self) -> None:
        try:
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(
                "CarotaBunny.MouseBattery.Desktop"
            )
        except Exception:
            pass
        try:
            self._app_icon = tk.PhotoImage(file=str(resource_path("assets/mouse_battery.png")))
            self.iconphoto(True, self._app_icon)
        except tk.TclError:
            self._app_icon = None
        try:
            self._shell_image = tk.PhotoImage(file=str(resource_path("assets/ui_shell.png")))
        except tk.TclError:
            self._shell_image = None

    def _center_window(self) -> None:
        self.update_idletasks()
        x = max(0, (self.winfo_screenwidth() - self.WIDTH) // 2)
        y = max(0, (self.winfo_screenheight() - self.HEIGHT) // 2 - 28)
        self.geometry(f"{self.WIDTH}x{self.HEIGHT}{geometry_position(x, y)}")

    def _draw_static_ui(self) -> None:
        if self._shell_image is not None:
            self.canvas.create_image(0, 0, anchor="nw", image=self._shell_image)
        else:
            rounded_rectangle(
                self.canvas,
                1,
                1,
                self.WIDTH - 1,
                self.HEIGHT - 1,
                24,
                fill=WINDOW_BG,
                outline="#CACACF",
                width=1,
            )
            rounded_rectangle(
                self.canvas,
                20,
                46,
                self.WIDTH - 20,
                self.HEIGHT - 18,
                22,
                fill=CARD_BG,
                outline="#E2E2E7",
                width=1,
            )

        # macOS-style traffic lights.
        self.close_dot = self.canvas.create_oval(17, 16, 29, 28, fill="#FF5F57", outline="#E0443E")
        self.minimize_dot = self.canvas.create_oval(37, 16, 49, 28, fill="#FEBC2E", outline="#D99A22")
        self.canvas.create_oval(57, 16, 69, 28, fill="#28C840", outline="#1DAD35")
        self.canvas.create_text(
            self.WIDTH / 2,
            22,
            text="Mouse Battery",
            fill="#6E6E73",
            font=("Segoe UI", 9),
        )

        self._draw_mouse_battery_mark(64, 82)
        self.device_item = self.canvas.create_text(
            96,
            78,
            anchor="w",
            text="正在查找罗技鼠标…",
            fill=MUTED,
            font=("Microsoft YaHei UI", 10),
        )
        self.previous_item = self.canvas.create_text(
            338,
            78,
            text="‹",
            fill=BLUE,
            font=("Segoe UI", 17),
            state="hidden",
        )
        self.device_count_item = self.canvas.create_text(
            370,
            78,
            text="1 / 1",
            fill=MUTED,
            font=("Segoe UI", 8),
            state="hidden",
        )
        self.next_item = self.canvas.create_text(
            402,
            78,
            text="›",
            fill=BLUE,
            font=("Segoe UI", 17),
            state="hidden",
        )
        self.canvas.tag_bind(
            self.previous_item, "<Button-1>", lambda _event: self._cycle_device(-1)
        )
        self.canvas.tag_bind(
            self.next_item, "<Button-1>", lambda _event: self._cycle_device(1)
        )

        self.percent_item = self.canvas.create_text(
            self.WIDTH / 2,
            148,
            text="--%",
            fill=TEXT,
            font=("Segoe UI Variable Display", 48, "bold"),
        )
        self.detail_item = self.canvas.create_text(
            self.WIDTH / 2,
            197,
            text="请保持鼠标唤醒",
            fill=MUTED,
            width=340,
            justify="center",
            font=("Microsoft YaHei UI", 9),
        )

        self.track_item = self.canvas.create_line(
            91, 225, 349, 225, fill=TRACK, width=9, capstyle=tk.ROUND
        )
        self.progress_item = self.canvas.create_line(
            91, 225, 92, 225, fill=BLUE, width=9, capstyle=tk.ROUND
        )

        self.refresh_button = rounded_rectangle(
            self.canvas, 145, 253, 295, 292, 19.5, fill="#F0F0F2", outline=""
        )
        self.refresh_text = self.canvas.create_text(
            220,
            272,
            text="刷新电量",
            fill=TEXT,
            font=("Microsoft YaHei UI", 9, "bold"),
        )
        self.canvas.tag_bind(self.refresh_button, "<Button-1>", lambda _event: self.refresh())
        self.canvas.tag_bind(self.refresh_text, "<Button-1>", lambda _event: self.refresh())
        for item in (self.refresh_button, self.refresh_text):
            self.canvas.tag_bind(item, "<Enter>", self._button_enter)
            self.canvas.tag_bind(item, "<Leave>", self._button_leave)

    def _draw_mouse_battery_mark(self, x: int, y: int) -> None:
        self.canvas.create_oval(x - 17, y - 20, x + 9, y + 20, outline=BLUE, width=2)
        self.canvas.create_line(x - 4, y - 19, x - 4, y - 5, fill=BLUE, width=2)
        self.canvas.create_oval(x - 7, y - 12, x - 1, y - 4, fill=BLUE, outline="")
        self.canvas.create_rectangle(x + 6, y + 5, x + 24, y + 16, outline=GREEN, width=2)
        self.canvas.create_rectangle(x + 24, y + 8, x + 27, y + 13, fill=GREEN, outline="")
        self.canvas.create_rectangle(x + 9, y + 8, x + 20, y + 13, fill=GREEN, outline="")

    def _bind_window_controls(self) -> None:
        self.canvas.tag_bind(self.close_dot, "<Button-1>", lambda _event: self.destroy())
        self.canvas.tag_bind(self.minimize_dot, "<Button-1>", lambda _event: self._minimize())
        self.canvas.bind("<ButtonPress-1>", self._begin_drag, add="+")
        self.canvas.bind("<B1-Motion>", self._drag_window, add="+")
        self.canvas.bind("<ButtonRelease-1>", self._end_drag, add="+")

    def _begin_drag(self, event: tk.Event) -> None:
        if event.y > 44:
            self._drag_active = False
            return
        self._drag_active = True
        self._drag_origin = (event.x_root - self.winfo_x(), event.y_root - self.winfo_y())

    def _drag_window(self, event: tk.Event) -> None:
        if not self._drag_active:
            return
        x = event.x_root - self._drag_origin[0]
        y = event.y_root - self._drag_origin[1]
        self.geometry(geometry_position(x, y))

    def _end_drag(self, _event: tk.Event) -> None:
        self._drag_active = False

    def _native_hwnd(self) -> int:
        self.update_idletasks()
        child = int(self.winfo_id())
        parent = int(ctypes.windll.user32.GetParent(child) or 0)
        self._native_hwnd_value = parent or child
        return self._native_hwnd_value

    def _apply_native_window_style(self) -> None:
        """Expose the borderless window in the taskbar and clip real corners."""

        try:
            hwnd = self._native_hwnd()
            user32 = ctypes.windll.user32
            gdi32 = ctypes.windll.gdi32

            get_style = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
            set_style = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
            get_style.restype = ctypes.c_ssize_t
            set_style.restype = ctypes.c_ssize_t
            style = int(get_style(hwnd, GWL_EXSTYLE))
            style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
            set_style(hwnd, GWL_EXSTYLE, style)
            user32.SetWindowPos(
                hwnd,
                0,
                0,
                0,
                0,
                SWP_NOMOVE
                | SWP_NOSIZE
                | SWP_NOZORDER
                | SWP_NOACTIVATE
                | SWP_FRAMECHANGED,
            )

            region = gdi32.CreateRoundRectRgn(
                0, 0, self.WIDTH + 1, self.HEIGHT + 1, 48, 48
            )
            if region:
                user32.SetWindowRgn(hwnd, region, True)

            # Refresh shell registration once so the taskbar picks up the new
            # APPWINDOW style and icon immediately.
            user32.ShowWindow(hwnd, SW_HIDE)
            user32.ShowWindow(hwnd, SW_SHOW)
            self.lift()
        except Exception:
            # The UI remains usable even if a restricted Windows session blocks
            # native style changes.
            pass

    def _minimize(self) -> None:
        try:
            ctypes.windll.user32.ShowWindow(self._native_hwnd(), SW_MINIMIZE)
        except Exception:
            self.iconify()

    def _button_enter(self, _event: tk.Event) -> None:
        if not self._refreshing:
            self.canvas.itemconfigure(self.refresh_button, fill="#E5E5EA")

    def _button_leave(self, _event: tk.Event) -> None:
        if not self._refreshing:
            self.canvas.itemconfigure(self.refresh_button, fill="#F0F0F2")

    def _set_refresh_enabled(self, enabled: bool) -> None:
        self._refreshing = not enabled
        self.canvas.itemconfigure(
            self.refresh_button, fill="#F0F0F2" if enabled else "#F7F7F8"
        )
        self.canvas.itemconfigure(self.refresh_text, fill=TEXT if enabled else "#B0B0B5")

    def refresh(self) -> None:
        if self._refreshing:
            return
        self._set_refresh_enabled(False)
        self._set_navigation_visible(False)
        self.canvas.itemconfigure(self.device_item, text="正在读取罗技设备…", fill=MUTED)
        self.canvas.itemconfigure(self.detail_item, text="请轻轻移动鼠标，避免它处于休眠状态", fill=MUTED)
        self.canvas.itemconfigure(self.percent_item, text="--%", fill=TEXT)
        self._set_progress(0, TRACK)
        threading.Thread(target=self._read_worker, daemon=True).start()

    def _read_worker(self) -> None:
        try:
            readings = read_batteries()
            self._result_queue.put(("ok", readings))
        except Exception as exc:
            self._result_queue.put(("error", exc))

    def _poll_result(self) -> None:
        try:
            kind, payload = self._result_queue.get_nowait()
        except queue.Empty:
            self.after(220, self._poll_result)
            return

        self._set_refresh_enabled(True)
        if kind == "ok":
            self._show_readings(payload)
        else:
            self._show_error(payload)
        self.after(220, self._poll_result)

    def _set_progress(self, percentage: int, color: str) -> None:
        width = 258 * max(0, min(100, percentage)) / 100
        self.canvas.coords(self.progress_item, 91, 225, max(92, 91 + width), 225)
        self.canvas.itemconfigure(self.progress_item, fill=color)

    def _set_navigation_visible(self, visible: bool) -> None:
        state = "normal" if visible else "hidden"
        for item in (self.previous_item, self.device_count_item, self.next_item):
            self.canvas.itemconfigure(item, state=state)

    def _show_readings(self, readings: list[BatteryReading]) -> None:
        previous_identity: tuple[str, int] | None = None
        if self._readings and 0 <= self._selected_index < len(self._readings):
            previous_identity = self._readings[self._selected_index].identity

        self._readings = sorted(
            readings,
            key=lambda item: (
                item.device_name.casefold(),
                item.receiver_key,
                item.device_index,
            ),
        )
        self._selected_index = 0
        if previous_identity is not None:
            for index, reading in enumerate(self._readings):
                if reading.identity == previous_identity:
                    self._selected_index = index
                    break
        self._render_selected_device()

    def _cycle_device(self, direction: int) -> None:
        if self._refreshing or len(self._readings) <= 1:
            return
        self._selected_index = (self._selected_index + direction) % len(self._readings)
        self._render_selected_device()

    def _render_selected_device(self) -> None:
        if not self._readings:
            return
        count = len(self._readings)
        self._set_navigation_visible(count > 1)
        self.canvas.itemconfigure(
            self.device_count_item, text=f"{self._selected_index + 1} / {count}"
        )
        self._show_reading(self._readings[self._selected_index])

    def _show_reading(self, reading: BatteryReading) -> None:
        if reading.percentage <= 15:
            color = RED
        elif reading.percentage <= 35:
            color = AMBER
        else:
            color = GREEN
        name_limit = 27 if len(self._readings) > 1 else 36
        display_name = compact_device_name(reading.device_name)
        if len(display_name) > name_limit:
            display_name = display_name[: name_limit - 1].rstrip() + "…"
        self.canvas.itemconfigure(self.device_item, text=display_name, fill=MUTED)
        self.canvas.itemconfigure(
            self.percent_item, text=f"{reading.percentage}%", fill=color
        )
        self.canvas.itemconfigure(self.detail_item, text=reading.detail, fill=MUTED)
        self._set_progress(reading.percentage, color)

    def _show_error(self, exc: Exception) -> None:
        message = str(exc)
        if not isinstance(exc, BatteryReaderError):
            message = f"读取异常：{message}"
        self._readings = []
        self._selected_index = 0
        self._set_navigation_visible(False)
        self.canvas.itemconfigure(self.device_item, text="暂时无法读取", fill=RED)
        self.canvas.itemconfigure(self.percent_item, text="--%", fill=TEXT)
        self.canvas.itemconfigure(self.detail_item, text=message, fill=MUTED)
        self._set_progress(0, TRACK)


if __name__ == "__main__":
    BatteryApp().mainloop()
