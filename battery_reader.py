"""Minimal Logitech HID++ battery reader for Windows.

The module talks directly to Logitech HID devices through the native Windows
HID APIs. It does not connect to, launch, or depend on Logitech G HUB / Options.
"""

from __future__ import annotations

from dataclasses import dataclass
import time
from typing import Iterable

import native_hid as hid


LOGITECH_VENDOR_ID = 0x046D
SOFTWARE_ID = 0x0A
SHORT_REPORT_ID = 0x10
BATTERY_FEATURES = (0x1000, 0x1004, 0x1001)
_DEVICE_NAME_CACHE: dict[tuple[str, int], str] = {}


class BatteryReaderError(RuntimeError):
    """A user-facing error while discovering or querying the mouse."""


class HidppTimeout(BatteryReaderError):
    """No matching HID++ response arrived before the timeout."""


@dataclass(frozen=True)
class BatteryReading:
    device_name: str
    percentage: int
    status: str
    device_index: int
    product_id: int
    feature_id: int
    voltage_mv: int | None = None
    estimated: bool = False
    receiver_key: str = ""

    @property
    def detail(self) -> str:
        suffix = "（电压估算）" if self.estimated else ""
        voltage = f" · {self.voltage_mv} mV" if self.voltage_mv else ""
        return f"{self.status}{voltage}{suffix}"

    @property
    def identity(self) -> tuple[str, int]:
        return (self.receiver_key, self.device_index)


def enumerate_logitech_hid() -> list[dict]:
    """Return likely HID++ collections, preferring short-report collections."""

    devices = []
    for info in hid.enumerate(LOGITECH_VENDOR_ID, 0):
        usage_page = int(info.get("usage_page") or 0)
        usage = int(info.get("usage") or 0)
        if usage_page != 0xFF00:
            continue
        if usage not in (1, 2):
            continue
        devices.append(info)

    # HID++ short messages normally live on usage 1.  Keep usage 2 as a
    # fallback because receiver descriptors differ across generations.
    devices.sort(
        key=lambda item: (
            0 if int(item.get("usage") or 0) == 1 else 1,
            int(item.get("product_id") or 0),
            int(item.get("interface_number") or -1),
        )
    )
    return devices


