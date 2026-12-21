"""《求是》PDF 生成器 —— 本地网页版（只用标准库，双击 start.bat 即可）。

    python app.py [--port 8720] [--no-open]

流程：列期号 → 抓取(extract.py) → 排版(build.py + typst) → 复制到输出目录。
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import traceback
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

BASE = Path(__file__).resolve().parent
CODE = BASE.parent
sys.path.insert(0, str(BASE.parent))    # 仓库根目录（paths.py 在这里）
from paths import (data_dir, find_repo, find_typst, font_dir, fonts_ok,  # noqa: E402
                   is_packaged, mode, output_dir, work_dir)
from version import APP_NAME, PRODUCT, __version__  # noqa: E402

WORK = work_dir()
OUT_DIR = output_dir()
PY = sys.executable
UI = BASE / "index.html"

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _redirect_log() -> None:
    """打包启动器不弹控制台，把服务日志写到用户数据目录。"""
    target = os.environ.get("QIUSHI_LOG_FILE")
    if not target:
        return
    path = Path(target)
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = open(path, "a", encoding="utf-8", errors="replace", buffering=1)
    sys.stdout = stream
    sys.stderr = stream


_redirect_log()


# --------------------------------------------------------------------------
# 环境检查
# --------------------------------------------------------------------------
def find_typst() -> str:
    # 保留这个函数名便于测试替换；实现统一在 paths.find_typst。
    from paths import find_typst as _resolve
    return _resolve()


def env_status() -> dict:
    typst = find_typst()
    good_fonts = fonts_ok()
    try:
        repo = str(find_repo())
    except SystemExit:
        repo = ""
    missing = ([x for x, bad in (("typst", not typst), ("字体", not good_fonts),
                                  ("Qiushi-Downloader", not repo)) if bad])
    return {
        "product": PRODUCT,
        "app_name": APP_NAME,
        "version": __version__,
        "mode": mode(),
        "packaged": is_packaged(),
        "typst": typst,
        "fonts_ok": good_fonts,
        "font_dir": str(font_dir()),
        "repo": repo,
        "python": PY,
        "work_dir": str(WORK),
        "data_dir": str(data_dir()),
        "out_dir": str(OUT_DIR),
        "missing": missing,
    }


# --------------------------------------------------------------------------
# 任务
# --------------------------------------------------------------------------
class Job:
    def __init__(self, year: int, issue_no: int):
        self.id = uuid.uuid4().hex[:12]
        self.year = year
        self.no = issue_no
        self.state = "running"          # running | done | error | cancelled
        self.stage = "准备"
        self.pct = 0.0
        self.log: list[str] = []
        self.pdf: Path | None = None
        self.name = ""
        # pymupdf 只是开发机上的可选加速依赖，成品不内置；没有它也能完成排版，
        # 此时不要把未知页数写成“0 页”。
        self.pages: int | None = None
        self.size = 0
        self.error = ""
        self.proc: subprocess.Popen | None = None
        self.t0 = time.time()
        self.lock = threading.Lock()

    def add(self, line: str) -> None:
        line = line.rstrip()
        with self.lock:
            self.log.append(line)
            if len(self.log) > 500:
                del self.log[:100]

    def snap(self) -> dict:
        with self.lock:
            return {
                "id": self.id, "state": self.state, "stage": self.stage,
                "pct": round(self.pct, 1), "log": self.log[-60:],
                "name": self.name, "pages": self.pages, "size": self.size,
                "error": self.error, "elapsed": round(time.time() - self.t0, 1),
                "has_file": bool(self.pdf and self.pdf.exists()),
            }


JOBS: dict[str, Job] = {}


def terminate_job_proc(proc: subprocess.Popen | None) -> None:
    """结束一个任务子进程（Windows 上连同它的子进程一起结束）。"""
    if proc is None or proc.poll() is not None:
        return
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=CREATE_NO_WINDOW, timeout=5)
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=3)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def cancel_all_jobs() -> None:
    for job in list(JOBS.values()):
        if job.state == "running":
            job.state = "cancelled"
            job.stage = "已取消"
            terminate_job_proc(job.proc)
            job.add("服务退出，任务已取消")


def run_stream(job: Job, cmd: list[str], stage: str, base_pct: float, span: float,
               weight_of=None) -> int:
    """跑子进程并把 stdout 实时写进日志，按需更新进度。"""
    job.stage = stage
    job.pct = max(job.pct, base_pct)
    job.add("$ " + " ".join(cmd))
    job.proc = subprocess.Popen(
        cmd, cwd=str(WORK), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8", errors="replace", bufsize=1,
        creationflags=CREATE_NO_WINDOW,
    )
    for line in job.proc.stdout:            # type: ignore[union-attr]
        job.add(line)
        if weight_of:
            frac = weight_of(line)
            if frac is not None:
                job.pct = base_pct + span * min(1.0, max(0.0, frac))
    code = job.proc.wait()
    job.proc = None
    return code


def run_job(job: Job) -> None:
    try:
        if job.state == "cancelled":
            return
        tag = "%d-%02d" % (job.year, job.no)
        js = WORK / ("issue-%s.json" % tag)
        typ = WORK / ("book-%s.typ" % tag)
        pdf = WORK / ("book-%s.pdf" % tag)

        total = {"n": 0}

        def wt(line: str):
            m = re.match(r"\s*articles in TOC:\s*(\d+)", line)
            if m:
                total["n"] = int(m.group(1))
                return 0.02
            m = re.match(r"\s*(\d+)\s*\[", line)
            if m and total["n"]:
                return int(m.group(1)) / total["n"]
            if line.startswith("downloading images"):
                return 0.96
            if line.startswith("saved "):
                return 1.0
            return None

        code = run_stream(job, [PY, str(CODE / "extract.py"), "--year", str(job.year),
                                "--issue", str(job.no),
                                "--imgdir", "img/%s" % tag,
                                "--out", js.name],
                          "抓取正文与图片", 2, 68, wt)
        if job.state == "cancelled":
            return
        if code != 0 or not js.exists():
            raise RuntimeError("抓取失败（exit %d）。若站点改版，请把上面日志发我。" % code)

        if job.state == "cancelled":
            return
        code = run_stream(job, [PY, str(CODE / "build.py"), js.name, typ.name],
                          "排版（生成 Typst 源）", 72, 6)
        if code != 0:
            raise RuntimeError("排版脚本失败（exit %d）" % code)

        if job.state == "cancelled":
            return
        typst = find_typst()
        if not typst:
            raise RuntimeError("找不到 typst，无法编译 PDF")
        code = run_stream(job, [typst, "compile", typ.name, pdf.name,
                                "--font-path", str(font_dir())],
                          "编译 PDF", 78, 18)
        if code != 0 or not pdf.exists():
            raise RuntimeError("PDF 编译失败（exit %d）" % code)

        meta = json.loads(js.read_text(encoding="utf-8"))["issue"]
        job.stage = "归档"
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        name = "求是%d年第%d期-精排版.pdf" % (meta["year"], meta["no"])
        dst = OUT_DIR / name
        for i in range(2, 20):                      # 同名文件被占用时自动改名
            try:
                shutil.copyfile(pdf, dst)
                break
            except PermissionError:
                dst = OUT_DIR / ("求是%d年第%d期-精排版（%d）.pdf" % (meta["year"], meta["no"], i))
        else:
            raise RuntimeError("输出文件被占用，请关闭正在查看的 PDF 后重试")

        job.pdf = dst
        job.name = dst.name
        job.size = dst.stat().st_size
        try:
            import pymupdf
            job.pages = pymupdf.open(dst).page_count
        except Exception:
            job.pages = None
        job.pct = 100.0
        job.state = "done"
        job.stage = "完成"
        pages = "%d 页，" % job.pages if job.pages else ""
        job.add("完成：%s（%s%.1f MB）" % (dst, pages, job.size / 1048576))
    except Exception as exc:
        job.state = "error"
        job.error = str(exc)
        job.stage = "出错"
        job.add("!! " + str(exc))
        job.add(traceback.format_exc()[-1500:])


# --------------------------------------------------------------------------
# 期号列表
# --------------------------------------------------------------------------
CACHE = {"t": 0.0, "data": None}


def issues_payload(force: bool = False) -> dict:
    if not force and CACHE["data"] and time.time() - CACHE["t"] < 900:
        return {"ok": True, "years": CACHE["data"], "cached": True}
    try:
        r = subprocess.run([PY, str(BASE / "list_issues.py")], capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=180,
                           creationflags=CREATE_NO_WINDOW)
        if r.returncode != 0:
            raise RuntimeError((r.stderr or "")[-500:])
        data = json.loads(r.stdout.strip().splitlines()[-1])
        for yr in data:                       # 用目录页 URL 里的日期补上发布日期
            for it in yr["issues"]:
                m = re.search(r"/(\d{4})(\d{2})(\d{2})/", it.get("url", ""))
                if m and not it.get("publish"):
                    it["publish"] = "%s-%s-%s" % m.groups()
        CACHE.update(t=time.time(), data=data)
        return {"ok": True, "years": data, "cached": False}
    except Exception as exc:
        return {"ok": False, "error": "取期号列表失败：%s" % exc, "years": []}


# --------------------------------------------------------------------------
# HTTP
# --------------------------------------------------------------------------
class Handler(BaseHTTPRequestHandler):
    server_version = "QiushiPDF/1.0"

    def log_message(self, fmt, *args):        # 控制台安静一点
        pass

    # ---- helpers
    def _send(self, code: int, body: bytes, ctype: str, extra: dict | None = None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code: int = 200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _body(self) -> dict:
        n = int(self.headers.get("Content-Length") or 0)
        if not n:
            return {}
        try:
            return json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return {}

    # ---- routes
    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        p = u.path

        if p in ("/", "/index.html"):
            if not UI.exists():
                return self._send(500, b"index.html missing", "text/plain; charset=utf-8")
            return self._send(200, UI.read_bytes(), "text/html; charset=utf-8")

        if p == "/api/health":
            return self._json({"ok": True, **env_status()})

        if p == "/api/issues":
            return self._json(issues_payload(force=q.get("force", ["0"])[0] == "1"))

        if p == "/api/job":
            job = JOBS.get((q.get("id") or [""])[0])
            if not job:
                return self._json({"ok": False, "error": "任务不存在"}, 404)
            return self._json({"ok": True, **job.snap()})

        if p == "/api/download":
            job = JOBS.get((q.get("id") or [""])[0])
            if not job or not job.pdf or not job.pdf.exists():
                return self._json({"ok": False, "error": "文件不存在"}, 404)
            data = job.pdf.read_bytes()
            fn = job.pdf.name
            from urllib.parse import quote
            return self._send(200, data, "application/pdf",
                              {"Content-Disposition":
                               "attachment; filename*=UTF-8''%s" % quote(fn)})

        return self._json({"ok": False, "error": "not found"}, 404)

    def do_POST(self):
        u = urlparse(self.path)
        p = u.path
        d = self._body()

        if p == "/api/build":
            try:
                year = int(d.get("year") or 0)
                no = int(d.get("issue") or 0)
            except Exception:
                return self._json({"ok": False, "error": "期号参数不对"}, 400)
            if not (year > 2000 and 0 < no < 60):
                return self._json({"ok": False, "error": "请选择年份和期号"}, 400)
            for j in JOBS.values():
                if j.state == "running" and j.year == year and j.no == no:
                    return self._json({"ok": False,
                                       "error": "该期正在生成中，请等它完成"}, 409)
            if len(JOBS) > 60:                       # 只保留最近的记录
                for k in sorted(JOBS, key=lambda k: JOBS[k].t0)[:20]:
                    JOBS.pop(k, None)
            job = Job(year, no)
            JOBS[job.id] = job
            threading.Thread(target=run_job, args=(job,), daemon=True).start()
            return self._json({"ok": True, "id": job.id})

        if p == "/api/cancel":
            job = JOBS.get(d.get("id") or "")
            if not job:
                return self._json({"ok": False, "error": "任务不存在"}, 404)
            job.state = "cancelled"
            job.stage = "已取消"
            terminate_job_proc(job.proc)
            job.add("已取消")
            return self._json({"ok": True})

        if p == "/api/shutdown":
            self._json({"ok": True})

            def _bye():
                time.sleep(0.15)
                cancel_all_jobs()
                self.server.shutdown()      # 停止 serve_forever，主线程清理后退出
            threading.Thread(target=_bye, daemon=True).start()
            return

        if p == "/api/openfolder":
            try:
                OUT_DIR.mkdir(parents=True, exist_ok=True)
                os.startfile(str(OUT_DIR))     # type: ignore[attr-defined]
                return self._json({"ok": True})
            except Exception as exc:
                return self._json({"ok": False, "error": str(exc)})

        return self._json({"ok": False, "error": "not found"}, 404)


def _health(port: int) -> dict | None:
    try:
        import urllib.request
        with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % port,
                                    timeout=1.2) as r:
            d = json.loads(r.read().decode("utf-8"))
        return d if isinstance(d, dict) and d.get("ok") else None
    except Exception:
        return None


def already_running(port: int = 8720) -> bool:
    """该端口上是否已经有本产品的服务在跑。"""
    d = _health(port)
    return bool(d and d.get("product") == PRODUCT)


def state_path() -> Path:
    value = os.environ.get("QIUSHI_STATE_FILE")
    return Path(value) if value else data_dir() / "server.json"


def running_instance() -> dict | None:
    """读取本数据目录的服务状态，并确认该进程仍在响应。"""
    try:
        state = json.loads(state_path().read_text(encoding="utf-8"))
        port = int(state["port"])
    except Exception:
        return None
    d = _health(port)
    if d and d.get("product") == PRODUCT:
        state["port"] = port
        state["url"] = "http://127.0.0.1:%d/" % port
        return state
    return None


def write_state(port: int) -> None:
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    state = {"product": PRODUCT, "version": __version__, "mode": mode(),
             "pid": os.getpid(), "port": port, "url": "http://127.0.0.1:%d/" % port,
             "data_dir": str(data_dir()), "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def remove_state() -> None:
    try:
        path = state_path()
        state = json.loads(path.read_text(encoding="utf-8"))
        if int(state.get("pid", -1)) == os.getpid():
            path.unlink(missing_ok=True)
    except Exception:
        pass


def free_port(start: int) -> int:
    import socket
    for port in range(start, start + 40):
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", port)) != 0:
                return port
    return start


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=int(os.environ.get("QIUSHI_PORT", "8720")))
    ap.add_argument("--no-open", action="store_true")
    a = ap.parse_args()

    existing = running_instance()
    if existing is None and already_running(a.port):
        existing = {"url": "http://127.0.0.1:%d/" % a.port}
    if existing is not None:                    # 已经开着了：只把浏览器叫起来
        url0 = existing["url"]
        print("Already running: %s" % url0)
        if not a.no_open:
            webbrowser.open(url0)
        raise SystemExit(3)

    st = env_status()
    print("%s v%s [%s] python=%s" % (APP_NAME, __version__, mode(), PY))
    print("bundle/data/work/out: %s | %s | %s | %s" %
          (os.environ.get("QIUSHI_BUNDLE_DIR", "-"), st["data_dir"], st["work_dir"], st["out_dir"]))
    print("typst/fonts/repo: %s | %s | %s" % (st["typst"] or "-", st["font_dir"], st["repo"] or "-"))
    if st["missing"]:
        print("!! missing: %s" % ", ".join(st["missing"]))

    port = free_port(a.port)
    url = "http://127.0.0.1:%d/" % port
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    write_state(port)
    print("%s ready: %s" % (PRODUCT, url))
    if is_packaged():
        print("Use the '退出求是' button in the page (or close this process) to stop.")
    else:
        print("Close this window (or press Ctrl+C) to stop the service.")
    if not a.no_open:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nbye")
    finally:
        cancel_all_jobs()
        srv.server_close()
        remove_state()


if __name__ == "__main__":
    main()
