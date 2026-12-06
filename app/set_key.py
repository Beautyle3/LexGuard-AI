"""把模型 API Key 写入 Windows 用户环境变量。

只写环境变量，不写项目文件、不打印 Key。
运行：
    python set_key.py
会先问写入哪个服务，再粘贴 Key（输入不显示）：
    1 = 硅基流动 SILICONFLOW_API_KEY（默认）
    2 = 智谱 ZHIPUAI_API_KEY
"""

import ctypes
import getpass
import winreg

CHOICES = {
    "1": "SILICONFLOW_API_KEY",
    "2": "ZHIPUAI_API_KEY",
}


def main() -> int:
    choice = input(
        "选择服务：1 硅基流动 SILICONFLOW_API_KEY（默认）/ 2 智谱 ZHIPUAI_API_KEY："
    ).strip()
    if not choice:
        choice = "1"
    env_name = CHOICES.get(choice)
    if env_name is None:
        print("无效选择，请输入 1 或 2。")
        return 1

    key = getpass.getpass(f"粘贴 {env_name}（输入不显示）: ").strip()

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
            winreg.SetValueEx(handle, env_name, 0, winreg.REG_SZ, key)
        ctypes.windll.user32.SendMessageTimeoutW(
            0xFFFF, 0x001A, 0, "Environment", 0, 1000, None
        )
    except OSError as exc:
        print(f"写入失败：{exc}")
        return 1

    print(f"已写入用户环境变量 {env_name}，长度 {len(key)}。")
    print("需要新开终端或重启应用才会读到；已在运行的进程请重启后再用。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())