class HidppConnection:
    def __init__(
        self, info: dict, peer_info: dict | None = None, timeout_ms: int = 350
    ) -> None:
        self.info = info
        self.timeout_ms = timeout_ms
        self.device = hid.device()
        self.trace: list[str] = []
        self.device.open_path(info["path"])
        self.device.set_nonblocking(1)
        self.peer_device = None
        if peer_info is not None:
            self.peer_device = hid.device()
            self.peer_device.open_path(peer_info["path"])
            self.peer_device.set_nonblocking(1)

    @property
    def read_devices(self):
        if self.peer_device is None:
            return (self.device,)
        return (self.device, self.peer_device)

    def close(self) -> None:
        try:
            self.device.close()
        except Exception:
            pass
        if self.peer_device is not None:
            try:
                self.peer_device.close()
            except Exception:
                pass

    def __enter__(self) -> "HidppConnection":
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _drain(self) -> None:
        for device in self.read_devices:
            for _ in range(30):
                if not device.read(64):
                    break

    def exchange(
        self, request: bytes, timeout_ms: int | None = None, attempts: int = 2
    ) -> bytes:
        if len(request) != 7 or request[0] != SHORT_REPORT_ID:
            raise ValueError("HID++ short requests must contain exactly 7 bytes")

        for _ in range(max(1, attempts)):
            self._drain()
            self.trace.append("TX " + request.hex(" ").upper())
            written = self.device.write(request)
            if written <= 0:
                raise BatteryReaderError("无法向罗技接收器发送 HID++ 请求。")

            deadline = time.monotonic() + (timeout_ms or self.timeout_ms) / 1000
            while time.monotonic() < deadline:
                for read_device in self.read_devices:
                    data = bytes(read_device.read(64))
                    if len(data) < 7:
                        continue
                    if data[0] not in (0x10, 0x11):
                        continue
                    self.trace.append("RX " + data.hex(" ").upper())
                    if data[1] != request[1]:
                        continue

                    # HID++ 1.0 and 2.0 error responses contain the rejected
                    # feature/sub-id and function/address.  Match both fields
                    # before treating the frame as an error for this request;
                    # stale errors from an earlier command may still be queued.
                    if data[2] in (0x8F, 0xFF):
                        if data[3] != request[2] or data[4] != request[3]:
                            continue
                        raise BatteryReaderError(
                            f"HID++ 设备拒绝请求（0x{data[5]:02X}）。"
                        )

                    if data[2] != request[2]:
                        continue
                    if (data[3] & 0x0F) != SOFTWARE_ID:
                        continue
                    return data
                time.sleep(0.005)

        raise HidppTimeout("鼠标没有返回 HID++ 响应。")

    def get_paired_device_count(self) -> int | None:
        """Read the receiver connection count without changing settings."""

        request = bytes([0x10, 0xFF, 0x81, 0x02, 0, 0, 0])
        self._drain()
        try:
            self.device.write(request)
        except Exception:
            return None
        deadline = time.monotonic() + 0.20
        while time.monotonic() < deadline:
            for read_device in self.read_devices:
                data = bytes(read_device.read(64))
                if (
                    len(data) >= 7
                    and data[0] in (0x10, 0x11)
                    and data[1] == 0xFF
                    and data[2] == 0x81
                    and data[3] == 0x02
                ):
                    return max(0, min(6, int(data[5])))
            time.sleep(0.005)
        return None

    def ping(self, device_index: int) -> bool:
        # A fixed non-zero marker is echoed by HID++ 2.0 devices.  Some gaming
        # receivers ignore smaller marker values even though the protocol
        # nominally permits any byte.
        payload = 0x71
        request = bytes(
            [SHORT_REPORT_ID, device_index, 0x00, 0x10 | SOFTWARE_ID, 0, 0, payload]
        )
        try:
            # The first long-report response after opening some Lightspeed
            # receivers can take around one second even while the mouse is
            # awake.  Later feature requests are normally much faster.
            response = self.exchange(request, timeout_ms=3000, attempts=1)
        except BatteryReaderError:
            return False
        return response[2] == 0 and response[6] == payload

    def get_feature_index(self, device_index: int, feature_id: int) -> int | None:
        request = bytes(
            [
                SHORT_REPORT_ID,
                device_index,
                0x00,
                SOFTWARE_ID,
                (feature_id >> 8) & 0xFF,
                feature_id & 0xFF,
                0,
            ]
        )
        try:
            response = self.exchange(request)
        except BatteryReaderError:
            return None
        feature_index = response[4]
        return feature_index if feature_index else None

    def get_device_name(self, device_index: int) -> str:
        feature_index = self.get_feature_index(device_index, 0x0005)
        if feature_index is None:
            return f"罗技无线设备 #{device_index}"

        try:
            response = self.exchange(
                bytes(
                    [SHORT_REPORT_ID, device_index, feature_index, SOFTWARE_ID, 0, 0, 0]
                )
            )
            name_length = response[4]
            if not 0 < name_length <= 80:
                raise BatteryReaderError("设备名称长度无效。")

            name = bytearray()
            while len(name) < name_length:
                response = self.exchange(
                    bytes(
                        [
                            SHORT_REPORT_ID,
                            device_index,
                            feature_index,
                            0x10 | SOFTWARE_ID,
                            len(name),
                            0,
                            0,
                        ]
                    )
                )
                name.extend(response[4:7])
            return bytes(name[:name_length]).decode("utf-8", errors="replace").strip("\0")
        except BatteryReaderError:
            return f"罗技无线设备 #{device_index}"

    def get_device_type(self, device_index: int) -> int | None:
        """Return the HID++ device type (3 mouse, 5 trackball) when exposed."""

        feature_index = self.get_feature_index(device_index, 0x0005)
        if feature_index is None:
            return None
        try:
            response = self.exchange(
                bytes(
                    [
                        SHORT_REPORT_ID,
                        device_index,
                        feature_index,
                        0x20 | SOFTWARE_ID,
                        0,
                        0,
                        0,
                    ]
                )
            )
        except BatteryReaderError:
            return None
        return int(response[4])

    def get_cached_device_name(self, device_index: int) -> str:
        receiver_key = str(
            self.info.get("device_group")
            or self.info.get("path")
            or self.info.get("product_id")
            or "logitech"
        )
        cache_key = (receiver_key, device_index)
        fallback = f"罗技无线设备 #{device_index}"
        name = self.get_device_name(device_index)
        if name and name != fallback:
            _DEVICE_NAME_CACHE[cache_key] = name
            return name
        return _DEVICE_NAME_CACHE.get(cache_key, fallback)

    def get_battery(self, device_index: int) -> BatteryReading | None:
        product_id = int(self.info.get("product_id") or 0)
        receiver_key = str(
            self.info.get("device_group")
            or self.info.get("path")
            or f"PID-{product_id:04X}"
        )

        for feature_id in BATTERY_FEATURES:
            feature_index = self.get_feature_index(device_index, feature_id)
            if feature_index is None:
                continue

            function = 0x10 if feature_id == 0x1004 else 0x00
            request = bytes(
                [
                    SHORT_REPORT_ID,
                    device_index,
                    feature_index,
                    function | SOFTWARE_ID,
                    0,
                    0,
                    0,
                ]
            )
            try:
                response = self.exchange(request, timeout_ms=500)
            except BatteryReaderError:
                continue

            if feature_id in (0x1000, 0x1004):
                percentage = max(0, min(100, int(response[4])))
                status = _status_from_code(response[6])
                device_type = self.get_device_type(device_index)
                if device_type is not None and device_type not in (0x03, 0x05):
                    return None
                device_name = self.get_cached_device_name(device_index)
                return BatteryReading(
                    device_name=device_name,
                    percentage=percentage,
                    status=status,
                    device_index=device_index,
                    product_id=product_id,
                    feature_id=feature_id,
                    receiver_key=receiver_key,
                )

            voltage_mv = (int(response[4]) << 8) | int(response[5])
            status = _status_from_voltage_flags(response[6])
            device_type = self.get_device_type(device_index)
            if device_type is not None and device_type not in (0x03, 0x05):
                return None
            device_name = self.get_cached_device_name(device_index)
            return BatteryReading(
                device_name=device_name,
                percentage=_estimate_percent_from_voltage(voltage_mv),
                status=status,
                device_index=device_index,
                product_id=product_id,
                feature_id=feature_id,
                voltage_mv=voltage_mv,
                estimated=True,
                receiver_key=receiver_key,
            )

        return None


