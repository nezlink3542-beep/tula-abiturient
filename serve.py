#!/usr/bin/env python3
"""
serve.py — локальный сервер навигатора «Поступай в Тульской области».

Раздаёт сайт и даёт кнопке «Обновить базу» (встроена в index.html) рабочий API:
  GET /api/state          — состояние базы + токен для запуска
  GET /api/update?token=  — запуск scraper.py с живым логом (SSE)
  GET /api/cancel?token=  — отмена текущего обхода

Запуск:      python serve.py          → http://127.0.0.1:8000
             python serve.py 8080     → свой порт
Зависимости: python -m pip install -r requirements.txt   (нужны самому scraper.py)

Перед каждым обновлением создаётся data/catalogue-before-refresh.json.
Обновляются JSON и офлайн-снимок. TLS включён, отсутствие данных не подменяется числом.
"""
import json
import os
import secrets
import shutil
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

BASE = Path(__file__).resolve().parent
PORT = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 8000
TOKEN = secrets.token_urlsafe(16)
LOCK = threading.Lock()
CURRENT = {"proc": None, "cancel": False, "active": False, "state": "idle",
           "progress": 0, "stage": "", "error": None}
TIMEOUT_SEC = 1800


def status_payload():
    active = bool(CURRENT["active"])
    return {
        "running": active,
        "in_progress": active,
        "state": CURRENT["state"],
        "progress": CURRENT["progress"],
        "stage": CURRENT["stage"],
        "error": CURRENT["error"],
    }


