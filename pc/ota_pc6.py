# -*- coding: utf-8 -*-
"""
小旺数码 · 电脑端控制台 v6（四步版 / 免激活码）

设计要点：
- 界面照抄手机端四步：① 开监管 ② 装描述文件 ③ 无感安装 ④ 关监管
- 电脑端自身不校验激活码；四步由手机「小旺数码」App 用 root 执行
  （开监管/无感安装/关监管必须设备上有 root，USB 拿不到这个权限）
- 两份描述文件（iOS / iPadOS 18.7.8 90 天延迟）内嵌在 EXE 里：
  · 电脑本地 http://127.0.0.1:8848/ios.mobileconfig 可直接下载
  · 第 2 步给出二维码，手机相机扫一下就进 Safari
- USB：pymobiledevice3 usbmux forward 本地 19488 → 手机 9488
"""
import base64
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import http.server
import socketserver

import qrcode
import qrcode.image.svg

import profiles_data

if getattr(sys, "frozen", False):
    HERE = os.path.dirname(os.path.abspath(sys.argv[0]))
else:
    HERE = os.path.dirname(os.path.abspath(__file__))


def _writable_dir(path):
    """EXE 放在只读目录（Program Files 等）时降级到用户目录"""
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
OUT = os.path.join(HERE, "小旺数码-描述文件")
os.makedirs(OUT, exist_ok=True)

PHONE_PORT = 9488
USB_LOCAL_PORT = 19488
PC_PORT = 8848

BRAND = "小旺数码"
CONTACT = "库克远房老表 · 微信号 13319551049"

IOS_MC = base64.b64decode(profiles_data.IOS_MOBILECONFIG_B64)
IPAD_MC = base64.b64decode(profiles_data.IPAD_MOBILECONFIG_B64)


# ---------------------------------------------------------------- 页面

