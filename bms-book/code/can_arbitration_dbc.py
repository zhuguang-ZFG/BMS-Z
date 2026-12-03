#!/usr/bin/env python3
"""标准 CAN 教学帧：手算编解码，可选 cantools + python-can 交叉核对。

仅实现随附 teaching_status.dbc 的一个帧，不是通用 DBC 解析器。
电流正值表示放电，负值表示充电；所有量程只是线缆表示范围。
"""
from __future__ import annotations

import argparse
from decimal import Decimal, InvalidOperation
from importlib.metadata import version
import math
from pathlib import Path
import struct
import sys

FRAME_ID = 0x180
DBC_PATH = Path(__file__).with_name("teaching_status.dbc")
PAYLOAD = struct.Struct("<BhHBBB")
# name -> (factor, offset, minimum, maximum), in on-wire order.
SIGNALS = {
    "soc": (1, 0, 0, 100),
    "current": (0.1, 0, -3276.8, 3276.7),
    "voltage": (0.1, 0, 0, 6553.5),
    "temperature": (1, -40, -40, 215),
    "fault": (1, 0, 0, 255),
    "counter": (1, 0, 0, 255),
}
EXAMPLE = {"soc": 62, "current": 15.0, "voltage": 400.0,
           "temperature": 35, "fault": 0, "counter": 7}


def winner(ids: list[int]) -> int:
    """同类 11 位标准数据帧的 ID 比较；不模拟帧混发或物理总线。"""
    if not ids:
        raise ValueError("empty id list")
    if any(type(frame_id) is not int or not 0 <= frame_id <= 0x7ff for frame_id in ids):
        raise ValueError("ID 必须是 0..0x7FF 的整数（标准数据帧）")
    return min(ids)


def encode_status(signals: dict[str, int | float | Decimal]) -> bytes:
    """显式拒绝越界、非有限数和不在量化网格上的输入，不暗中舍入。"""
    if signals.keys() != SIGNALS.keys():
        raise ValueError(f"字段必须恰好为 {', '.join(SIGNALS)}")
    raw_values = []
    for name, (factor, offset, low, high) in SIGNALS.items():
        value = signals[name]
        if type(value) not in (int, float, Decimal):
            raise ValueError(f"{name}: 必须是有限数值，不能是布尔或字符串")
        number = Decimal(str(value))
        if not number.is_finite() or not Decimal(str(low)) <= number <= Decimal(str(high)):
            raise ValueError(f"{name}: 必须在 [{low}, {high}] 内")
        raw = (number - Decimal(str(offset))) / Decimal(str(factor))
        # 回算后必须与原输入完全相等，防止长小数被 Decimal 运算精度舍入到网格。
        if raw != raw.to_integral_value() or number != raw * Decimal(str(factor)) + Decimal(str(offset)):
            raise ValueError(f"{name}: 必须落在分辨率 {factor}、偏移 {offset} 的网格上")
        raw_values.append(int(raw))
    return PAYLOAD.pack(*raw_values)


def decode_status(frame_id: int, data: bytes | bytearray, *, is_extended_id: bool = False,
                  is_remote_frame: bool = False, is_error_frame: bool = False,
                  is_fd: bool = False) -> dict[str, int | float]:
    """先检查消息身份与帧形态，再解码并检查本例的物理值域。"""
    if type(frame_id) is not int or frame_id != FRAME_ID:
        raise ValueError("ID 必须为教学状态帧 0x180")
    if is_extended_id or is_remote_frame or is_error_frame or is_fd:
        raise ValueError("只接受经典 CAN 的标准数据帧")
    if not isinstance(data, (bytes, bytearray)) or len(data) != PAYLOAD.size:
        raise ValueError("载荷必须恰好是 8 字节")
    result = {}
    for (name, (factor, offset, _, _)), raw in zip(SIGNALS.items(), PAYLOAD.unpack(data), strict=True):
        physical = Decimal(raw) * Decimal(str(factor)) + Decimal(str(offset))
        result[name] = int(physical) if factor == 1 else float(physical)
    encode_status(result)  # 位宽有效仍可能违反 DBC 范围，例如 SOC=101。
    return result


