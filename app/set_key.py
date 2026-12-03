"""把 DASHSCOPE_API_KEY 写入 Windows 用户环境变量。

只写环境变量，不写项目文件、不打印 Key。
运行：
    python set_key.py
然后粘贴 Key，按回车（输入不会显示）。
"""

import ctypes
import getpass
import winreg


def main() -> int:
    key = getpass.getpass("粘贴 DASHSCOPE_API_KEY（输入不显示）: ").strip()

    if not key:
        print("没有输入，未写入。")
        return 1
    if any(ch.isspace() for ch in key):
        print("Key 里包含空格或换行，未写入。请只复制 Key 本身。")
        return 1
    if key.startswith("$") or key.lower().startswith("if ") or "GetEnvironmentVariable" in key:
        print("这看起来是一段命令，不是 Key，未写入。")
        return 1
    if len(key) < 20:
        print(f"Key 太短（{len(key)} 字符），未写入。")
        return 1

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            "Environment",
            0,
            winreg.KEY_SET_VALUE,
        ) as handle:
            winreg.SetValueEx(handle, "DASHSCOPE_API_KEY", 0, winreg.REG_SZ, key)
        ctypes.windll.user32.SendMessageTimeoutW(
            0xFFFF, 0x001A, 0, "Environment", 0, 1000, None
        )
    except OSError as exc:
        print(f"写入失败：{exc}")
        return 1

    print(f"已写入用户环境变量，长度 {len(key)}。")
    print("不用重启 Trae，下一步直接告诉我即可。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
