from contextlib import asynccontextmanager
from decimal import Decimal
import os
from pathlib import Path
from time import sleep

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field
import psycopg
from psycopg.rows import dict_row
from starlette.concurrency import run_in_threadpool

if __package__:
    from .organizer import organizer_router, require_organizer
else:
    from organizer import organizer_router, require_organizer

#ПОДКЛЮЧЕНИЕ
def get_connection():
    return psycopg.connect(
        host = os.environ["DB_HOST"],
        port = os.environ["DB_PORT"],
        dbname = os.environ["DB_NAME"],
        user = os.environ["DB_USER"],
        password = os.environ["DB_PASSWORD"],
        row_factory = dict_row,
        connect_timeout = 3
    )


# Одна и та же миграция применяется к новой БД и к сохранённому тому.
def prepare_database():
    migration_path = Path(__file__).with_name("001_results.sql")
    if not migration_path.exists():
        migration_path = migration_path.parent.parent / "db" / migration_path.name
    migration = migration_path.read_text(encoding="utf-8")
    initial_schema = migration_path.with_name("init.sql").read_text(encoding="utf-8")
    for attempt in range(30):
        try:
            with get_connection() as connection:
                connection.execute("SELECT pg_advisory_xact_lock(2051001)")
                tables = connection.execute("""
                    SELECT to_regclass('public.events') AS events,
                           to_regclass('public.participants') AS participants
                """).fetchone()
                if tables["events"] is None and tables["participants"] is None:
                    connection.execute(initial_schema)
                connection.execute("""
                    CREATE TABLE IF NOT EXISTS schema_migrations (
                        version text PRIMARY KEY
                    )
                """)
                applied = connection.execute(
                    "SELECT 1 FROM schema_migrations WHERE version = %s", ("001_results",),
                ).fetchone()
                if not applied:
                    connection.execute(migration)
                    connection.execute(
                        "INSERT INTO schema_migrations (version) VALUES (%s)", ("001_results",),
                    )
            return
        except psycopg.OperationalError:
            if attempt == 29:
                raise
            sleep(2)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await run_in_threadpool(prepare_database)
    yield


app = FastAPI(title="Спортивный фестиваль школы № 2051", lifespan=lifespan)
app.include_router(organizer_router)


@app.get("/health")
def health():
    try:
        with get_connection() as connection:
            connection.execute("SELECT 1 FROM results LIMIT 1")
    except psycopg.Error:
        raise HTTPException(status_code=503, detail="База данных пока недоступна")
    return {"status": "ok"}


#ГЛАВНАЯ СТРАНИЦА
@app.get("/")
def root():
    return {"message": "Учебный проект спортивного фестиваля школы № 2051"}

#СОБЫТИЯ
@app.get("/events")
def get_events():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT event, title, description, location, result_unit
                FROM events ORDER BY title, event
                """
            )
            return cursor.fetchall()

#ИНФОРМАЦИЯ О СОБЫТИИ
@app.get("/events/{discipline}")
def get_event_info(discipline: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT event, title, description, location,
                       result_unit, result_lower_is_better, result_step, result_min, result_max
                FROM events
                WHERE event = %s;
                """, (discipline,)
            )
            event = cursor.fetchone()
    
    if event is None:
        raise HTTPException(
            status_code = 404,
            detail = "Дисциплина не найдена"
        )
    
    return event

#ИНФОРМАЦИЯ ОБ УЧАСТНИКАХ ДИСЦИПЛИНЫ
@app.get("/events/{discipline}/participants")
def get_participants_discipline(discipline: str):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT event FROM events WHERE event = %s",
                (discipline,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                    status_code=404,
                    detail="Дисциплина не найдена"
                )

            cursor.execute(
                """
                SELECT id, name, discipline FROM participants
                WHERE discipline = %s;
                """, (discipline,)
            )
            result = cursor.fetchall()

    return result

#СПИСОК ВСЕХ УЧАСТНИКОВ
@app.get("/participants")
def get_participants_all():
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, name, discipline FROM participants"
            )
            return cursor.fetchall()

