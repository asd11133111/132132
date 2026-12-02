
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