def _status_from_code(code: int) -> str:
    return {
        0: "使用电池",
        1: "正在充电",
        2: "正在充电",
        3: "已充满",
        4: "正在充电",
    }.get(code, "状态未知")


def _status_from_voltage_flags(flags: int) -> str:
    if not (flags & 0x80):
        return "使用电池"
    return {0: "正在充电", 1: "已充满", 2: "未充电"}.get(
        flags & 0x07, "状态未知"
    )


def _estimate_percent_from_voltage(millivolts: int) -> int:
    # Conservative piecewise estimate for a single-cell Li-ion battery.  It is
    # used only when the device exposes voltage but not a native percentage.
    points = (
        (3500, 0),
        (3600, 10),
        (3700, 25),
        (3800, 45),
        (3900, 60),
        (4000, 75),
        (4100, 90),
        (4200, 100),
    )
    if millivolts <= points[0][0]:
        return 0
    if millivolts >= points[-1][0]:
        return 100
    for (low_mv, low_pc), (high_mv, high_pc) in zip(points, points[1:]):
        if low_mv <= millivolts <= high_mv:
            ratio = (millivolts - low_mv) / (high_mv - low_mv)
            return round(low_pc + ratio * (high_pc - low_pc))
    return 0


def read_batteries(debug: bool = False) -> list[BatteryReading]:
    candidates = enumerate_logitech_hid()
    if not candidates:
        raise BatteryReaderError("没有发现罗技 HID++ 接收器。")

    open_errors = 0
    diagnostic_trace: list[str] = []
    all_readings: list[BatteryReading] = []
    short_candidates = [item for item in candidates if int(item.get("usage") or 0) == 1]
    if not short_candidates:
        short_candidates = candidates

    for info in short_candidates:
        info_group = str(info.get("device_group") or "")
        peer_info = next(
            (
                item
                for item in candidates
                if int(item.get("usage") or 0) == 2
                and item.get("path") != info.get("path")
                and (
                    (
                        info_group
                        and str(item.get("device_group") or "") == info_group
                    )
                    or (
                        not info_group
                        and int(item.get("product_id") or 0)
                        == int(info.get("product_id") or 0)
                        and int(item.get("interface_number") or -1)
                        == int(info.get("interface_number") or -1)
                    )
                )
            ),
            None,
        )
        try:
            with HidppConnection(info, peer_info) as connection:
                paired_count = connection.get_paired_device_count()
                readings: list[BatteryReading] = []
                responsive_slots = 0
                for device_index in range(1, 7):
                    if not connection.ping(device_index):
                        continue
                    responsive_slots += 1
                    reading = connection.get_battery(device_index)
                    if reading is not None:
                        readings.append(reading)
                    if paired_count is not None and responsive_slots >= paired_count:
                        break
                all_readings.extend(readings)
                diagnostic_trace.extend(connection.trace[-30:])
        except (OSError, PermissionError):
            open_errors += 1
        except Exception as exc:
            # Try the next vendor-defined collection.  The diagnostic CLI can
            # still expose candidate metadata without crashing the GUI.
            diagnostic_trace.append(f"{type(exc).__name__}: {exc}")
            continue

    if all_readings:
        return all_readings
    if open_errors:
        raise BatteryReaderError(
            "接收器被其他程序占用。请完全退出 G HUB/Logi Options 后重试。"
        )
    message = "已发现接收器，但没有读到电量。请移动鼠标后再次刷新。"
    if debug and diagnostic_trace:
        message += "\n诊断跟踪：\n" + "\n".join(diagnostic_trace)
    raise BatteryReaderError(message)


def candidate_summary() -> Iterable[str]:
    for info in enumerate_logitech_hid():
        yield (
            f"PID={int(info.get('product_id') or 0):04X} "
            f"usage={int(info.get('usage_page') or 0):04X}:"
            f"{int(info.get('usage') or 0):04X} "
            f"interface={info.get('interface_number')} "
            f"product={info.get('product_string') or ''}"
        )