#КОНКРЕТНЫЙ УЧАСТНИК
@app.get("/participants/{participant_id}")
def get_participant(participant_id: int):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, name, discipline FROM participants
                WHERE id = %s;
                """, (participant_id,)
            )

            result = cursor.fetchone()

    if result is None:
        raise HTTPException(
                status_code = 404,
                detail = "Такого участника нет"
        )
    return result

#ЗАПИСЬ НА ДИСЦИПЛИНУ
@app.post("/events/{discipline}/register")
def register_participants(discipline: str, name: str):
    name = name.strip()

    if not name or len(name) >= 200:
        raise HTTPException(
            status_code = 422,
            detail = "Неправильное ФИО"
        )

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT event FROM events WHERE event = %s", (discipline,)
            )

            if cursor.fetchone() is None:
                raise HTTPException(
                status_code=404,
                detail="Дисциплина не найдена"
            )

            cursor.execute(
                """
                INSERT INTO participants(name, discipline)
                VALUES(%s, %s)
                RETURNING id, name, discipline;
                """, (name, discipline)
            )
            result = cursor.fetchone()

    if result is None:
        raise HTTPException(
            status_code = 404,
            detail = "Ошибочный ввод данных"
        )
    return result

#УДАЛЕНИЕ РЕГИСТРАЦИИ
@app.delete("/participants/{participant_id}", dependencies=[Depends(require_organizer)])
def delete_participant(participant_id: int):

    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                DELETE FROM participants
                WHERE id = %s
                RETURNING id, name, discipline;
                """, (participant_id,)
            )

            result = cursor.fetchone()

    if result is None:
        raise HTTPException(
            status_code = 404,
            detail = "Такого участника нет"
        )
    
    return result


class ResultInput(BaseModel):
    # null сбрасывает внесённый результат и возвращает заявку в список без места.
    value: Decimal | None = Field(..., ge=0, le=999999, decimal_places=2)


@app.get("/events/{discipline}/results")
def get_event_results(discipline: str):
    event = get_event_info(discipline)
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                WITH ranked AS (
                    SELECT p.id, p.name, r.value,
                       CASE WHEN r.value IS NOT NULL THEN
                           RANK() OVER (ORDER BY
                               CASE WHEN %s THEN r.value END ASC NULLS LAST,
                               CASE WHEN NOT %s THEN r.value END DESC NULLS LAST)
                       END AS place
                    FROM participants AS p
                    LEFT JOIN results AS r ON r.participant_id = p.id
                    WHERE p.discipline = %s
                )
                SELECT id, name, value, place,
                       CASE place WHEN 1 THEN 'Золото' WHEN 2 THEN 'Серебро' WHEN 3 THEN 'Бронза' END AS medal
                FROM ranked
                ORDER BY place NULLS LAST, name, id
                """,
                (event["result_lower_is_better"], event["result_lower_is_better"], discipline),
            )
            return cursor.fetchall()


@app.put("/participants/{participant_id}/result", dependencies=[Depends(require_organizer)])
def save_result(participant_id: int, result: ResultInput):
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.result_step, e.result_min, e.result_max
                FROM participants AS p JOIN events AS e ON e.event = p.discipline
                WHERE p.id = %s FOR UPDATE OF p
                """, (participant_id,),
            )
            rules = cursor.fetchone()
            if rules is None:
                raise HTTPException(status_code=404, detail="Такого участника нет")
            if rules["result_max"] is None:
                raise HTTPException(status_code=409, detail="Для этой дисциплины не настроены результаты")
            if result.value is None:
                cursor.execute("DELETE FROM results WHERE participant_id = %s", (participant_id,))
                return {"id": participant_id, "value": None}

            value = result.value
            step = rules["result_step"]
            if not rules["result_min"] <= value <= rules["result_max"] or value % step != 0:
                raise HTTPException(
                    status_code=422,
                    detail=f"Введите результат от {rules['result_min'].normalize():f} до "
                           f"{rules['result_max'].normalize():f} с шагом {step.normalize():f}.",
                )
            cursor.execute(
                """
                INSERT INTO results (participant_id, value) VALUES (%s, %s)
                ON CONFLICT (participant_id) DO UPDATE SET value = EXCLUDED.value
                """, (participant_id, value),
            )
            return {"id": participant_id, "value": value}
