# -*- coding: utf-8 -*-
"""供应商销售分析 · 本地网页入口（仅用 Python 标准库，无需 Flask）。

运行：
    python web_app.py            # 自动打开浏览器
    python web_app.py --no-browser

默认演示模式，使用 demo_data/ 中的虚构数据；真实模式见 README。
"""

import argparse
import json
import os
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

import config
import run_analysis

JOB = {
    "status": "idle", "step": 0, "total": run_analysis.TOTAL_STEPS,
    "message": "", "output": "", "error": "", "stats": None,
}
JOB_LOCK = threading.Lock()


def _update(**kwargs):
    with JOB_LOCK:
        JOB.update(kwargs)


def _snapshot():
    with JOB_LOCK:
        return dict(JOB)


def _run_job(params):
    try:
        def progress(step, total, message):
            _update(step=step, total=total, message=message)

        path, stats = run_analysis.run(params, progress=progress)
        _update(status="done", step=run_analysis.TOTAL_STEPS, message="全部完成",
                output=path, error="", stats=stats)
    except Exception as exc:
        traceback.print_exc()
        _update(status="error", message="运行失败", error=str(exc), output="", stats=None)


class Handler(BaseHTTPRequestHandler):
    server_version = "SupplierSales/1.0"

    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, content_type="application/json; charset=utf-8"):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        length = int(self.headers.get("Content-Length", "0") or 0)
        if not length:
            return {}
        raw = self.rfile.read(length)
        try:
            return json.loads(raw.decode("utf-8"))
        except ValueError:
            return {}

    def do_GET(self):
        path = urlparse(self.path).path
        if path == "/":
            self._send(200, HTML, "text/html; charset=utf-8")
        elif path == "/api/options":
            self._send(200, config.load_options())
        elif path == "/api/meta":
            meta = {
                "demo": config.is_demo(),
                "output_dir": config.OUTPUT_DIR,
                "base_dir": config.BASE_DIR,
                "steps": run_analysis.TOTAL_STEPS,
            }
            if config.is_demo():
                import demo_data
                meta["demo_suppliers"] = [
                    {"code": s["code"], "region": s["region"], "country": s["country"]}
                    for s in demo_data.SUPPLIERS
                ]
            self._send(200, meta)
        elif path == "/api/status":
            self._send(200, _snapshot())
        elif path == "/favicon.ico":
            self._send(204, b"", "image/x-icon")
        else:
            self._send(404, {"ok": False, "msg": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._read_json()

        if path == "/api/options":
            try:
                saved = config.save_options(data)
            except ValueError as exc:
                self._send(400, {"ok": False, "msg": str(exc)})
                return
            self._send(200, {"ok": True, "options": saved})
            return

        if path == "/api/start":
            with JOB_LOCK:
                if JOB["status"] == "running":
                    self._send(409, {"ok": False, "msg": "已有任务正在运行，请等待完成"})
                    return
                JOB.update(status="running", step=0, total=run_analysis.TOTAL_STEPS,
                           message="准备开始 ...", output="", error="", stats=None)

            params = {
                "USERNAME": os.environ.get("REPORT_USERNAME", ""),
                "PASSWORD": os.environ.get("REPORT_PASSWORD", ""),
                "SUPPLIER_CODE": str(data.get("code", "")).strip(),
                "SUPPLIER_NAME": str(data.get("name", "")).strip(),
                "SUPPLIER_REGION": str(data.get("region", "")).strip(),
                "STOCK_REGION": str(data.get("country", "")).strip(),
            }
            missing = [k for k in ("SUPPLIER_CODE", "SUPPLIER_NAME", "SUPPLIER_REGION", "STOCK_REGION")
                       if not params[k]]
            if missing:
                _update(status="idle")
                self._send(400, {"ok": False, "msg": "参数缺失：%s" % "、".join(missing)})
                return
            threading.Thread(target=_run_job, args=(params,), daemon=True).start()
            self._send(200, {"ok": True})
            return

        self._send(404, {"ok": False, "msg": "not found"})


HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>供应商销售分析</title>
<style>
  :root{--bg:#f5f6f8;--card:#fff;--line:#e2e5ea;--text:#1f2733;--muted:#6b7280;--blue:#2563eb;--green:#16a34a;--red:#dc2626;--amber:#d97706}
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font-family:"Microsoft YaHei","Segoe UI",sans-serif;font-size:14px}
  .wrap{max-width:1000px;margin:26px auto;padding:0 18px}
  h1{font-size:22px;margin:0 0 4px;display:flex;align-items:center;gap:10px}
  .sub{color:var(--muted);margin-bottom:18px}
  .badge{font-size:12px;font-weight:600;padding:3px 10px;border-radius:20px;background:#eff6ff;color:var(--blue);border:1px solid #bfdbfe}
  .badge.real{background:#fff7ed;color:var(--amber);border-color:#fed7aa}
  .tabs{display:flex;gap:8px;margin-bottom:16px}
  .tab{padding:9px 18px;border:1px solid var(--line);background:#fff;border-radius:8px;cursor:pointer;color:var(--muted)}
  .tab.on{background:var(--blue);border-color:var(--blue);color:#fff}
  .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:22px;margin-bottom:16px}
  .card h2{font-size:16px;margin:0 0 16px}
  label{display:block;font-weight:600;margin:12px 0 6px}
  select,input{width:100%;padding:9px 11px;border:1px solid #cbd0d8;border-radius:7px;background:#fff;color:var(--text);font-size:14px}
  .btn{border:0;border-radius:8px;padding:10px 20px;cursor:pointer;font-size:14px;font-weight:600}
  .btn.primary{background:var(--blue);color:#fff}
  .btn.primary:disabled{background:#9ca3af;cursor:not-allowed}
  .btn.ghost{background:#fff;border:1px solid var(--line);color:var(--text)}
  .btn.small{padding:5px 11px;font-size:12px}
  .btn.danger{background:#fff;border:1px solid #fca5a5;color:var(--red)}
  .row{display:flex;gap:12px;align-items:end;flex-wrap:wrap}
  .row>div{flex:1;min-width:190px}
  .hint{color:var(--muted);font-size:12px;margin-top:5px;line-height:1.6}
  .msg{margin-top:14px;padding:11px 14px;border-radius:7px;display:none}
  .msg.ok{display:block;background:#ecfdf5;color:#065f46;border:1px solid #a7f3d0}
  .msg.err{display:block;background:#fef2f2;color:#991b1b;border:1px solid #fecaca}
  .steps{margin-top:18px;border-top:1px solid var(--line);padding-top:14px;display:none}
  .steps.show{display:block}
  .step{display:flex;gap:10px;align-items:center;padding:5px 0;color:var(--muted)}
  .step .dot{width:20px;height:20px;border-radius:50%;background:#e5e7eb;color:#fff;display:grid;place-items:center;font-size:11px;flex:none}
  .step.done{color:var(--green)}
  .step.done .dot{background:var(--green)}
  .step.active{color:var(--blue);font-weight:600}
  .step.active .dot{background:var(--blue)}
  .step.fail{color:var(--red)}
  .step.fail .dot{background:var(--red)}
  table{width:100%;border-collapse:collapse;margin-bottom:10px}
  th,td{padding:7px 8px;border:1px solid var(--line);text-align:left}
  th{background:#f3f4f6;font-size:12px;color:var(--muted)}
  td input{padding:6px 8px}
  .sec{margin-bottom:24px}
  .sec h3{font-size:14px;margin:0 0 8px}
  .paths{font-family:Consolas,monospace;word-break:break-all}
  .pill{display:inline-block;padding:3px 9px;border-radius:12px;background:#eff6ff;color:var(--blue);font-size:12px}
  .metrics{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin-top:14px}
  .metric{background:#f8fafc;border:1px solid var(--line);border-radius:10px;padding:12px 14px}
  .metric b{display:block;font-size:20px;color:var(--blue)}
  .metric span{color:var(--muted);font-size:12px}
  .kv{line-height:2}
  code{background:#f3f4f6;padding:1px 6px;border-radius:4px;font-family:Consolas,monospace}
  .demo-tip{background:#fffbeb;border:1px solid #fde68a;color:#92400e;padding:10px 14px;border-radius:8px;margin-bottom:16px;font-size:13px;line-height:1.7}
</style>
</head>
<body>
<div class="wrap">
  <h1>供应商销售分析 <span class="badge" id="modeBadge">演示模式</span></h1>
  <div class="sub">选供应商与地区 → 点击开始 → 自动下载、匹配库存、拆分平台、生成带涨跌标记的分析表</div>

  <div class="demo-tip" id="modeTip"></div>

  <div class="tabs">
    <div class="tab on" onclick="show('run')">运行分析</div>
    <div class="tab" onclick="show('settings')">选项维护</div>
    <div class="tab" onclick="show('about')">关于</div>
  </div>

  <div id="tab-run">
    <div class="card">
      <h2>分析参数</h2>
      <div class="row">
        <div><label>供应商</label><input id="supSearch" placeholder="输入代码或名称筛选，如 S1001" oninput="filterSuppliers()"><select id="supplier" style="margin-top:6px" onchange="onSupplierChange()"></select><div class="hint">先输入关键字筛选，再从下拉框选择</div></div>
        <div><label>区域</label><select id="region"></select></div>
        <div><label>国家（库存）</label><select id="country"></select></div>
      </div>
      <div style="margin-top:20px"><button class="btn primary" id="startBtn" onclick="startRun()">开始运行</button></div>
      <div class="steps" id="steps"></div>
      <div class="msg" id="okMsg"></div>
      <div class="msg" id="errMsg"></div>
    </div>
  </div>

  <div id="tab-settings" style="display:none">
    <div class="card">
      <h2>选项维护 <span class="pill">保存后立刻生效</span></h2>
      <div class="sec">
        <h3>供应商（代码 + 名称）</h3>
        <table id="supTable"><thead><tr><th style="width:35%">供应商代码</th><th>供应商名称</th><th style="width:70px">操作</th></tr></thead><tbody></tbody></table>
        <button class="btn ghost small" onclick="addRow('supTable')">+ 添加供应商</button>
      </div>
      <div class="sec">
        <h3>区域</h3>
        <table id="regTable"><thead><tr><th>区域</th><th style="width:70px">操作</th></tr></thead><tbody></tbody></table>
        <button class="btn ghost small" onclick="addRow('regTable')">+ 添加区域</button>
      </div>
      <div class="sec">
        <h3>国家（库存）</h3>
        <table id="ctryTable"><thead><tr><th>国家</th><th style="width:70px">操作</th></tr></thead><tbody></tbody></table>
        <button class="btn ghost small" onclick="addRow('ctryTable')">+ 添加国家</button>
      </div>
      <button class="btn primary" onclick="saveOptions()">保存全部修改</button>
      <div class="msg" id="optMsg"></div>
    </div>
  </div>

  <div id="tab-about" style="display:none">
    <div class="card">
      <h2>这个工具解决什么问题</h2>
      <div class="kv">
        <p>把原本需要手工完成的链路压缩成一次点击：</p>
        <p>登录报表站 → 下载产品主数据 / 销售明细 / 海外库存 → Excel VLOOKUP 匹配库存 → 按 eBay / Amazon 拆表 → 按 SKU × 月份透视 → 手工标涨跌颜色 → 清理中间文件并归档。</p>
        <p>现在：网页选供应商 → 点「开始运行」→ 约 1 分钟后拿到可直接汇报的成品 Excel。</p>
      </div>
      <div class="metrics">
        <div class="metric"><b>25 → 1</b><span>单次耗时（分钟）</span></div>
        <div class="metric"><b>100%</b><span>SKU 覆盖率（缺失库存填 0）</span></div>
        <div class="metric"><b>2</b><span>自动拆分平台</span></div>
        <div class="metric"><b>0</b><span>手工 VLOOKUP / 透视 / 配色</span></div>
      </div>
    </div>
    <div class="card">
      <h2>技术说明</h2>
      <div class="kv">
        <p>后端：Python 标准库 <code>http.server</code> + OpenPyXL；无 Flask、无前端构建。</p>
        <p>数据层：演示模式读取本地虚构报表；真实模式通过环境变量接入报表站，代码中仅保留通用适配层。</p>
        <p>可靠性：临时目录隔离、失败即中止、错误日志脱敏、同名成品覆盖前先完整生成。</p>
      </div>
    </div>
  </div>
</div>

<script>
const $=id=>document.getElementById(id);
function show(name){
  ['run','settings','about'].forEach(n=>$('tab-'+n).style.display = n===name?'':'none');
  document.querySelectorAll('.tab').forEach((t,i)=>t.classList.toggle('on', ['run','settings','about'][i]===name));
}
function fillSelect(el, items, fmt, valKey){
  el.innerHTML='';
  items.forEach(it=>{const o=document.createElement('option');o.value=valKey(it);o.textContent=fmt(it);el.appendChild(o);});
}
let OPTS={suppliers:[],regions:[],countries:[]},ALL_SUPPLIERS=[],META={},lastSupCode=null;
async function loadMeta(){
  META=await (await fetch('/api/meta')).json();
  const badge=$('modeBadge'), tip=$('modeTip');
  if(META.demo){
    badge.textContent='演示模式';
    tip.innerHTML='当前为<b>演示模式</b>：使用 <code>demo_data/</code> 中的虚构数据，不会连接任何外部系统，可放心点击运行。成品输出到 <code>'+esc(shortPath(META.output_dir))+'</code>。';
  }else{
    badge.textContent='真实模式'; badge.classList.add('real');
    tip.innerHTML='当前为<b>真实模式</b>：将从报表站下载数据，请确认环境变量与网络配置。成品输出到 <code>'+esc(shortPath(META.output_dir))+'</code>。';
  }
}
async function loadOptions(){
  OPTS=await (await fetch('/api/options')).json();
  ALL_SUPPLIERS=OPTS.suppliers.slice();
  filterSuppliers();
  fillSelect($('region'),OPTS.regions,s=>s,s=>s);
  fillSelect($('country'),OPTS.countries,s=>s,s=>s);
  buildTables();
  onSupplierChange();
}
function shortPath(p){
  if(META.base_dir && p && p.indexOf(META.base_dir)===0)return p.slice(META.base_dir.length+1);
  return p;
}
function onSupplierChange(){
  if(!META.demo||!META.demo_suppliers)return;
  const selected=$('supplier').value;if(!selected)return;
  const code=JSON.parse(selected).code;lastSupCode=code;
  const hit=META.demo_suppliers.filter(s=>s.code===code)[0];
  if(!hit)return;
  if(Array.from($('region').options).some(o=>o.value===hit.region))$('region').value=hit.region;
  if(Array.from($('country').options).some(o=>o.value===hit.country))$('country').value=hit.country;
}
function filterSuppliers(){
  const q=($('supSearch')?$('supSearch').value:'').trim().toLowerCase();
  const list=q?ALL_SUPPLIERS.filter(s=>s.code.toLowerCase().includes(q)||s.name.toLowerCase().includes(q)):ALL_SUPPLIERS;
  fillSelect($('supplier'),list,s=>s.code+'  -  '+s.name,s=>JSON.stringify(s));
  const v=$('supplier').value;
  const code=v?JSON.parse(v).code:null;
  if(code!==lastSupCode){lastSupCode=code;onSupplierChange();}
}
function buildTables(){
  const sb=$('supTable').querySelector('tbody');sb.innerHTML='';
  OPTS.suppliers.forEach(s=>{const tr=document.createElement('tr');
    tr.innerHTML='<td><input value="'+esc(s.code)+'"></td><td><input value="'+esc(s.name)+'"></td><td><button class="btn danger small" onclick="this.closest(\'tr\').remove()">删除</button></td>';sb.appendChild(tr);});
  [['regTable',OPTS.regions],['ctryTable',OPTS.countries]].forEach(([id,arr])=>{
    const tb=$(id).querySelector('tbody');tb.innerHTML='';
    arr.forEach(v=>{const tr=document.createElement('tr');
      tr.innerHTML='<td><input value="'+esc(v)+'"></td><td><button class="btn danger small" onclick="this.closest(\'tr\').remove()">删除</button></td>';tb.appendChild(tr);});
  });
}
function esc(s){return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');}
function addRow(id){const tb=$(id).querySelector('tbody'),tr=document.createElement('tr');
  tr.innerHTML='<td><input placeholder="填写后保存"></td>'+(id==='supTable'?'<td><input placeholder="名称"></td>':'')+'<td><button class="btn danger small" onclick="this.closest(\'tr\').remove()">删除</button></td>';tb.appendChild(tr);}
async function saveOptions(){
  const vals=id=>Array.from($(id).querySelectorAll('tbody tr')).map(tr=>Array.from(tr.querySelectorAll('input')).map(i=>i.value.trim()));
  const payload={suppliers:vals('supTable').map(x=>({code:x[0],name:x[1]})),regions:vals('regTable').map(x=>x[0]),countries:vals('ctryTable').map(x=>x[0])};
  const r=await fetch('/api/options',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  const j=await r.json();const m=$('optMsg');m.className='msg '+(j.ok?'ok':'err');m.textContent=j.ok?'已保存，下拉框已更新':(j.msg||'保存失败');
  if(j.ok)await loadOptions();
}
function renderSteps(s){
  const names=['准备数据源','下载三张报表','匹配库存','生成三张表','校验成品','输出成品'];
  const box=$('steps');box.innerHTML='';box.classList.add('show');
  names.forEach((n,i)=>{const num=i+1;let cls='';
    if(s.status==='done'||num<s.step)cls='done';
    else if(s.status==='running'&&num===s.step)cls='active';
    else if(s.status==='error'&&num===s.step)cls='fail';
    const d=document.createElement('div');d.className='step '+cls;
    d.innerHTML='<span class="dot">'+(cls==='done'?'✓':num)+'</span><span>'+esc(n)+(cls==='active'?'　'+esc(s.message):'')+'</span>';
    box.appendChild(d);});
  if(s.message&&s.status!=='done')$('steps').insertAdjacentHTML('beforeend','<div class="hint" style="margin-top:8px">当前：'+esc(s.message)+'　（第 '+s.step+' / '+s.total+' 步）</div>');
}
function renderStats(st){
  if(!st)return '';
  const inv=st.inventory||{};
  return '<div class="metrics">'+
    '<div class="metric"><b>'+st.sku_count+'</b><span>SKU 行数</span></div>'+
    '<div class="metric"><b>'+st.month_count+'</b><span>月份列</span></div>'+
    '<div class="metric"><b>'+inv.matched+' / '+inv.unmatched+'</b><span>库存匹配 / 填 0</span></div>'+
    '<div class="metric"><b>'+st.elapsed_seconds+'s</b><span>运行耗时</span></div></div>';
}
async function startRun(){
  const sel=$('supplier');
  if(!sel.value){const m=$('errMsg');m.className='msg err';m.textContent='请先选择供应商';return;}
  const s=JSON.parse(sel.value);
  const r=await fetch('/api/start',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({code:s.code,name:s.name,region:$('region').value,country:$('country').value})});
  const j=await r.json();
  if(!j.ok){const m=$('errMsg');m.className='msg err';m.textContent=j.msg||'启动失败';return;}
  $('okMsg').style.display='none';$('errMsg').style.display='none';$('startBtn').disabled=true;
  renderSteps({status:'running',step:1,total:6,message:'正在开始 ...'});
  poll();
}
async function poll(){
  const s=await (await fetch('/api/status')).json();renderSteps(s);
  if(s.status==='running'){setTimeout(poll,700);return;}
  $('startBtn').disabled=false;
  if(s.status==='done'){
    const m=$('okMsg');m.className='msg ok';m.innerHTML='<b>完成！</b>成品位置：<span class="paths">'+esc(shortPath(s.output))+'</span>'+renderStats(s.stats);
  }else if(s.status==='error'){
    const m=$('errMsg');m.className='msg err';m.innerHTML='<b>运行失败：</b>'+esc(s.error)+'<br><span class="hint">已中止，未输出半成品；错误日志见输出目录。</span>';
  }
}
loadMeta().then(loadOptions).then(poll).then(()=>{
  // 演示/截图/自检用：访问 /?autorun=1 时自动跑一遍默认供应商
  if(new URLSearchParams(location.search).has('autorun'))setTimeout(startRun,300);
});
</script>
</body></html>"""


def main():
    parser = argparse.ArgumentParser(description="供应商销售分析本地网页")
    parser.add_argument("--no-browser", action="store_true", help="不自动打开浏览器")
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    args = parser.parse_args()

    if config.is_demo():
        import demo_data
        demo_data.ensure_demo_data()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    url = "http://127.0.0.1:%d/" % args.port
    print("供应商销售分析已启动：%s" % url)
    print("模式：%s；成品目录：%s" % ("演示" if config.is_demo() else "真实", config.OUTPUT_DIR))
    if not args.no_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
