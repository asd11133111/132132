# -*- coding: utf-8 -*-
"""把两份描述文件编成 Python 常量，供电脑端 EXE 内置（不用外部文件、不联网）。

用法：
    python tools/gen_profiles.py
读取  ../assets/ios1878.mobileconfig 与 ipados1878.mobileconfig，
生成  profiles_data.py（base64）。
"""
import base64
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent


def wrap(data: bytes, per_line: int = 100) -> str:
    """拆成每行 100 字符的字符串字面量，避免单行过长。"""
    b64 = base64.b64encode(data).decode()
    lines = [b64[i:i + per_line] for i in range(0, len(b64), per_line)]
    body = "\n".join('    "%s"' % ln for ln in lines)
    return body


def main():
    ios = (ROOT.parent / "assets" / "ios1878.mobileconfig").read_bytes()
    ipad = (ROOT.parent / "assets" / "ipados1878.mobileconfig").read_bytes()

    out = ROOT / "profiles_data.py"
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("# -*- coding: utf-8 -*-\n")
        f.write("# 由 tools/gen_profiles.py 自动生成，不要手改\n")
        f.write("# iOS 18.7.8 (22H352) / iPadOS 18.7.8 (22H352) 90 天延迟描述文件\n\n")
        f.write("IOS_MOBILECONFIG_B64 = (\n%s\n)\n\n" % wrap(ios))
        f.write("IPAD_MOBILECONFIG_B64 = (\n%s\n)\n" % wrap(ipad))

    print("已生成 %s" % out)
    print("  iOS  %d 字节" % len(ios))
    print("  iPad %d 字节" % len(ipad))


if __name__ == "__main__":
    main()