def read_meta():
    try:
        d = json.loads((BASE / "programs.json").read_text("utf-8"))
        return {
            "count": d.get("count", len(d.get("programs", []))),
            "updated_at": d.get("updated_at", "—"),
        }
    except Exception:
        return {"count": 0, "updated_at": "—"}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(BASE), **kw)

    def log_message(self, fmt, *args):
        first = args[0] if args else ""
        if isinstance(first, str) and "/api/" in first:
            return
        sys.stderr.write("[serve] " + (fmt % args) + "\n")

    def _json(self, obj, code=200):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def _host_ok(self):
        h = (self.headers.get("Host") or "").split(":")[0].strip("[]")
        return h in ("127.0.0.1", "localhost", "::1")

    def end_headers(self):
        p = urlsplit(self.path).path
        if p == "/programs.json":
            self.send_header("X-Tula-Catalog-Updater", "1")
        if p in ("/programs.json", "/", "/index.html"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_GET(self):
        u = urlsplit(self.path)
        path, q = u.path, parse_qs(u.query)

        if path == "/api/state":
            if not self._host_ok():
                return self._json({"error": "Доступ только с localhost"}, 403)
            return self._json({**status_payload(),
                               "token": TOKEN, **read_meta()})

        if path in ("/api/update", "/api/cancel"):
            if not self._host_ok():
                return self._json({"error": "Доступ только с localhost"}, 403)
            if (q.get("token") or [""])[0] != TOKEN:
                return self._json({"error": "Неверный токен. Обновите страницу."}, 403)
            if path == "/api/cancel":
                CURRENT["cancel"] = True
                p = CURRENT["proc"]
                if p and p.poll() is None:
                    p.kill()
                return self._json({"ok": True})
            return self._sse_update()

        return super().do_GET()

    def _sse_update(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def send(obj):
            self.wfile.write(("data: " + json.dumps(obj, ensure_ascii=False) + "\n\n").encode("utf-8"))
            self.wfile.flush()

        if not LOCK.acquire(blocking=False):
            send({"type": "done", "ok": False, "state": "error", "running": False,
                  "error": "Обновление уже выполняется в другой вкладке."})
            return

        proc = None

        def fail(msg):
            CURRENT.update(state="error", error=msg)
            send({"type": "done", "ok": False, "state": "error", "running": False,
                  "progress": CURRENT["progress"], "error": msg})

        def send_status(text, progress):
            CURRENT.update(state="in_progress", progress=progress, stage=text, error=None)
            send({"type": "status", "state": "in_progress", "running": True,
                  "text": text, "progress": progress})

        try:
            CURRENT.update(active=True, state="in_progress", progress=5,
                           stage="подготовка к обновлению…", error=None, cancel=False)
            scraper = BASE / "scraper.py"
            if not scraper.exists():
                fail("scraper.py не найден рядом с serve.py.")
                return

            send_status("подготовка к обновлению…", 5)

            data = BASE / "programs.json"
            if data.exists():
                try:
                    shutil.copy2(data, BASE / "data/catalogue-before-refresh.json")
                    send({"type": "log", "ok": True,
                          "line": "[serve] Резервная копия сохранена: data/catalogue-before-refresh.json"})
                except Exception as e:
                    send({"type": "log", "err": True,
                          "line": "[serve] Внимание: резервная копия не создана (" + str(e) + ")"})

            steps = [
                ("scraper.py", scraper, [sys.executable, str(scraper)], "сбор актуальных данных…", 40),
                ("fix_data.py", BASE / "fix_data.py",
                 [sys.executable, str(BASE / "fix_data.py")], "проверка и сохранение каталога…", 70),
                ("tools/sync_snapshot.py", BASE / "tools/sync_snapshot.py",
                 [sys.executable, str(BASE / "tools/sync_snapshot.py")],
                 "проверка и сохранение каталога…", 88),
            ]
            for name, script_path, cmd, status_text, _progress in steps:
                if not script_path.exists():
                    fail(name + " не найден рядом с serve.py.")
                    return

            env = dict(os.environ, PYTHONUNBUFFERED="1", PYTHONIOENCODING="utf-8")
            for name, script_path, cmd, status_text, progress in steps:
                if CURRENT["cancel"]:
                    fail("Отменено пользователем на шаге " + name + ".")
                    return
                send_status(status_text, progress)
                proc = subprocess.Popen(
                    cmd,
                    cwd=str(BASE),
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True, encoding="utf-8", errors="replace",
                    env=env,
                )
                CURRENT["proc"] = proc
                t0 = time.time()
                state = {"timeout": False}

                def watchdog(proc=proc, t0=t0, state=state):
                    while proc.poll() is None:
                        if time.time() - t0 > TIMEOUT_SEC:
                            state["timeout"] = True
                            proc.kill()
                            return
                        if CURRENT["cancel"]:
                            proc.kill()
                            return
                        time.sleep(0.5)

                threading.Thread(target=watchdog, daemon=True).start()

                for raw in proc.stdout:
                    ln = raw.rstrip("\n")
                    if ln.strip():
                        send({
                            "type": "log", "line": ln,
                            "ok": ln.startswith("[OK]"),
                            "warn": ln.startswith("[Резерв]"),
                            "err": ("Traceback" in ln or "Error" in ln),
                        })
                proc.wait()

                if CURRENT["cancel"]:
                    fail("Отменено пользователем на шаге " + name + ".")
                    return
                if state["timeout"]:
                    fail("Таймаут " + str(TIMEOUT_SEC // 60) +
                         " мин на шаге " + name + " — процесс остановлен.")
                    return
                if proc.returncode != 0:
                    fail(name + " завершился с кодом " +
                         str(proc.returncode) + ". См. лог выше.")
                    return

            meta = read_meta()
            CURRENT.update(state="done", progress=100, stage="база данных успешно обновлена",
                           error=None)
            send({"type": "done", "ok": True, "state": "done", "running": False,
                  "progress": 100, "count": meta["count"],
                  "updated_at": meta["updated_at"]})

        except (BrokenPipeError, ConnectionResetError):
            if proc and proc.poll() is None:
                proc.kill()
            if CURRENT["state"] == "in_progress":
                CURRENT.update(state="error", error="Соединение с клиентом прервано.")
        except Exception as e:
            CURRENT.update(state="error", error=str(e))
            try:
                send({"type": "done", "ok": False, "state": "error", "running": False,
                      "error": str(e)})
            except Exception:
                pass
        finally:
            if CURRENT["state"] == "in_progress":
                CURRENT.update(state="error", error=CURRENT["error"] or "Обновление прервано.")
            CURRENT["active"] = False
            CURRENT["proc"] = None
            LOCK.release()


if __name__ == "__main__":
    os.chdir(BASE)
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError as e:
        print("Не удалось занять порт %d (%s)." % (PORT, e))
        print("Закройте другой сервер на этом порту или запустите: python serve.py 8080")
        sys.exit(1)
    server.daemon_threads = True
    print("Поступай · локальный сервер:  http://127.0.0.1:%d" % PORT)
    print("Кнопка «Обновить базу» в шапке сайта запускает scraper.py с живым логом.")
    print("Если scraper падает на импортах:  python -m pip install -r requirements.txt")
    print("Остановка: Ctrl+C")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nОстановлено.")