PAGE = r"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>小旺数码 · 电脑端四步</title>
<style>
*{box-sizing:border-box}
body{margin:0;padding:0 0 28px;font-family:-apple-system,"Microsoft YaHei","PingFang SC",sans-serif;
     color:#1c1f23;background:#f5f6f8;-webkit-font-smoothing:antialiased}
.wrap{max-width:760px;margin:0 auto;padding:0 16px}
.brand{background:linear-gradient(100deg,#1b3f8f,#2a6bd6);color:#fff;padding:18px 20px;border-radius:0 0 16px 16px;
       margin:0 -16px 18px;box-shadow:0 6px 18px rgba(27,63,143,.18)}
.brand b{font-size:22px;letter-spacing:3px}
.brand i{font-style:normal;font-size:12px;opacity:.86;margin-left:10px}
.brand p{margin:6px 0 0;font-size:12px;opacity:.8}

.panel{background:#fff;border:1px solid #e6e9ee;border-radius:14px;padding:14px 16px;margin-bottom:12px}
.rows{display:flex;flex-wrap:wrap;gap:6px 22px;font-size:13px;color:#5a6472}
.rows b{color:#1c1f23;font-weight:600}
.dot{display:inline-block;width:7px;height:7px;border-radius:50%;background:#c8cdd6;margin-right:6px;vertical-align:1px}
.dot.on{background:#22964f}.dot.bad{background:#d9382a}

.card{display:flex;align-items:flex-start;gap:12px;background:#fff;border:1px solid #e6e9ee;
      border-radius:14px;padding:14px 16px;margin-bottom:10px;transition:.15s}
.card.busy{border-color:#2a6bd6;box-shadow:0 0 0 3px rgba(42,107,214,.10)}
.card.ok{border-color:#bfe6cd;background:#fbfefc}
.card.bad{border-color:#f3ccc7;background:#fffbfa}
.num{flex:0 0 26px;width:26px;height:26px;border-radius:50%;background:#c8cdd6;color:#fff;
     font-size:14px;font-weight:700;display:flex;align-items:center;justify-content:center;margin-top:2px}
.card.busy .num{background:#2a6bd6}.card.ok .num{background:#22964f}.card.bad .num{background:#d9382a}
.body{flex:1;min-width:0}
.title{font-size:15.5px;font-weight:600;letter-spacing:.3px}
.desc{font-size:12.5px;color:#78828f;line-height:1.55;margin-top:3px}
.state{font-size:12.5px;margin-top:6px;color:#78828f}
.card.ok .state{color:#22964f}.card.bad .state{color:#d9382a}.card.busy .state{color:#2a6bd6}
.btn{flex:0 0 auto;height:34px;padding:0 16px;border-radius:9px;border:1px solid #d7dce4;background:#fff;
     color:#1c1f23;font-size:13.5px;cursor:pointer}
.btn:hover{background:#f7f9fc}
.btn.pri{background:#2a6bd6;border-color:#2a6bd6;color:#fff}
.btn.pri:hover{background:#1f5cbf}
.btn.danger{background:#fff;border-color:#e8b4ad;color:#c62f21}
.btn.danger:hover{background:#fdf4f3}
.btn:disabled{opacity:.45;cursor:not-allowed}

.tip{font-size:12.5px;line-height:1.6;padding:10px 12px;border-radius:10px;margin:0 0 12px}
.tip.blue{background:#eef4ff;border-left:3px solid #2a6bd6;color:#2b3b55}
.tip.warn{background:#fff8e6;border-left:3px solid #e8a020;color:#6b5320}

#qrbox{display:none;background:#fff;border:1px solid #e6e9ee;border-radius:14px;padding:16px;margin-bottom:12px;text-align:center}
#qrbox svg{width:230px;height:230px;display:block;margin:0 auto 8px}
#qrbox .u{font-family:Consolas,monospace;font-size:12.5px;color:#2a6bd6;word-break:break-all}
#qrbox .h{font-size:13px;color:#5a6472;margin-bottom:10px}

#log{background:#15181d;color:#cfd6df;border-radius:12px;padding:13px 15px;height:210px;overflow:auto;
     white-space:pre-wrap;font:12px/1.6 Consolas,Menlo,monospace}
.foot{display:flex;flex-wrap:wrap;gap:8px;margin:12px 0 14px}
.contact{text-align:center;font-size:12.5px;color:#78828f;line-height:1.7;margin-top:18px}
.contact b{color:#1b3f8f}
</style></head><body>
<div class="wrap">
  <div class="brand"><b>小旺数码</b><i>iOS 18.7.8 延迟升级 · 电脑端四步</i>
    <p>数据线直连手机执行 · 电脑端不需要激活码</p></div>

  <div class="panel">
    <div class="rows">
      <span><span id="d1" class="dot"></span>数据线：<b id="tunnel">未连接</b></span>
      <span><span id="d2" class="dot"></span>手机 App：<b id="licstate">未检测</b></span>
      <span>机器码：<b id="mc">—</b></span>
    </div>
    <div class="foot" style="margin-bottom:0">
      <button class="btn pri" onclick="connect()">连接手机</button>
      <button class="btn" onclick="devices()">检测 USB 设备</button>
      <button class="btn" onclick="refresh()">刷新状态</button>
    </div>
  </div>

  <div class="tip blue">四步必须按顺序做。第 2 步装完描述文件，系统才会认「延迟」这条策略；
    第 3 步是让服务器把 18.7.8 当成「当前版本」推送。第 4 步的时机最关键，卡片里有说明。</div>

  <div class="card" id="c1">
    <div class="num">1</div>
    <div class="body">
      <div class="title">开启监管</div>
      <div class="desc">把设备标记为受监督，软件更新才会出现延迟版本。写的是 CloudConfigurationDetails.plist。</div>
      <div class="state" id="s1">未执行</div>
    </div>
    <button class="btn pri" id="b1" onclick="step(1)">执行</button>
  </div>

  <div class="card" id="c2">
    <div class="num">2</div>
    <div class="body">
      <div class="title">装描述文件（90 天延迟）</div>
      <div class="desc">iPhone 用 iOS 18.7.8、iPad 用 iPadOS 18.7.8，两份都内置在电脑端。点执行后手机会弹 Safari，按提示允许并到「设置」里安装。</div>
      <div class="state" id="s2">未执行</div>
    </div>
    <button class="btn pri" id="b2" onclick="step(2)">执行</button>
  </div>

  <div class="card" id="c3">
    <div class="num">3</div>
    <div class="body">
      <div class="title">装 alternate 补丁（做完必须重启）</div>
      <div class="desc">写入 com.apple.MobileAsset.plist 并清掉资产缓存，让 18.7.8 出现在软件更新里。会重启几个守护进程，属正常。</div>
      <div class="state" id="s3">未执行</div>
    </div>
    <button class="btn pri" id="b3" onclick="step(3)">执行</button>
  </div>

  <div class="card" id="c4">
    <div class="num">4</div>
    <div class="body">
      <div class="title">关闭监管</div>
      <div class="desc">下载到最后一格 / 正在准备更新时再点。关早了更新会消失（从第 3 步重来）；关晚了（已重启完）只能抹掉重装。</div>
      <div class="state" id="s4">未执行</div>
    </div>
    <button class="btn danger" id="b4" onclick="step(4)">执行</button>
  </div>

  <div id="qrbox">
    <div class="h">用手机相机扫这个码 → 打开链接 → 允许 → 设置里安装</div>
    <div id="qrsvg"></div>
    <div class="u" id="qrurl"></div>
    <div class="foot" style="justify-content:center;margin:12px 0 0">
      <button class="btn pri" id="qlan" onclick="showqr('lan')">电脑地址（同一个 Wi-Fi）</button>
      <button class="btn" id="qph" onclick="showqr('phone')">手机本机地址（免 Wi-Fi）</button>
    </div>
    <div class="h" style="margin:10px 0 0" id="qrhint"></div>
  </div>

  <div class="foot">
    <button class="btn" onclick="rebootPhone()">重启手机（第 3 步后必做）</button>
    <button class="btn" onclick="fullstat()">查询完整状态</button>
    <button class="btn" onclick="showqr()">显示第 2 步二维码</button>
    <button class="btn" onclick="openpc()">打开电脑上的描述文件</button>
    <button class="btn danger" onclick="revert()">全部还原</button>
    <button class="btn" onclick="quitapp()">退出程序</button>
  </div>

  <div id="log"></div>

  <div class="contact"><b>小旺数码</b> · 库克远房老表 · 微信号 13319551049<br>
    四步顺序不要颠倒 · 第 4 步看准时机 · 升级完成后再点「全部还原」</div>
</div>
<script>
var busy = false;
function log(s){
  var el = document.getElementById('log');
  var t = new Date().toTimeString().slice(0,8);
  el.textContent += '[' + t + '] ' + s + '\n';
  el.scrollTop = el.scrollHeight;
}
function setCard(n, cls, txt){
  var c = document.getElementById('c' + n), s = document.getElementById('s' + n);
  c.className = 'card' + (cls ? ' ' + cls : '');
  if (txt) s.textContent = txt;
  document.getElementById('b' + n).disabled = (cls === 'busy');
}
function get(p){
  return fetch(p, {cache:'no-store'}).then(function(r){ return r.text(); });
}
function post(p){
  return fetch(p, {method:'POST', body:''}).then(function(r){ return r.text(); });
}
function connect(){
  log('正在建立数据线通道…');
  post('/api/connect').then(function(t){
    log(t);
    return refresh();
  });
}
function devices(){ post('/api/devices').then(log); }
function refresh(){
  return get('/api/state').then(function(t){
    var d = {};
    try { d = JSON.parse(t); } catch(e) {}
    var tun = document.getElementById('tunnel');
    tun.textContent = d.tunnel ? ('已连接 ' + (d.mode || '')) : '未连接';
    document.getElementById('d1').className = 'dot' + (d.tunnel ? ' on' : '');
    document.getElementById('licstate').textContent = d.activated ? '已激活' : (d.reachable ? '未激活' : '未检测');
    document.getElementById('d2').className = 'dot' + (d.activated ? ' on' : (d.reachable ? ' bad' : ''));
    document.getElementById('mc').textContent = d.machine || '—';
    if (d.status) {
      log('手机状态：' + d.status);
      var m;
      if ((m = d.status.match(/监管：(\S+)/)))
        setCard(1, m[1].indexOf('已') === 0 ? 'ok' : '', m[1].indexOf('已') === 0 ? '已开启监管 ✔' : '未开启');
      if ((m = d.status.match(/描述文件：(\d+)\s*个/))) {
        var pc = parseInt(m[1], 10);
        setCard(2, pc > 0 ? 'ok' : '', pc > 0 ? ('已装 ' + pc + ' 个 ✔') : '未安装');
      } else if (/描述文件：读取失败/.test(d.status)) {
        setCard(2, 'bad', '描述文件目录读取失败');
      }
      if ((m = d.status.match(/无感文件：(\S+)/)))
        setCard(3, m[1].indexOf('就位') >= 0 ? 'ok' : '', m[1].indexOf('就位') >= 0 ? 'MobileAsset 已就位 ✔' : '未安装');
    }
    return d;
  });
}
function step(n){
  if (busy) return;
  if (n === 4 && !confirm('确认现在关闭监管？\\n\\n只能在「下载到最后一格」或「正在准备更新」时点。\\n关早了更新会消失，关晚了要抹机。')) return;
  busy = true;
  setCard(n, 'busy', '执行中…');
  log('=== 第 ' + n + ' 步 开始 ===');
  post('/api/step' + n).then(function(t){
    log(t);
    var ok = t.indexOf('成功') >= 0 || t.indexOf('OK') >= 0 || t.indexOf('已就绪') >= 0 || t.indexOf('已开启') >= 0 || t.indexOf('就位') >= 0;
    setCard(n, ok ? 'ok' : 'bad', ok ? '完成 ✔' : '有失败项，看日志');
    busy = false;
    if (n === 2) showqr();
    refresh();
  }).catch(function(e){
    log('错误：' + e); setCard(n, 'bad', '请求失败'); busy = false;
  });
}
function showqr(mode){
  mode = mode || 'lan';
  document.getElementById('qlan').className = 'btn' + (mode === 'lan' ? ' pri' : '');
  document.getElementById('qph').className = 'btn' + (mode === 'phone' ? ' pri' : '');
  get('/api/qrurl?mode=' + mode).then(function(u){
    document.getElementById('qrurl').textContent = u;
    document.getElementById('qrhint').textContent = (mode === 'lan')
      ? '手机和电脑要连同一个 Wi-Fi。这条不经过手机 App，没激活也能装。'
      : '这个是手机自己身上的地址，不用 Wi-Fi，但手机「小旺数码」要开着。';
    return get('/api/qr?d=' + encodeURIComponent(u));
  }).then(function(svg){
    document.getElementById('qrsvg').innerHTML = svg;
    document.getElementById('qrbox').style.display = 'block';
    document.getElementById('qrbox').scrollIntoView({behavior:'smooth', block:'center'});
  });
}
function rebootPhone(){
  if (!confirm('现在重启手机？\n\n第 3 步（补丁）写完必须重启才会生效。\n重启后进 软件更新 停 30~60 秒再下拉刷新。')) return;
  log('正在重启手机…');
  post('/api/reboot').then(function(t){ log(t); });
}
function fullstat(){ post('/api/status').then(function(t){ log('【完整状态】\n' + t); refresh(); }); }
function revert(){
  if (!confirm('把监管、描述文件、无感文件全部还原？')) return;
  log('=== 全部还原 ==='); post('/api/revert').then(log);
}
function openpc(){
  window.open('/ios.mobileconfig', '_blank');
  log('已打开 iOS 描述文件。iPad 版地址：http://127.0.0.1:8848/ipad.mobileconfig');
}
function quitapp(){
  fetch('/api/quit').then(function(){
    document.body.innerHTML = '<div style="padding:60px;text-align:center;font-family:sans-serif">已退出，窗口可以关掉了</div>';
  }).catch(function(){});
}
log('电脑端已就绪。点「连接手机」开始。');
if (location.search.indexOf('qr=1') >= 0) showqr('lan');
refresh();
</script></body></html>"""


# ---------------------------------------------------------------- 工具

def lan_ip():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("223.5.5.5", 80))
        return s.getsockname()[0]
    except Exception:
        return "127.0.0.1"
    finally:
        s.close()


def write_files():
    """把内置的两份描述文件也落一份到 output/，方便手动取用"""
    try:
        with open(os.path.join(OUT, "iOS-18.7.8-90天.mobileconfig"), "wb") as f:
            f.write(IOS_MC)
        with open(os.path.join(OUT, "iPadOS-18.7.8-90天.mobileconfig"), "wb") as f:
            f.write(IPAD_MC)
    except Exception:
        pass


_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def http_request(host, path, data=None, port=PHONE_PORT, timeout=20):
    url = "http://%s:%d%s" % (host, port, path)
    try:
        if data is None:
            with _opener.open(url, timeout=timeout) as r:
                return r.read().decode("utf-8", "replace")
        req = urllib.request.Request(url, data=data, method="POST")
        with _opener.open(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        return "连接失败：%s" % e


# ---------------------------------------------------------------- USB

_fwd_proc = None


def pm3_cmd():
    """打包后 sys.executable 就是 EXE，用 --pm3 内部入口转交给 pymobiledevice3"""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--pm3"]
    return [sys.executable, "-m", "pymobiledevice3"]


def pm3_available():
    try:
        import importlib.util
        if importlib.util.find_spec("pymobiledevice3") is not None:
            return True
    except Exception:
        pass
    try:
        import pymobiledevice3  # noqa: F401
        return True
    except Exception:
        return False


def pm3_run(args, timeout=25):
    try:
        r = subprocess.run(pm3_cmd() + args, capture_output=True, text=True,
                           timeout=timeout, encoding="utf-8", errors="replace")
        return (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return "执行失败：%s" % e


def usb_devices():
    if not pm3_available():
        return "未找到 pymobiledevice3（EXE 打包异常）"
    out = pm3_run(["usbmux", "list"]).strip()
    if not out:
        return "未检测到 USB 设备：检查数据线、iTunes 驱动、手机上点「信任此电脑」"
    try:
        devs = json.loads(out)
        if isinstance(devs, list):
            if not devs:
                return "未检测到 USB 设备：检查数据线、iTunes 驱动、手机上点「信任此电脑」"
            lines = []
            for d in devs:
                lines.append("设备 %s  型号 %s  系统 %s" % (
                    d.get("DeviceName") or d.get("UniqueDeviceID", "")[:12],
                    d.get("ProductType", "?"), d.get("ProductVersion", "?")))
            return "\n".join(lines)
    except Exception:
        pass
    return out


def port_open(host, port, timeout=0.8):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        s.connect((host, port))
        return True
    except Exception:
        return False
    finally:
        s.close()


def usb_start():
    global _fwd_proc
    if port_open("127.0.0.1", USB_LOCAL_PORT):
        return "数据线通道已在运行"
    if not pm3_available():
        return "失败：pymobiledevice3 不可用"
    devs = pm3_run(["usbmux", "list"])
    try:
        parsed = json.loads(devs)
        dev_list = parsed if isinstance(parsed, list) else []
    except Exception:
        dev_list = []
        parsed = None
    if not dev_list:
        msg = "失败：没认出手机。请插好数据线、在手机上点「信任」，Windows 需装 iTunes 驱动。"
        if devs.strip() not in ("", "[]"):
            msg += "\n（设备列表：%s）" % devs.strip()[:300]
        return msg
    try:
        _fwd_proc = subprocess.Popen(
            pm3_cmd() + ["usbmux", "forward", str(USB_LOCAL_PORT), str(PHONE_PORT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=(subprocess.CREATE_NO_WINDOW if hasattr(subprocess, "CREATE_NO_WINDOW") else 0))
    except Exception as e:
        return "失败：启动转发进程出错：%s" % e
    for _ in range(24):
        if port_open("127.0.0.1", USB_LOCAL_PORT):
            return "成功：数据线通道已建立（本地 %d → 手机 %d）。手机「小旺数码」保持前台。" % (USB_LOCAL_PORT, PHONE_PORT)
        time.sleep(0.5)
    return "失败：转发进程起了但端口没通。确认手机「小旺数码」已打开且在前台，再点一次。"


def usb_stop():
    global _fwd_proc
    if _fwd_proc is not None:
        try:
            _fwd_proc.terminate()
            _fwd_proc.wait(timeout=5)
        except Exception:
            pass
        _fwd_proc = None


def phone_host():
    if port_open("127.0.0.1", USB_LOCAL_PORT):
        return "127.0.0.1", USB_LOCAL_PORT, "数据线"
    return None, PHONE_PORT, ""


def ensure_tunnel():
    if phone_host()[0]:
        return True
    msg = usb_start()
    return msg.startswith("成功") or msg.startswith("数据线通道已在运行")


# ---------------------------------------------------------------- 状态

_last = {"status": "", "machine": "", "activated": False, "reachable": False}


def read_state():
    host, port, mode = phone_host()
    if not host:
        _last.update({"reachable": False, "status": "", "tunnel": False})
        return _last
    _last["tunnel"] = True
    _last["mode"] = mode
    lic = http_request(host, "/license", port=port, timeout=4)
    if not lic.startswith("连接失败"):
        _last["reachable"] = True
        m = re.search(r"机器码[:：]\s*(\S+)", lic)
        if m:
            _last["machine"] = m.group(1)
        _last["activated"] = "已激活" in lic and "未激活" not in lic
    st = http_request(host, "/status", port=port, timeout=6)
    if not st.startswith("连接失败"):
        _last["status"] = st.strip()
    return _last


def qr_svg(text):
    img = qrcode.make(text, image_factory=qrcode.image.svg.SvgPathImage,
                      box_size=10, border=1)
    svg = img.to_string().decode()
    svg = re.sub(r'width="[^"]*"', 'width="230"', svg, count=1)
    svg = re.sub(r'height="[^"]*"', 'height="230"', svg, count=1)
    return svg


# ---------------------------------------------------------------- HTTP

class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _send(self, body, ctype="text/plain; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    # ---- GET ----
    def do_GET(self):
        path = urllib.parse.urlparse(self.path)
        p = path.path
        if p == "/":
            self._send(PAGE, "text/html; charset=utf-8")
            return
        if p == "/api/state":
            self._send(json.dumps(read_state(), ensure_ascii=False), "application/json; charset=utf-8")
            return
        if p == "/api/qrurl":
            mode = urllib.parse.parse_qs(path.query).get("mode", ["lan"])[0]
            if mode == "phone":
                self._send("http://127.0.0.1:%d/profile.mobileconfig" % PHONE_PORT)
            else:
                self._send("http://%s:%d/profile.mobileconfig" % (lan_ip(), PC_PORT))
            return
        if p == "/profile.mobileconfig":
            # 自动认机型：iPad 的 UA 里有 iPad 字样
            ua = self.headers.get("User-Agent", "")
            body = IPAD_MC if "iPad" in ua else IOS_MC
            self._send(body, "application/x-apple-aspen-config")
            return
        if p == "/api/qr":
            d = urllib.parse.parse_qs(path.query).get("d", [""])[0]
            try:
                self._send(qr_svg(d), "image/svg+xml; charset=utf-8")
            except Exception as e:
                self._send("二维码生成失败：%s" % e)
            return
        if p == "/ios.mobileconfig":
            self._send(IOS_MC, "application/x-apple-aspen-config")
            return
        if p == "/ipad.mobileconfig":
            self._send(IPAD_MC, "application/x-apple-aspen-config")
            return
        if p == "/api/lan":
            self._send("http://%s:%d/ios.mobileconfig" % (lan_ip(), PC_PORT))
            return
        if p == "/api/quit":
            self._send("ok")
            threading.Timer(0.5, lambda: os._exit(0)).start()
            return
        self._send("小旺数码 电脑端 v6\nGET /  /api/state  /ios.mobileconfig  /ipad.mobileconfig")

    # ---- POST ----
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        p = urllib.parse.urlparse(self.path).path

        if p == "/api/devices":
            self._send(usb_devices())
            return
        if p == "/api/connect":
            self._send(usb_start())
            return

        if p not in ("/api/step1", "/api/step2", "/api/step3", "/api/step4",
                     "/api/status", "/api/revert", "/api/reboot"):
            self._send("未知接口")
            return

        if not ensure_tunnel():
            self._send("通道未建立：先点「连接手机」。手机「小旺数码」要保持前台。")
            return

        host, port, mode = phone_host()
        if not host:
            self._send("通道未建立")
            return

        if p == "/api/reboot":
            self._send("[%s] %s" % (mode, http_request(host, "/reboot", b"", port=port, timeout=25)))
            return

        if p == "/api/status":
            self._send("[%s] %s" % (mode, http_request(host, "/status", port=port, timeout=10)))
            return

        if p == "/api/revert":
            self._send("[%s] %s" % (mode, http_request(host, "/revert", b"", port=port, timeout=90)))
            return

        idx = p[-1]
        timeout = {"1": 60, "2": 45, "3": 150, "4": 90}[idx]
        text = http_request(host, "/step" + idx, b"", port=port, timeout=timeout)
        head = {1: "① 开启监管", 2: "② 装描述文件", 3: "③ 无感安装", 4: "④ 关闭监管"}[int(idx)]
        extra = ""
        if idx == "2":
            extra = ("\n\n【下一步】手机会弹 Safari；没弹就点「显示第 2 步二维码」，用手机相机扫：\n"
                     "电脑地址（同一个 Wi-Fi，不经过手机 App）：http://%s:%d/profile.mobileconfig\n"
                     "手机本机地址（免 Wi-Fi，App 要开着）：http://127.0.0.1:%d/profile.mobileconfig"
                     % (lan_ip(), PC_PORT, PHONE_PORT))
        if idx == "3":
            extra = ("\n\n【下一步】这一步写完必须重启手机才会生效：点界面上的"
                     "「重启手机（第 3 步后必做）」，或手动关机再开机。\n"
                     "重启后进 设置→通用→软件更新，停 30~60 秒再下拉刷新。\n"
                     "还是没有？把手机 App 第 3 步的日志发我，里面会打印三处写入结果。")
        self._send("[%s] %s\n%s%s" % (mode, head, text, extra))


def main():
    write_files()
    httpd = None
    for _ in range(20):
        try:
            class Reusable(socketserver.ThreadingTCPServer):
                allow_reuse_address = True
                daemon_threads = True
            httpd = Reusable(("0.0.0.0", PC_PORT), Handler)
            break
        except OSError:
            time.sleep(0.4)
    if httpd is None:
        print("端口 %d 被占用，请关掉上次的程序再试" % PC_PORT)
        time.sleep(6)
        return
    print("=" * 62)
    print("小旺数码 · 电脑端 v6（四步 / 免激活码）")
    print(CONTACT)
    print("本机界面: http://127.0.0.1:%d/" % PC_PORT)
    print("描述文件: http://127.0.0.1:%d/ios.mobileconfig" % PC_PORT)
    print("=" * 62)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        usb_stop()


if __name__ == "__main__":
    main()
