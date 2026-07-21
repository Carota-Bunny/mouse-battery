"""Console diagnostic entry point for the Logitech battery reader."""

from __future__ import annotations

import argparse

from battery_reader import BatteryReaderError, candidate_summary, read_batteries


def main() -> int:
    parser = argparse.ArgumentParser(description="读取罗技无线鼠标电量")
    parser.add_argument("--debug", action="store_true", help="显示候选 HID 接口")
    args = parser.parse_args()

    if args.debug:
        print("HID++ 候选接口：")
        summaries = list(candidate_summary())
        if summaries:
            for line in summaries:
                print(f"  {line}")
        else:
            print("  无")

    try:
        readings = read_batteries(debug=args.debug)
    except BatteryReaderError as exc:
        print(f"读取失败：{exc}")
        return 1

    for reading in readings:
        print(f"{reading.device_name}: {reading.percentage}% · {reading.detail}")
        print(
            f"  device={reading.device_index} PID={reading.product_id:04X} "
            f"feature=0x{reading.feature_id:04X}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
