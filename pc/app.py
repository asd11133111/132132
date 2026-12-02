# -*- coding: utf-8 -*-
"""
小旺数码 · 电脑端启动器 v6

- 后台起 ota_pc6 的 HTTP 服务（0.0.0.0:8848）
- 用 Edge 的 --app 模式开一个无地址栏窗口，外观就是一个独立 APP
- 装了 pywebview 就用原生窗口
- 带 --pm3 内部入口：打包成 EXE 后仍能扮演 pymobiledevice3 命令行
- 窗口关掉 = 程序退出（不会留一个占着 8848 的僵尸进程）
- 端口被占用时先探测是不是上一次的自己，是就直接把窗口接上去
"""
import os
import sys
import threading
import socketserver
import subprocess
import time
import urllib.request

import urllib.error


def _pm3_main():
    argv = [a for a in sys.argv[1:] if a != "--pm3"]
    sys.argv = ["pymobiledevice3"] + argv
    try:
        from pymobiledevice3.__main__ import main as pm3_main
        code = pm3_main()
    except SystemExit as e:
        code = e.code or 0
    except Exception as e:
        sys.stderr.write("pymobiledevice3 error: %s\n" % e)
        code = 1
    sys.exit(code if isinstance(code, int) else 0)


if "--pm3" in sys.argv:
    _pm3_main()


if getattr(sys, "frozen", False):
    HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
else:
    HERE = os.path.dirname(os.path.abspath(__file__))


def _writable_dir(path):
    try:
        os.makedirs(path, exist_ok=True)
        probe = os.path.join(path, ".write_test")
        with open(probe, "w") as f:
            f.write("x")
        os.remove(probe)
        return path
    except Exception:
        fallback = os.path.join(os.path.expanduser("~"), "小旺数码")
        os.makedirs(fallback, exist_ok=True)
        return fallback


HERE = _writable_dir(HERE)
sys.path.insert(0, HERE)

import ota_pc6  # noqa: E402

URL = "http://127.0.0.1:%d/" % ota_pc6.PC_PORT

_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def msgbox(text, title="小旺数码 · 电脑端"):
    """打包成无控制台窗口后，出错只能靠弹窗，不然用户什么都看不到"""
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, text, title, 0x40)
    except Exception:
        print(text)


def alive():
    """8848 上有没有活着的实例"""
    try:
        with _opener.open(URL, timeout=1.5) as r:
            return r.status == 200
    except Exception:
        return False


def start_server():
    ota_pc6.write_files()

    class ReusableTCPServer(socketserver.ThreadingTCPServer):
        allow_reuse_address = True
        daemon_threads = True

    for _ in range(12):
        try:
            httpd = ReusableTCPServer(("0.0.0.0", ota_pc6.PC_PORT), ota_pc6.Handler)
            threading.Thread(target=httpd.serve_forever, daemon=True).start()
            return httpd
        except OSError:
            time.sleep(0.5)
    return None


def find_edge():
    for p in (
        os.path.expandvars(r"%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%ProgramFiles%\Microsoft\Edge\Application\msedge.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe"),
    ):
        if os.path.exists(p):
            return p
    return None


def open_window():
    """返回窗口进程；None 表示用的是系统默认浏览器（没法跟踪关闭）"""
    edge = find_edge()
    if not edge:
        import webbrowser
        webbrowser.open(URL)
        return None
    profile = os.path.join(HERE, ".edge_profile")
    args = [edge, "--app=" + URL, "--window-size=960,900",
            "--user-data-dir=" + profile, "--no-first-run",
            "--no-default-browser-check"]
    try:
        return subprocess.Popen(args, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)
    except Exception:
        import webbrowser
        webbrowser.open(URL)
        return None


def run_pywebview():
    import webview
    webview.create_window("小旺数码 · 电脑端四步", URL,
                          width=960, height=900, min_size=(760, 600))
    webview.start()


def has_pywebview():
    try:
        import importlib.util
        return importlib.util.find_spec("webview") is not None
    except Exception:
        return False


def main():
    if alive():
        # 上一次的窗口关了但服务还在，或者用户双击了两次：直接把窗口接上去
        open_window()
        return

    httpd = start_server()
    if httpd is None:
        msgbox("端口 %d 被别的程序占用了。\n\n"
               "先关掉占用它的程序（多半是上次的「小旺数码-电脑端」还在后台），再重新打开。"
               % ota_pc6.PC_PORT)
        return

    print("=" * 62)
    print("小旺数码 · 电脑端四步 v6")
    print("服务地址: " + URL)
    print(ota_pc6.CONTACT)
    print("=" * 62)

    if has_pywebview():
        try:
            run_pywebview()
            return
        except Exception as e:
            print("pywebview 启动失败，回退 Edge 窗口: %s" % e)

    proc = open_window()
    if proc is not None:
        # 窗口关掉就退出，别留一个占着 8848 的进程
        t0 = time.time()
        try:
            proc.wait()
        except KeyboardInterrupt:
            pass
        if time.time() - t0 < 3:
            # 3 秒内就退了：说明 Edge 把请求交给了已有实例，窗口其实还在，
            # 服务得继续跑，否则页面会变成空白
            threading.Event().wait()
        ota_pc6.usb_stop()
        os._exit(0)
    else:
        threading.Event().wait()


if __name__ == "__main__":
    main()
