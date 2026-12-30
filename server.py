"""
Сервер навигатора. Исправлено: __file__, пробелы в роутах (/api/refresh, /api/health),
f-строки, докстринги, отступы; добавлены раздача programs.json, авто-чистка данных
при чтении и запуск через python server.py.
"""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from scraper import DATA_FILE, build_database
from fix_data import clean_payload

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(
    title="Поступай в Тульской области",
    description="Навигатор абитуриента по вузам и колледжам Тульской области",
    version="2.1.0",
)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


def _load_db() -> dict:
    """Читает базу и очищает её от проблем старого формата (пробелы, мусорные названия)."""
    if not DATA_FILE.exists():
        try:
            return build_database()
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Ошибка генерации базы данных: {e}")
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise HTTPException(status_code=500, detail=f"Повреждён файл programs.json: {e}")
    except IOError as e:
        raise HTTPException(status_code=500, detail=f"Ошибка чтения файла: {e}")
    return clean_payload(data)


app.mount("/assets", StaticFiles(directory=str(BASE_DIR / "assets")), name="assets")

@app.get("/инструкция.html")
def guide_page():
    return FileResponse(BASE_DIR / "инструкция.html", media_type="text/html")

@app.get("/index.html")
@app.get("/")
def serve_frontend():
    """Отдаём главную страницу приложения."""
    index_path = BASE_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="index.html не найден")
    return FileResponse(index_path, media_type="text/html")


@app.get("/programs.json")
def serve_programs_file():
    """Совместимость со статическим фронтендом: очищенная база по привычному пути."""
    return JSONResponse(_load_db())


@app.get("/api/programs")
def get_programs():
    """Возвращает очищенную базу программ; генерирует на лету, если файла нет."""
    return _load_db()


@app.get("/api/stats")
def get_stats():
    """Статистика по базе данных."""
    data = _load_db()
    programs = data.get("programs", [])
    cities, types, dormitory = {}, {"vuz": 0, "spo": 0}, {"Есть": 0, "Нет": 0}
    for p in programs:
        city = p.get("city", "Неизвестно")
        cities[city] = cities.get(city, 0) + 1
        types["vuz" if "11_vuz" in p.get("modes", []) else "spo"] += 1
        dormitory["Есть" if "Есть" in p.get("dormitory", "") else "Нет"] += 1
    tuitions = [p.get("tuitionPerYear", 0) for p in programs if isinstance(p.get("tuitionPerYear"), (int, float)) and p["tuitionPerYear"] >= 0]
    scores = [p["minScoreBudget"] for p in programs if p.get("minScoreBudget")]
    gpas = [p["minGpaBudget"] for p in programs if p.get("minGpaBudget")]
    return {
        "total_programs": len(programs),
        "total_institutions": data.get("institutions_count", 0),
        "by_city": cities, "by_type": types, "by_dormitory": dormitory,
        "avg_tuition": int(sum(tuitions) / len(tuitions)) if tuitions else None,
        "min_score": min(scores) if scores else None, "max_score": max(scores) if scores else None,
        "min_gpa": min(gpas) if gpas else None, "max_gpa": max(gpas) if gpas else None,
        "updated_at": data.get("updated_at", "Неизвестно"),
    }


@app.post("/api/refresh")
def refresh_programs():
    """Принудительно обновляет базу данных с сайтов организаций."""
    try:
        result = build_database()
        return JSONResponse(status_code=200, content={
            "status": "success",
            "message": f"База обновлена: {result.get('count', 0)} программ",
            "updated_at": result.get("updated_at", ""),
        })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Ошибка обновления базы: {e}")


@app.get("/api/health")
def health_check():
    """Проверка работоспособности сервера."""
    return {"status": "ok", "data_file_exists": DATA_FILE.exists(), "version": "2.1.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)