"""Компактные регрессии пайплайна: защита базы, чистка названий, контракт фронтенда.

Запуск: python -m unittest discover -s tests -p "test_pipeline.py" -v
Node не требуется: контракт site.js проверяется статически по исходнику.
"""
import json
import re
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import fix_data
import scraper
import serve


class EmptyDatabaseProtectionTests(unittest.TestCase):
    """Пустая выгрузка не должна затирать рабочую базу и аудиты."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "data").mkdir()
        self.db = self.root / "programs.json"
        self.original = {
            "schemaVersion": 3,
            "count": 1,
            "programs": [{
                "id": 1,
                "shortInst": "Тестовый вуз",
                "code": "09.03.01",
                "title": "Тестовая программа",
                "officialSite": "https://example.org",
            }],
        }
        self.db.write_text(json.dumps(self.original, ensure_ascii=False, indent=2) + "\n", "utf-8")
        self.original_bytes = self.db.read_bytes()

    def test_empty_parse_result_keeps_database_intact(self):
        source = {
            "shortInst": "Тестовый вуз",
            "officialSite": "https://example.org",
            "hosts": ["example.org"],
            "seeds": ["https://example.org/"],
        }
        calls = []

        def fake_update(src, *args, **kwargs):
            calls.append(src["shortInst"])
            return [], {"shortInst": src["shortInst"], "opened": 0, "attempts": [], "issues": {}}

        def forbidden_links(*args, **kwargs):
            raise AssertionError("check_program_links не должен вызываться для пустой выгрузки")

        with mock.patch.object(scraper, "BASE_DIR", self.root), \
             mock.patch.object(scraper, "DATA_FILE", self.db), \
             mock.patch.object(scraper, "SOURCES", [source]), \
             mock.patch.object(scraper, "update_source", side_effect=fake_update), \
             mock.patch.object(scraper, "check_program_links", side_effect=forbidden_links):
            with self.assertRaisesRegex(RuntimeError, "Пустая выгрузка"):
                scraper.build_database(year=2099)  # год вне регионального приказа, сеть не нужна

        self.assertEqual(calls, ["Тестовый вуз"])
        self.assertEqual(self.db.read_bytes(), self.original_bytes)
        self.assertFalse(self.db.with_name(self.db.name + ".tmp").exists())
        self.assertFalse((self.root / "data" / "link-audit.json").exists())
        self.assertFalse((self.root / "data" / "source-audit.json").exists())


class FixDataTests(unittest.TestCase):
    """clean_title/clean_program убирают код в начале и разделяют склеенные названия."""

    def test_duplicate_code_prefix_is_removed(self):
        self.assertEqual(
            fix_data.clean_title("23.02.07 Организация перевозок и управление на транспорте", "23.02.07"),
            "Организация перевозок и управление на транспорте",
        )
        self.assertEqual(
            fix_data.clean_title("23.02.07. Техническая эксплуатация подвижного состава", "23.02.07"),
            "Техническая эксплуатация подвижного состава",
        )

    def test_glued_program_names_are_split(self):
        glued = "23.02.07 Организация перевозок 23.02.07 Техническая эксплуатация"
        self.assertEqual(
            fix_data.clean_title(glued, "23.02.07"),
            "Организация перевозок / Техническая эксплуатация",
        )
        self.assertEqual(
            fix_data.clean_title("09.02.07 Информационные системы 10.02.05 Кибербезопасность", "09.02.07"),
            "Информационные системы / Кибербезопасность",
        )
        # Одинаковые части после снятия кода не дублируются.
        self.assertEqual(
            fix_data.clean_title("09.02.07 Информационные системы 09.02.07 Информационные системы", "09.02.07"),
            "Информационные системы",
        )

    def test_clean_program_applies_both_fixes(self):
        program = {
            "shortInst": "Тестовый колледж",
            "code": "23.02.01",
            "title": "23.02.01 Организация перевозок 23.02.06 Обслуживание вагонов",
            "description": "",
            "modes": ["9_spo", "11_spo"],
        }
        cleaned = fix_data.clean_program(dict(program))
        self.assertEqual(cleaned["title"], "Организация перевозок / Обслуживание вагонов")
        self.assertNotIn("23.02.01", cleaned["title"])
        self.assertNotIn("23.02.06", cleaned["title"])


class ServeApiTests(unittest.TestCase):
    """Сквозной тест serve.py: /api/state и обновление базы с моком парсера."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        (self.root / "data").mkdir()
        (self.root / "tools").mkdir()
        # Заглушки шагов пайплайна: serve проверяет их наличие, Popen замокан.
        for rel in ("scraper.py", "fix_data.py", "tools/sync_snapshot.py"):
            (self.root / rel).write_text("# stub\n", "utf-8")
        self.db = self.root / "programs.json"
        self.write_db(1, "2026-01-01")
        for patch in (
            mock.patch.object(serve, "BASE", self.root),
            mock.patch.object(serve, "TOKEN", "test-token"),
        ):
            patch.start()
            self.addCleanup(patch.stop)
        self.server = serve.ThreadingHTTPServer(("127.0.0.1", 0), serve.Handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.addCleanup(self._stop)

    def _stop(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def write_db(self, count, updated_at):
        programs = [{"id": i, "shortInst": "Тест", "code": "09.03.01",
                     "title": f"Программа {i}"} for i in range(1, count + 1)]
        payload = {"schemaVersion": 3, "count": count, "updated_at": updated_at,
                   "programs": programs}
        self.db.write_text(json.dumps(payload, ensure_ascii=False), "utf-8")

    def get(self, path):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=5) as resp:
            return resp.status, resp.read().decode("utf-8")

    def test_api_state(self):
        status, body = self.get("/api/state")
        self.assertEqual(status, 200)
        state = json.loads(body)
        self.assertFalse(state["running"])
        self.assertEqual(state["token"], "test-token")
        self.assertEqual(state["count"], 1)
        self.assertEqual(state["updated_at"], "2026-01-01")

    def test_update_endpoint_runs_mocked_pipeline(self):
        calls = []

        class FakeProc:
            def __init__(self):
                self.returncode = 0
                self.stdout = iter(["[OK] мок парсера\n"])

            def poll(self):
                return self.returncode

            def wait(self):
                return self.returncode

            def kill(self):
                pass

        def fake_popen(cmd, **kwargs):
            calls.append(cmd)
            if str(cmd[-1]).endswith("scraper.py"):
                self.write_db(2, "2026-02-02")  # мок парсера, без сети
            return FakeProc()

        with mock.patch.object(serve.subprocess, "Popen", side_effect=fake_popen):
            status, body = self.get("/api/update?token=test-token")

        self.assertEqual(status, 200)
        events = [json.loads(line[6:]) for line in body.splitlines() if line.startswith("data: ")]
        done = [e for e in events if e["type"] == "done"][-1]
        self.assertTrue(done["ok"], done)
        self.assertEqual(done["count"], 2)
        self.assertEqual(done["updated_at"], "2026-02-02")
        self.assertEqual([Path(cmd[-1]).name for cmd in calls],
                         ["scraper.py", "fix_data.py", "sync_snapshot.py"])
        self.assertTrue((self.root / "data" / "catalogue-before-refresh.json").exists())


def js_function(src, name):
    """Вырезает тело JS-функции по балансу фигурных скобок."""
    match = re.search(rf"\bfunction\s+{re.escape(name)}\s*\([^)]*\)\s*\{{", src)
    if not match:
        raise AssertionError(f"function {name} not found in site.js")
    depth = 0
    for i in range(match.end() - 1, len(src)):
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
            if depth == 0:
                return src[match.start():i + 1]
    raise AssertionError(f"unbalanced braces in function {name}")


class FrontendContractTests(unittest.TestCase):
    """Проверка критических мест assets/site.js без установленного Node.js."""

    @classmethod
    def setUpClass(cls):
        cls.site = (ROOT / "assets" / "site.js").read_text("utf-8")

    @staticmethod
    def _safe_url(value):
        # Модель officialHref: только абсолютный http(s)-URL, без логина/пароля.
        if not isinstance(value, str) or not re.match(r"^https?://", value, re.I):
            return False
        rest = value.split("://", 1)[1]
        authority = rest.split("/", 1)[0]
        return "@" not in authority and not re.search(r":[^/]*@", authority)

    def _source_calls(self):
        body = js_function(self.site, "sourcesHTML")
        match = re.search(r"const items=\[(.*?)\]\.filter\(Boolean\);", body, re.S)
        self.assertIsNotNone(match, "sourcesHTML должен собирать ссылки в items и отбрасывать пустые через filter(Boolean)")
        calls = re.findall(r"sourceLink\(p\.(\w+),'([^']+)'\)", match.group(1))
        self.assertEqual([field for field, _ in calls], ["sourceUrl", "scoresUrl", "officialSite"])
        return body, calls

    def test_source_links_are_safe_and_nullable(self):
        official_href = js_function(self.site, "officialHref")
        source_link = js_function(self.site, "sourceLink")
        self.assertRegex(official_href, r"typeof val!=='string'")
        self.assertIn(r"/^https?:\/\//i", official_href)
        self.assertIn("!u.username&&!u.password", official_href)
        self.assertIn("const safe=officialHref(url)", source_link)
        self.assertRegex(source_link, r"return safe\?.*:''")

        body, calls = self._source_calls()
        self.assertIn("items.join('')", body)
        # В разметке нет прямых href из sourceUrl/scoresUrl в обход sourceLink.
        self.assertNotRegex(self.site, r'href="[^"]*\+\s*(?:esc\()?p\.(?:sourceUrl|scoresUrl)')
        card = js_function(self.site, "cardHTML")
        self.assertNotIn("sourceUrl", card)
        self.assertNotIn("scoresUrl", card)

        def visible_labels(program):
            return [label for field, label in calls if self._safe_url(program.get(field))]

        full = {
            "sourceUrl": "https://example.org/program",
            "scoresUrl": "https://example.org/scores",
            "officialSite": "https://example.org",
        }
        self.assertEqual(len(visible_labels(full)), 3)
        # sourceUrl/scoresUrl: null -> соответствующие ссылки не попадают в разметку.
        only_official = visible_labels({"sourceUrl": None, "scoresUrl": None, "officialSite": "https://example.org"})
        self.assertEqual(only_official, ["Сайт учебного заведения"])
        self.assertNotIn("Страница программы / ПК", only_official)
        self.assertNotIn("Проходные баллы и приказы", only_official)
        # Опасная/относительная ссылка тоже скрывается.
        self.assertEqual(
            visible_labels({"sourceUrl": "javascript:alert(1)", "scoresUrl": None, "officialSite": "https://example.org"}),
            ["Сайт учебного заведения"],
        )
        self.assertEqual(visible_labels({"sourceUrl": None, "scoresUrl": None, "officialSite": None}), [])

    def test_apply_filters_handles_all_controls_without_null_errors(self):
        body = js_function(self.site, "applyFilters")
        # Перед фильтрацией пересчитываются места/пороги под выбранную траекторию и финансирование.
        self.assertIn("state.programs.forEach(p=>applyScope(p,state.traj,state.filters.fund));", body)
        self.assertIn("state.filtered=withCh", body)
        for field in ("q", "fund", "city", "dorm", "level", "sort", "institutionType", "subject"):
            self.assertIn(f"f.{field}", body, f"фильтр {field} не обрабатывается в applyFilters")
        self.assertIn("state.traj", body)
        # Проверка шансов не падает на null: результат computeChance проверяется на truthy.
        self.assertIn("computeChance(p)", body)
        self.assertIn("if(ch&&!ch.passBudget)return false", body)
        self.assertIn("if(ch&&!ch.paidPass)return false", body)
        self.assertIn("a.p.title.localeCompare(b.p.title,'ru')", body)

        # Значения по умолчанию для всех фильтров заданы в состоянии.
        filters_line = re.search(r"filters:\{([^}]*)\}", self.site).group(1)
        for field in ("q", "fund", "city", "dorm", "level", "sort", "institutionType", "subject"):
            self.assertIn(f"{field}:", filters_line)

        # Нормализация приводит поля к безопасным типам до фильтрации.
        normalize = js_function(self.site, "normalize")
        self.assertIn("p.description=CLEAN(p.description)", normalize)
        self.assertIn("const o={...p,", normalize)
        self.assertIn("o.hay=norm(", normalize)


if __name__ == "__main__":
    unittest.main(verbosity=2)