def cross_check() -> dict[str, str | int]:
    """实际运行固定工具对照；依赖缺失或任一不一致均失败。"""
    try:
        import can
        import cantools
    except ImportError as exc:
        raise RuntimeError("请先运行 python -m pip install -r bms-book/requirements-can.txt") from exc

    message = cantools.database.load_file(str(DBC_PATH), strict=True).get_message_by_name("TeachingStatus")
    if message.frame_id != FRAME_ID or message.length != 8 or message.is_extended_frame or message.is_fd:
        raise RuntimeError("DBC 帧身份或长度与教学协议不符")
    # 独立手算向量：-150 的 16 位补码是 FF6A，温度原始值为 35+40=75。
    cases = [
        (EXAMPLE, "3E 96 00 A0 0F 4B 00 07"),
        (EXAMPLE | {"current": -15.0}, "3E 6A FF A0 0F 4B 00 07"),
        ({"soc": 0, "current": -3276.8, "voltage": 0, "temperature": -40,
          "fault": 0, "counter": 0}, "00 00 80 00 00 00 00 00"),
        ({"soc": 100, "current": 3276.7, "voltage": 6553.5, "temperature": 215,
          "fault": 255, "counter": 255}, "64 FF 7F FF FF FF FF FF"),
    ]
    # 直接构造 VirtualBus，避免读取用户的真实硬件接口配置；独立 channel 防串流。
    from can.interfaces.virtual import VirtualBus

    channel = object()
    with VirtualBus(channel=channel) as sender, VirtualBus(channel=channel) as receiver:
        for signals, hex_payload in cases:
            expected = bytes.fromhex(hex_payload)
            if encode_status(signals) != expected or message.encode(signals, strict=True) != expected:
                raise RuntimeError(f"手算字节对账失败: {hex_payload}")
            sender.send(can.Message(arbitration_id=FRAME_ID, is_extended_id=False,
                                    data=expected, check=True), timeout=1.0)
            received = receiver.recv(timeout=1.0)
            if received is None or received.dlc != 8 or bytes(received.data) != expected:
                raise RuntimeError("虚拟总线未收到完整预期载荷")
            own = decode_status(received.arbitration_id, received.data,
                                is_extended_id=received.is_extended_id,
                                is_remote_frame=received.is_remote_frame,
                                is_error_frame=received.is_error_frame, is_fd=received.is_fd)
            external = message.decode(received.data, decode_choices=False,
                                      allow_truncated=False, allow_excess=False)
            for actual in (own, external):
                if actual.keys() != signals.keys() or any(
                    not math.isclose(actual[key], value, rel_tol=0, abs_tol=1e-9)
                    for key, value in signals.items()
                ):
                    raise RuntimeError("物理量对账失败")
    return {"vectors": len(cases), "cantools": version("cantools"), "python-can": version("python-can")}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--cross-check", action="store_true", help="用 cantools 和 python-can 实际交叉验证")
    mode.add_argument("--decode", nargs=2, metavar=("ID", "HEX"),
                      help="解码一帧教学数据。ID 用十进制或 0x 前缀，HEX 是一串十六进制字节")
    mode.add_argument("--encode", nargs="+", metavar="字段=数值",
                      help=f"编码教学数据，必须各填一次：{', '.join(SIGNALS)}；数值不带单位")
    args = parser.parse_args(argv)
    if args.encode is not None:
        signals = {}
        for assignment in args.encode:
            name, separator, value = assignment.partition("=")
            if not separator or not name:
                parser.error(f"应写成 字段=数值：{assignment}")
            if name not in SIGNALS:
                parser.error(f"未知字段 {name}；可用字段：{', '.join(SIGNALS)}")
            if name in signals:
                parser.error(f"{name}: 字段重复，每个字段只能填写一次")
            try:
                # 从文本直接保留十进制精度，不先转 float 再检查量化网格。
                signals[name] = Decimal(value)
            except InvalidOperation:
                parser.error(f"{name}: 必须是十进制数值，不带单位")
        try:
            data = encode_status(signals)
        except ValueError as exc:
            parser.error(str(exc))
        print(f"0x{FRAME_ID:X} [{len(data)}] {data.hex(' ').upper()}")
        print(f"decoded: {decode_status(FRAME_ID, data)}")
        return 0

    if args.decode is not None:
        id_text, hex_payload = args.decode
        try:
            frame_id = int(id_text, 16 if id_text.lower().startswith("0x") else 10)
        except ValueError:
            parser.error("ID 必须是十进制整数或以 0x 开头的十六进制整数")
        try:
            data = bytes.fromhex(hex_payload)
        except ValueError:
            parser.error("载荷必须由成对的十六进制数字组成，字节之间可用空格分隔")
        try:
            signals = decode_status(frame_id, data)
        except ValueError as exc:
            parser.error(str(exc))
        print(f"0x{frame_id:X} [{len(data)}] {data.hex(' ').upper()}")
        print(f"decoded: {signals}")
        return 0

    print(f"arbitration winner among [0x100,0x200,0x50] = 0x{winner([0x100,0x200,0x50]):X}")
    for current in (15.0, -15.0):
        data = encode_status(EXAMPLE | {"current": current})
        print(f"0x180 [{len(data)}] {data.hex(' ').upper()}")
        print(f"decoded: {decode_status(FRAME_ID, data)}")
    print("电流正放电、负充电；温度 raw - 40。教学协议，非厂商 DBC。")
    if args.cross_check:
        try:
            result = cross_check()
        except RuntimeError as exc:
            print(str(exc), file=sys.stderr)
            return 1
        print(f"[PASS] {result['vectors']} hand vectors + DBC + virtual bus; "
              f"cantools={result['cantools']}, python-can={result['python-can']}")
        print("虚拟总线不模拟仲裁、波形、ACK 或硬件 CRC；计数器未做新鲜度验证。")
    return 0


if __name__ == "__main__":
    # Windows 重定向输出也保留 UTF-8，便于课程证据与跨平台检查。
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
