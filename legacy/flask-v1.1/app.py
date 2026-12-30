"""招标文件核对 Agent —— 本地 Web 版
运行：.venv/bin/python legacy/flask-v1.1/app.py  然后浏览器打开 http://127.0.0.1:8765
支持：多文件上传 / zip 整包上传，自动分类，规则核对，问题清单。
文件只在本机处理，不出内网。
"""
import os, io, zipfile, tempfile, shutil
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
from checker import load_folder, check
# 读取本地 .env（密钥不进 Git，只放后端）
_env = Path(__file__).resolve().parents[2] / ".env"
if os.path.exists(_env):
    for _line in open(_env):
        if "=" in _line and not _line.strip().startswith("#"):
            _k, _v = _line.strip().split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())
from llm_extract import cross_check, llm_configured

app = Flask(__name__)
BASE = os.path.dirname(os.path.abspath(__file__))

CATEGORIES = [
    ("主任办公会材料", ["主任办公会", "办公会材料"]),
    ("中选通知书", ["中选通知", "成交通知"]),
    ("打分/评审表", ["打分", "评审", "评分"]),
    ("采购计划申请单", ["采购计划", "申请单"]),
    ("招标/比选文件", ["招标文件", "比选文件", "采购文件"]),
    ("合同", ["合同"]),
]

def classify(name):
    for cat, keys in CATEGORIES:
        if any(k in name for k in keys):
            return cat
    return "其他/过程文件"

@app.route("/")
def index():
    return send_from_directory(BASE, "演示界面-v1.1.html")

@app.route("/api/check", methods=["POST"])
def api_check():
    tmp = tempfile.mkdtemp()
    try:
        saved = []
        for f in request.files.getlist("files"):
            name = os.path.basename(f.filename)
            if name.lower().endswith(".zip"):
                with zipfile.ZipFile(io.BytesIO(f.read())) as z:
                    for info in z.infolist():
                        raw = os.path.basename(info.filename)
                        base = raw
                        if not info.flag_bits & 0x800:  # 无 UTF-8 标记：依次尝试 UTF-8 / GBK 还原
                            for enc in ("utf-8", "gbk"):
                                try:
                                    base = raw.encode("cp437").decode(enc); break
                                except (UnicodeEncodeError, UnicodeDecodeError):
                                    continue
                        if base and not info.is_dir():
                            with open(os.path.join(tmp, base), "wb") as out:
                                out.write(z.read(info))
                            saved.append(base)
            elif name:
                f.save(os.path.join(tmp, name))
                saved.append(name)
        docs = load_folder(tmp)
        issues = check(docs)
        files = [{"name": n, "category": classify(n),
                  "issues": sum(1 for f, _, _ in issues if f == n)} for n in docs]
        return jsonify({
            "files": files,
            "issues": [{"file": f, "type": k, "desc": d} for f, k, d in issues],
            "clean": [n for n in docs if not any(f == n for f, _, _ in issues)],
            "ignored": [n for n in saved if n not in docs],
        })
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


# --- v1.1 一键修改闭环 ---
import uuid, json, datetime
from flask import send_file
from fixer import build_fixes, apply_fix
SESSIONS = {}

@app.route("/api/session", methods=["POST"])
def api_session():
    sid = uuid.uuid4().hex[:12]
    tmp = tempfile.mkdtemp(prefix="agent_")
    for f in request.files.getlist("files"):
        name = os.path.basename(f.filename)
        if name.lower().endswith(".zip"):
            with zipfile.ZipFile(io.BytesIO(f.read())) as z:
                for info in z.infolist():
                    raw = os.path.basename(info.filename); base = raw
                    if not info.flag_bits & 0x800:
                        for enc in ("utf-8", "gbk"):
                            try: base = raw.encode("cp437").decode(enc); break
                            except (UnicodeEncodeError, UnicodeDecodeError): continue
                    if base and not info.is_dir():
                        open(os.path.join(tmp, base), "wb").write(z.read(info))
        elif name:
            f.save(os.path.join(tmp, name))
    work = tmp + "_fixed"; shutil.copytree(tmp, work)
    SESSIONS[sid] = {"orig": tmp, "work": work, "log": []}
    docs = load_folder(work)
    cats = {classify(n) for n in docs}
    expected = ["主任办公会材料", "中选通知书", "打分/评审表", "采购计划申请单"]
    missing = [c for c in expected if c not in cats]
    return jsonify({"session": sid, "fixes": build_fixes(work), "missing": missing,
                    "files": [{"name": n, "category": classify(n)} for n in docs],
                    "docs": {n: "\n".join(ls) for n, ls in docs.items()}})

@app.route("/api/llm/<sid>")
def llm_check(sid):
    work = SESSIONS[sid]["work"]
    issues, msg = cross_check(load_folder(work))
    return jsonify({"configured": llm_configured(), "msg": msg,
                    "issues": [{"file": f, "type": k, "desc": d} for f, k, d in issues]})

@app.route("/api/fix", methods=["POST"])
def api_fix():
    d = request.get_json(); s = SESSIONS[d["session"]]
    fix = d["fix"]
    # 修改前快照，供撤销
    src = os.path.join(s["work"], fix["file"])
    if os.path.exists(src):
        snap = src + f".snap{len(s.setdefault('history', []))}"
        shutil.copy(src, snap)
        s["history"].append((fix["file"], snap))
    n = apply_fix(s["work"], fix)
    s["log"].append({**fix, "applied": n,
                     "time": datetime.datetime.now().isoformat(timespec="seconds")})
    docs = load_folder(s["work"])
    return jsonify({"applied": n, "doc": "\n".join(docs.get(fix["file"], []))})

@app.route("/api/undo", methods=["POST"])
def api_undo():
    s = SESSIONS[request.get_json()["session"]]
    if not s.get("history"):
        return jsonify({"undone": None, "fixes": build_fixes(s["work"])})
    fname, snap = s["history"].pop()
    shutil.copy(snap, os.path.join(s["work"], fname)); os.remove(snap)
    if s["log"]:
        s["log"].pop()
    docs = load_folder(s["work"])
    return jsonify({"undone": fname, "fixes": build_fixes(s["work"]),
                    "docs": {n: "\n".join(ls) for n, ls in docs.items()}})

@app.route("/api/recheck", methods=["POST"])
def api_recheck():
    s = SESSIONS[request.get_json()["session"]]
    return jsonify({"fixes": build_fixes(s["work"])})

@app.route("/api/export/<sid>")
def api_export(sid):
    s = SESSIONS[sid]
    log = "# 修改记录\n\n" + "\n".join(
        f"- {x['time']} 【{x['type']}】{x['file']}：{x.get('old')} → {x.get('new')}（{x['applied']} 处）"
        for x in s["log"]) + "\n"
    open(os.path.join(s["work"], "修改记录.md"), "w").write(log)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for n in os.listdir(s["work"]):
            if ".snap" not in n:
                z.write(os.path.join(s["work"], n), n)
    buf.seek(0)
    return send_file(buf, as_attachment=True, download_name="修改版文件包.zip")

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=8765)
