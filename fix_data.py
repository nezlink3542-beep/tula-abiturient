"""
Разовая чистка programs.json: python fix_data.py
Исправляет: пробелы в ключах/значениях, мусорные названия («Код профессии…»),
режимы приёма («на базе 11 классов»), сроки (Лечебное дело — 6 лет),
неверные комбинации ЕГЭ, разорванные слова в описаниях, несбалансированные скобки.
Не заменяет отсутствующие числа нулями. Исходная база хранится в data/catalogue-before-migration.json.
"""
import json
import math
import re
import shutil
import sys
from pathlib import Path

DATA_FILE = Path(__file__).resolve().parent / "programs.json"

JUNK_RE = re.compile(r"^(код|наименование)\s+(профессии|специальности|направления)", re.I)
HTML_TAG_RE = re.compile(r"<[^>]*>")


def strip_html(value) -> str:
    """Удаляет любые HTML-теги из строки (повторно, на случай вложенных конструкций)."""
    text = str(value or "")
    prev = None
    while prev != text:
        prev = text
        text = HTML_TAG_RE.sub("", text)
    return text


def safe_http_url(value):
    """Пропускает только абсолютные http(s)-ссылки; всё остальное заменяет на None."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    return value if value.startswith(("http://", "https://")) else None

CODE_TITLES = {
    "38.02.01": "Экономика и бухгалтерский учёт (по отраслям)",
    "38.02.08": "Торговое дело",
    "09.02.07": "Информационные системы и программирование",
    "09.02.12": "Техническая эксплуатация и сопровождение информационных систем",
    "54.01.20": "Графический дизайнер",
    "08.02.10": "Строительство железных дорог, путь и путевое хозяйство",
    "13.02.07": "Электроснабжение (по отраслям)",
    "23.02.01": "Организация перевозок и управление на транспорте (по видам)",
    "23.02.06": "Техническая эксплуатация подвижного состава железных дорог",
    "27.02.03": "Автоматика и телемеханика на транспорте (ж/д)",
}

GROUP_NAMES = {
    "01": "Математика и механика", "02": "Компьютерные науки", "04": "Химия",
    "05": "Науки о Земле", "06": "Биология", "07": "Архитектура", "08": "Строительство",
    "09": "Информатика и ВТ", "10": "Информационная безопасность", "11": "Электроника",
    "12": "Приборостроение", "13": "Энергетика", "15": "Машиностроение",
    "17": "Оружейные системы", "18": "Химические технологии", "19": "Биотехнологии",
    "20": "Техносферная безопасность", "21": "Нефтегаз и геодезия", "22": "Материаловедение",
    "23": "Наземный транспорт", "24": "Авиация и ракетная техника",
    "27": "Управление в техсистемах", "29": "Лёгкая промышленность",
    "31": "Клиническая медицина", "33": "Фармация", "34": "Сестринское дело",
    "35": "Сельское хозяйство", "36": "Ветеринария", "37": "Психология",
    "38": "Экономика и управление", "39": "Социология и соцработа", "40": "Юриспруденция",
    "41": "Политология", "42": "СМИ и коммуникации", "43": "Сервис и туризм",
    "44": "Образование и педагогика", "45": "Языкознание", "46": "История и архивы",
    "47": "Философия", "48": "Теология", "49": "Физкультура", "50": "Искусствознание",
    "51": "Культура", "52": "Театр", "53": "Музыка", "54": "Изобразительное искусство",
}

DUR_FIX = {"31.05.01": "6 лет (Специалитет)", "31.05.02": "6 лет (Специалитет)",
           "37.05.01": "5,5 лет (Специалитет)"}

R, M, I, F = "Русский язык", "Математика (проф.)", "Информатика", "Физика"
H, B, O, HI, L, IN, G = "Химия", "Биология", "Обществознание", "История", "Литература", "Иностранный язык", "География"

SUBJ_OVERRIDE = {
    "37.03.01": [[R], [B], [M, O]], "37.05.01": [[R], [B], [M, H]],
    "45.03.02": [[R], [IN], [HI, L]], "45.03.01": [[R], [L], [IN, HI]],
    "42.03.02": [[R], [L], [O, HI]], "42.03.01": [[R], [O], [HI, L]], "42.03.05": [[R], [O], [HI, L]],
    "33.05.01": [[R], [H], [B]], "04.03.01": [[R], [H], [M, F, B]], "04.05.01": [[R], [H], [M, F, B]],
    "06.03.01": [[R], [B], [H, M, F]], "19.03.01": [[R], [M], [H, B, F, I]],
    "54.03.01": [[R], [L], [O, HI]], "07.03.01": [[R], [M], [F, I]],
    "49.03.01": [[R], [B], [O, M]], "49.03.02": [[R], [B], [O, M]],
    "38.03.05": [[R], [M], [I, O, HI]], "05.03.06": [[R], [B], [G, H, M]],
    "46.03.01": [[R], [HI], [O, L, IN]], "46.03.02": [[R], [HI], [O, IN, L]],
    "39.03.01": [[R], [O], [M, HI, I]], "39.03.02": [[R], [O], [HI, M, B]], "39.03.03": [[R], [O], [HI, M, B]],
    "41.03.04": [[R], [O], [HI, IN]], "47.03.02": [[R], [O], [HI, L]],
    "47.03.03": [[R], [O], [HI, L]], "48.03.01": [[R], [O], [HI, L]],
    "50.03.01": [[R], [L], [O, HI, IN]], "50.03.04": [[R], [L], [O, HI, IN]],
    "51.03.02": [[R], [L], [O, HI]], "52.03.01": [[R], [L], [O, HI]],
    "52.03.02": [[R], [L], [O, HI]], "52.05.01": [[R], [L], [O, HI]], "53.03.02": [[R], [L], [O, HI]],
    "21.03.01": [[R], [M], [F, I, H]], "21.03.02": [[R], [M], [F, I, G]], "22.03.01": [[R], [M], [F, I, H]],
    "29.03.03": [[R], [M], [F, I, H]], "20.03.01": [[R], [M], [F, I, H, B]],
    "35.03.04": [[R], [B], [M, H, G]], "35.03.06": [[R], [M], [F, I, B]],
    "17.05.01": [[R], [M], [F, I]], "17.05.02": [[R], [M], [F, I]], "21.05.04": [[R], [M], [F, I]],
    "24.03.02": [[R], [M], [F, I]], "24.05.01": [[R], [M], [F, I]],
    "24.05.02": [[R], [M], [F, I]], "24.05.06": [[R], [M], [F, I]],
    "27.03.01": [[R], [M], [F, I]], "27.03.02": [[R], [M], [F, I]],
    "27.03.04": [[R], [M], [F, I]], "27.03.05": [[R], [M], [F, I]],
}


def subjects_for(code: str) -> list[list[str]]:
    """Корректные комбинации ЕГЭ по коду направления (с альтернативами)."""
    if code in SUBJ_OVERRIDE:
        return SUBJ_OVERRIDE[code]
    g = code[:2]
    tech = [[R], [M], [F, I]]
    it = [[R], [M], [I, F]]
    mapping = {
        "01": it, "02": it, "08": tech, "09": it, "10": it, "11": tech, "12": tech,
        "13": tech, "15": tech, "18": [[R], [M], [H, F, I]], "23": tech,
        "31": [[R], [H], [B]], "38": [[R], [M], [O, HI, I]], "40": [[R], [O], [HI, I]],
        "43": [[R], [O], [HI, M]], "44": [[R], [O], [M, HI, I]],
    }
    return mapping.get(g, [[R], [M], [O, F, I]])


def deep_trim(obj):
    """Убирает лишние пробелы в ключах и строковых значениях (баг старого JSON)."""
    if isinstance(obj, str):
        return re.sub(r"\s+", " ", obj).strip()
    if isinstance(obj, list):
        return [deep_trim(x) for x in obj]
    if isinstance(obj, dict):
        return {k.strip(): deep_trim(v) for k, v in obj.items()}
    return obj


def balance_parens(s: str) -> str:
    opens, closes = s.count("("), s.count(")")
    return s + ")" * (opens - closes) if opens > closes else s


CODE_IN_TITLE_RE = re.compile(r"\d{2}\.\d{2}\.\d{2}")


def clean_title(title: str, code: str) -> str:
    """Убирает код специальности в начале и разделяет склеенные названия.

    Например: «23.02.07 Название 1 23.02.07 Название 2» ->
    «Название 1 / Название 2».
    """
    title = strip_html(title).strip()
    if code:
        title = re.sub(
            rf"^{re.escape(code)}(?=\s|$|[.:;,-](?:\s|$))[\s.:;,-]*", "", title, flags=re.I
        ).strip()
    # Склеенные названия имеют перед вторым кодом пробел (иногда без него).
    parts = re.split(rf"\s+(?={CODE_IN_TITLE_RE.pattern}(?:\s|$))", title)
    cleaned_parts = []
    for part in parts:
        part = re.sub(
            rf"^{CODE_IN_TITLE_RE.pattern}(?=\s|$|[.:;,-](?:\s|$))[\s.:;,-]*", "", part.strip()
        ).strip()
        if part:
            cleaned_parts.append(part)
    unique_parts = list(dict.fromkeys(cleaned_parts))
    if len(unique_parts) > 1:
        return " / ".join(unique_parts)
    return unique_parts[0] if unique_parts else title


FIELDS = ('budgetSeats','paidSeats','tuitionPerYear','minScoreBudget','minScorePaid','minGpaBudget','minGpaPaid')
def parse_number(value, field):
    if value is None or isinstance(value, bool):return None
    if isinstance(value, str):
        st=value.strip().replace('\u00a0',' ').replace(' ','').replace(',','.')
        if not re.fullmatch(r"\d+(?:\.\d+)?", st):return None
        value=float(st)
    if not isinstance(value,(float,int)) or not math.isfinite(value) or value<0:return None
    if field.startswith('minGpa'):return float(value) if 2<=value<=5 else None
    return int(value) if value==int(value) else None
REGISTRY={s['shortInst']:s for s in json.loads((DATA_FILE.parent/'data'/'institutions.json').read_text('utf8'))}
def legacy_item(p):
    return not (p.get('officialSite') or p.get('sourceUrl') or p.get('facts')) and p.get('sourceLabel','').startswith(('Загружено с сайта','Справочник'))
def clean_program(p: dict) -> dict:
    p = deep_trim(p)
    code = str(p.get("code", ""))
    group, level = code[:2], code.split(".")[1] if "." in code else ""
    is_vuz = level in {"03", "05"}

    raw_title = strip_html(p.get("title", ""))
    title = re.sub(r"\s*\(г\.?\s*Тула[^)]*\)", "", raw_title, flags=re.I)
    title = re.sub(r"\s*\(на базе[^)]*\)", "", title, flags=re.I).strip()
    title = clean_title(title, code)
    p["titleUncertain"] = bool(p.get("titleUncertain", False))
    if JUNK_RE.match(title) or len(title) < 4:
        if code in CODE_TITLES:
            title = CODE_TITLES[code]
        else:
            title = f"{GROUP_NAMES.get(group, 'Направление')} · {code}"
            p["titleUncertain"] = True
    p["title"] = balance_parens(title)

    # Режимы приёма из пометки в исходном названии
    if re.search(r"на базе\s*(11|среднего общего)", raw_title, re.I):
        p["modes"] = ["11_spo"]
    elif re.search(r"на базе\s*(9|основного общего)", raw_title, re.I):
        p["modes"] = ["9_spo"]
    elif not p.get("modes"):
        p["modes"] = ["11_vuz"] if is_vuz else ["9_spo", "11_spo"]

    if is_vuz and not p.get("requiredSubjects"):
        p["requiredSubjects"] = subjects_for(code)
    was_legacy=legacy_item(p)
    reg=REGISTRY.get(p.get('shortInst'),{})
    if was_legacy:
        p["form"]="Уточняется"
        p["sourceLabel"]="Уточняется в приёмной комиссии · исходный справочник"
        p["catalogueStatus"]="legacy-listing"
    for k in FIELDS:
        p[k]=None if was_legacy else parse_number(p.get(k),k)
    p.setdefault("officialSite",reg.get("officialSite"))
    p.setdefault("sourceUrl",p["officialSite"])
    p.setdefault("scoresUrl",None)
    p["sourceUrl"]=safe_http_url(p.get("sourceUrl"))
    p["scoresUrl"]=safe_http_url(p.get("scoresUrl"))
    p.setdefault("isEstimated",False)
    # Keep original profile names, dated source facts and exact URL query strings intact.
    if not p.get("description") or p["description"].startswith("Программа «"):
        p["description"]=f"Программа «{p['title']}» ({code}). {p.get('institution','')}, {p.get('city','')}."
    return p


def clean_payload(data: dict, stats: dict | None = None) -> dict:
    data = deep_trim(data)
    if stats is not None:
        stats.setdefault("changed", 0)
        stats.setdefault("titles", 0)
        stats.setdefault("dropped_duplicates", 0)
    programs, seen = [], set()
    for p in data.get("programs", []):
        original = p
        p = clean_program(p)
        key = (p.get("shortInst"), p.get("code"))
        if key in seen:
            if stats is not None:
                stats["dropped_duplicates"] += 1
            continue
        seen.add(key)
        programs.append(p)
        if stats is not None:
            if p != original:
                stats["changed"] += 1
            if p.get("title") != original.get("title"):
                stats["titles"] += 1
    for idx, p in enumerate(programs, 1):
        p["id"] = idx
    data["programs"] = programs
    data["count"] = len(programs)
    data["institutions_count"] = len({p.get("shortInst") for p in programs})
    return data


if __name__ == "__main__":
    if not DATA_FILE.exists():
        raise SystemExit("programs.json не найден рядом со скриптом")
    raw=json.loads(DATA_FILE.read_text("utf-8-sig"))
    backup=DATA_FILE.parent/"data"/"catalogue-before-migration.json"
    if raw.get("schemaVersion")!=3 and not backup.exists():shutil.copy2(DATA_FILE,backup)
    stats={}
    cleaned=clean_payload(raw,stats)
    tmp=DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(cleaned,ensure_ascii=False,indent=2,allow_nan=False)+"\n","utf8");tmp.replace(DATA_FILE)
    ranhigs=[p for p in cleaned["programs"] if "ранхигс" in str(p.get("shortInst","")).casefold()]
    print(f"Готово: {cleaned['count']} программ, {cleaned['institutions_count']} записей организаций/площадок. Официальные ссылки и null сохранены.")
    print(f"Исправлено строк: {stats['changed']}, названий: {stats['titles']}. ТФ РАНХиГС: {'да' if ranhigs else 'нет'} ({len(ranhigs)} программ).")
    # Всегда синхронизируем офлайн-снимок, даже при ручном запуске fix_data.py.
    sys.path.insert(0, str(DATA_FILE.parent / "tools"))
    import sync_snapshot
    sync_snapshot.run(DATA_FILE.parent)
