<p align="center">
  <img src="assets/mouse_battery.png" width="112" alt="Mouse Battery icon">
</p>

<h1 align="center">Mouse Battery</h1>

<p align="center">一个只显示罗技无线鼠标型号与电量的轻量 Windows 工具。</p>

<p align="center">
  <a href="../../releases/latest"><strong>下载最新版 Windows EXE</strong></a>
</p>

<p align="center">
  <img src="docs/g304.png" width="48%" alt="G304 Lightspeed battery">
  <img src="docs/pro-x.png" width="48%" alt="PRO X Wireless battery">
</p>

## 功能

- 直接通过 Logitech HID++ 与 USB 接收器通信。
- 自动显示真实设备型号、电量百分比和充电状态。
- 同时连接多只鼠标时，可用左右箭头切换设备。
- 兼容可充电鼠标与干电池鼠标；设备只报告电压时会明确标注为估算值。
- 不连接、不启动，也不依赖 G HUB 或 Logi Options。
- 不联网、不上传设备信息，不写注册表，也不创建系统服务。
- 使用 Windows 自带 HID 接口，不携带第三方 HID 动态库。
- 单文件 EXE、任务栏图标、跨显示器拖动和紧凑圆角界面。

## 下载与使用

从 [Releases](../../releases/latest) 下载 `MouseBattery.exe`，双击即可运行，无需安装 Python。

如果鼠标处于休眠状态，请先移动鼠标，再点击“刷新电量”。部分电脑上 G HUB 或 Logi Options 可能占用 HID++ 接口；遇到读取失败时，可完全退出相关程序后重试。

发布版目前未进行商业代码签名，因此 Windows SmartScreen 可能显示未知发布者。请只从本仓库 Releases 下载，并在发布说明中核对 SHA256。

## 已测试与兼容范围

当前在 Windows 10 x64 上实测：

- Logitech G304 Lightspeed Wireless Gaming Mouse（干电池）
- Logitech PRO X Wireless（可充电电池）

工具面向通过 Logitech USB 接收器暴露 HID++ 接口的鼠标和轨迹球。其他 HID++ 设备可能可用，但尚未逐一验证；蓝牙直连、充电线直连及非 Logitech 设备不在当前保证范围内。

## 从源码运行

运行时只使用 Python 标准库：

```powershell
python app.pyw
```

命令行诊断：

```powershell
python check_battery.py --debug
```

调试模式可能显示原始 HID 帧和接口信息。提交 Issue 前，请先确认日志中没有你不希望公开的设备标识。

## 构建

推荐使用 64 位 Python 3.11 或更高版本：

```powershell
python -m pip install -r requirements-dev.txt
powershell -ExecutionPolicy Bypass -File .\build_exe.ps1
```

单文件 EXE 会生成到 `dist\MouseBattery.exe`。本仓库不把构建产物提交到主分支，正式二进制文件通过 Releases 发布。

## 卸载

关闭工具后删除 EXE 或项目目录即可；没有额外的系统残留需要清理。

## 许可与声明

本项目采用 [MIT License](LICENSE)。

HID++ 兼容性开发参考了公开协议行为和 [Solaar](https://github.com/pwr-Solaar/Solaar) 项目的互操作实现；本仓库为独立的 Windows 实现，不包含 Solaar 或 LGSTrayBattery 的源码和运行时依赖。

Logitech、G HUB、Logi Options、Apple 和 macOS 等名称或商标归各自权利人所有。本项目是非官方开源工具，与上述公司没有隶属、授权或背书关系。
