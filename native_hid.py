"""Tiny Windows HID wrapper implemented with the system DLLs only.

Only the operations required by this project are exposed.  This keeps the
packaged utility independent from third-party HID binary modules.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes
import re


if not hasattr(ctypes, "WinDLL"):
    raise RuntimeError("这个工具仅支持 Windows。")


setupapi = ctypes.WinDLL("setupapi.dll", use_last_error=True)
hid_dll = ctypes.WinDLL("hid.dll", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32.dll", use_last_error=True)


DIGCF_PRESENT = 0x00000002
DIGCF_DEVICEINTERFACE = 0x00000010
GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
FILE_SHARE_READ = 0x00000001
FILE_SHARE_WRITE = 0x00000002
OPEN_EXISTING = 3
FILE_FLAG_OVERLAPPED = 0x40000000
ERROR_NO_MORE_ITEMS = 259
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0
WAIT_TIMEOUT = 258
INVALID_HANDLE_VALUE = wintypes.HANDLE(-1).value
HIDP_STATUS_SUCCESS = 0x00110000


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("InterfaceClassGuid", GUID),
        ("Flags", wintypes.DWORD),
        ("Reserved", ctypes.c_size_t),
    ]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [
        ("Size", wintypes.ULONG),
        ("VendorID", wintypes.USHORT),
        ("ProductID", wintypes.USHORT),
        ("VersionNumber", wintypes.USHORT),
    ]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [
        ("Usage", wintypes.USHORT),
        ("UsagePage", wintypes.USHORT),
        ("InputReportByteLength", wintypes.USHORT),
        ("OutputReportByteLength", wintypes.USHORT),
        ("FeatureReportByteLength", wintypes.USHORT),
        ("Reserved", wintypes.USHORT * 17),
        ("NumberLinkCollectionNodes", wintypes.USHORT),
        ("NumberInputButtonCaps", wintypes.USHORT),
        ("NumberInputValueCaps", wintypes.USHORT),
        ("NumberInputDataIndices", wintypes.USHORT),
        ("NumberOutputButtonCaps", wintypes.USHORT),
        ("NumberOutputValueCaps", wintypes.USHORT),
        ("NumberOutputDataIndices", wintypes.USHORT),
        ("NumberFeatureButtonCaps", wintypes.USHORT),
        ("NumberFeatureValueCaps", wintypes.USHORT),
        ("NumberFeatureDataIndices", wintypes.USHORT),
    ]


class OVERLAPPED(ctypes.Structure):
    _fields_ = [
        ("Internal", ctypes.c_size_t),
        ("InternalHigh", ctypes.c_size_t),
        ("Offset", wintypes.DWORD),
        ("OffsetHigh", wintypes.DWORD),
        ("hEvent", wintypes.HANDLE),
    ]


hid_dll.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid_dll.HidD_GetAttributes.argtypes = [wintypes.HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid_dll.HidD_GetAttributes.restype = wintypes.BOOLEAN
hid_dll.HidD_GetPreparsedData.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid_dll.HidD_GetPreparsedData.restype = wintypes.BOOLEAN
hid_dll.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid_dll.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid_dll.HidP_GetCaps.restype = ctypes.c_long

setupapi.SetupDiGetClassDevsW.argtypes = [
    ctypes.POINTER(GUID),
    wintypes.LPCWSTR,
    wintypes.HWND,
    wintypes.DWORD,
]
setupapi.SetupDiGetClassDevsW.restype = wintypes.HANDLE
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    ctypes.POINTER(GUID),
    wintypes.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
]
setupapi.SetupDiEnumDeviceInterfaces.restype = wintypes.BOOLEAN
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA),
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.c_void_p,
]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = wintypes.BOOLEAN
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [wintypes.HANDLE]

kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR,
    wintypes.DWORD,
    wintypes.DWORD,
    ctypes.c_void_p,
    wintypes.DWORD,
    wintypes.DWORD,
    wintypes.HANDLE,
]
kernel32.CreateFileW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.ReadFile.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(OVERLAPPED),
]
kernel32.ReadFile.restype = wintypes.BOOLEAN
kernel32.WriteFile.argtypes = [
    wintypes.HANDLE,
    ctypes.c_void_p,
    wintypes.DWORD,
    ctypes.POINTER(wintypes.DWORD),
    ctypes.POINTER(OVERLAPPED),
]
kernel32.WriteFile.restype = wintypes.BOOLEAN
kernel32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.GetOverlappedResult.argtypes = [
    wintypes.HANDLE,
    ctypes.POINTER(OVERLAPPED),
    ctypes.POINTER(wintypes.DWORD),
    wintypes.BOOL,
]
kernel32.GetOverlappedResult.restype = wintypes.BOOLEAN
kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.POINTER(OVERLAPPED)]
kernel32.CancelIoEx.restype = wintypes.BOOLEAN
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOLEAN


def _open_handle(path: str, access: int) -> int:
    handle = kernel32.CreateFileW(
        path,
        access,
        FILE_SHARE_READ | FILE_SHARE_WRITE,
        None,
        OPEN_EXISTING,
        FILE_FLAG_OVERLAPPED,
        None,
    )
    if handle == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), f"无法打开 HID 设备：{path}")
    return handle


def _caps_for_handle(handle: int) -> HIDP_CAPS:
    preparsed = ctypes.c_void_p()
    if not hid_dll.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
        raise OSError(ctypes.get_last_error(), "HidD_GetPreparsedData 失败")
    try:
        caps = HIDP_CAPS()
        status = hid_dll.HidP_GetCaps(preparsed, ctypes.byref(caps))
        if status != HIDP_STATUS_SUCCESS:
            raise OSError(f"HidP_GetCaps 失败：0x{status & 0xFFFFFFFF:08X}")
        return caps
    finally:
        hid_dll.HidD_FreePreparsedData(preparsed)


def enumerate(vendor_id: int = 0, product_id: int = 0) -> list[dict]:
    """Return HID interfaces in a hidapi-compatible dictionary format."""

    hid_guid = GUID()
    hid_dll.HidD_GetHidGuid(ctypes.byref(hid_guid))
    device_info = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(hid_guid), None, None, DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
    )
    if device_info == INVALID_HANDLE_VALUE:
        raise OSError(ctypes.get_last_error(), "SetupDiGetClassDevsW 失败")

    found: list[dict] = []
    try:
        index = 0
        while True:
            interface = SP_DEVICE_INTERFACE_DATA()
            interface.cbSize = ctypes.sizeof(interface)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                device_info, None, ctypes.byref(hid_guid), index, ctypes.byref(interface)
            ):
                error = ctypes.get_last_error()
                if error == ERROR_NO_MORE_ITEMS:
                    break
                raise OSError(error, "SetupDiEnumDeviceInterfaces 失败")
            index += 1

            required = wintypes.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                device_info,
                ctypes.byref(interface),
                None,
                0,
                ctypes.byref(required),
                None,
            )
            detail_buffer = ctypes.create_string_buffer(required.value)
            ctypes.cast(detail_buffer, ctypes.POINTER(wintypes.DWORD))[0] = (
                8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            )
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                device_info,
                ctypes.byref(interface),
                detail_buffer,
                required,
                None,
                None,
            ):
                continue
            path = ctypes.wstring_at(ctypes.addressof(detail_buffer) + 4)

            try:
                handle = _open_handle(path, 0)
                try:
                    attributes = HIDD_ATTRIBUTES()
                    attributes.Size = ctypes.sizeof(attributes)
                    if not hid_dll.HidD_GetAttributes(handle, ctypes.byref(attributes)):
                        continue
                    if vendor_id and attributes.VendorID != vendor_id:
                        continue
                    if product_id and attributes.ProductID != product_id:
                        continue
                    caps = _caps_for_handle(handle)
                finally:
                    kernel32.CloseHandle(handle)
            except OSError:
                continue

            lower_path = path.lower()
            device_group = re.sub(r"&col[0-9a-f]+", "", lower_path)
            # Windows gives each top-level HID collection a final 0000/0001
            # instance suffix.  Strip that suffix so usage-1 and usage-2 paths
            # from the same physical receiver share one pairing key, while the
            # earlier instance token still distinguishes identical receivers.
            device_group = re.sub(r"&[0-9a-f]{4}(?=#)", "", device_group)
            collection_match = lower_path.split("&col")[-1].split("#", 1)[0]
            try:
                collection = int(collection_match, 16)
            except ValueError:
                collection = 0
            interface_match = lower_path.split("&mi_")[-1].split("&", 1)[0]
            try:
                interface_number = int(interface_match, 16)
            except ValueError:
                interface_number = -1
            found.append(
                {
                    "path": path,
                    "vendor_id": int(attributes.VendorID),
                    "product_id": int(attributes.ProductID),
                    "usage_page": int(caps.UsagePage),
                    "usage": int(caps.Usage),
                    "interface_number": interface_number,
                    "collection_number": collection,
                    "device_group": device_group,
                    "product_string": "Logitech HID device",
                    "input_report_length": int(caps.InputReportByteLength),
                    "output_report_length": int(caps.OutputReportByteLength),
                }
            )
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(device_info)
    return found


class device:
    """Small subset of ``hid.device`` used by the battery reader."""

    def __init__(self) -> None:
        self.handle: int | None = None
        self.input_length = 64
        self.output_length = 64
        self._read_buffer = None
        self._read_event = None
        self._read_overlapped = None

    def open_path(self, path: str) -> None:
        self.handle = _open_handle(path, GENERIC_READ | GENERIC_WRITE)
        caps = _caps_for_handle(self.handle)
        self.input_length = max(1, int(caps.InputReportByteLength))
        self.output_length = max(1, int(caps.OutputReportByteLength))

    def set_nonblocking(self, _: int) -> None:
        return

    def _ensure_open(self) -> int:
        if self.handle is None:
            raise OSError("HID 设备未打开")
        return self.handle

    def read(self, _: int) -> list[int]:
        handle = self._ensure_open()
        if self._read_overlapped is None:
            buffer = ctypes.create_string_buffer(self.input_length)
            event = kernel32.CreateEventW(None, True, False, None)
            if not event:
                raise OSError(ctypes.get_last_error(), "CreateEventW 失败")
            overlapped = OVERLAPPED()
            overlapped.hEvent = event
            transferred = wintypes.DWORD()
            completed = kernel32.ReadFile(
                handle,
                buffer,
                self.input_length,
                ctypes.byref(transferred),
                ctypes.byref(overlapped),
            )
            if not completed:
                error = ctypes.get_last_error()
                if error != ERROR_IO_PENDING:
                    kernel32.CloseHandle(event)
                    raise OSError(error, "ReadFile 失败")
                self._read_buffer = buffer
                self._read_event = event
                self._read_overlapped = overlapped
            else:
                kernel32.CloseHandle(event)
                return list(buffer.raw[: transferred.value])

        wait = kernel32.WaitForSingleObject(self._read_event, 1)
        if wait == WAIT_TIMEOUT:
            return []
        if wait != WAIT_OBJECT_0:
            raise OSError(ctypes.get_last_error(), "WaitForSingleObject 失败")

        transferred = wintypes.DWORD()
        if not kernel32.GetOverlappedResult(
            handle,
            ctypes.byref(self._read_overlapped),
            ctypes.byref(transferred),
            False,
        ):
            error = ctypes.get_last_error()
            self._finish_pending_read()
            raise OSError(error, "GetOverlappedResult 失败")
        data = list(self._read_buffer.raw[: transferred.value])
        self._finish_pending_read()
        return data

    def _finish_pending_read(self) -> None:
        if self._read_event is not None:
            kernel32.CloseHandle(self._read_event)
        self._read_buffer = None
        self._read_event = None
        self._read_overlapped = None

    def write(self, data: bytes) -> int:
        handle = self._ensure_open()
        packet = bytes(data).ljust(self.output_length, b"\0")[: self.output_length]
        buffer = ctypes.create_string_buffer(packet, len(packet))
        transferred = wintypes.DWORD()
        event = kernel32.CreateEventW(None, True, False, None)
        if not event:
            raise OSError(ctypes.get_last_error(), "CreateEventW 失败")
        overlapped = OVERLAPPED()
        overlapped.hEvent = event
        try:
            completed = kernel32.WriteFile(
                handle,
                buffer,
                len(packet),
                ctypes.byref(transferred),
                ctypes.byref(overlapped),
            )
            if not completed:
                error = ctypes.get_last_error()
                if error != ERROR_IO_PENDING:
                    raise OSError(error, "WriteFile 失败")
                wait = kernel32.WaitForSingleObject(event, 500)
                if wait != WAIT_OBJECT_0:
                    kernel32.CancelIoEx(handle, ctypes.byref(overlapped))
                    raise OSError("写入 HID 设备超时")
                if not kernel32.GetOverlappedResult(
                    handle, ctypes.byref(overlapped), ctypes.byref(transferred), False
                ):
                    raise OSError(ctypes.get_last_error(), "GetOverlappedResult 失败")
            return int(transferred.value)
        finally:
            kernel32.CloseHandle(event)

    def close(self) -> None:
        if self.handle is not None:
            if self._read_overlapped is not None:
                kernel32.CancelIoEx(self.handle, ctypes.byref(self._read_overlapped))
                kernel32.WaitForSingleObject(self._read_event, 100)
                self._finish_pending_read()
            kernel32.CancelIoEx(self.handle, None)
            kernel32.CloseHandle(self.handle)
            self.handle = None
