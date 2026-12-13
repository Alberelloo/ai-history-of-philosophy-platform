"""Таблицы схемы ``knowledge`` (ontology.md, раздел 13)."""

from __future__ import annotations

import hashlib
import json
import weakref
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Float,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
    and_,
    select,
    text,
    update,
)
from sqlalchemy.engine import Connection

from philograph.platform.db import Migrations

SCHEMA = "knowledge"
metadata = MetaData()

# --- реестр ---
registry_versions = Table(
    "registry_versions",
    metadata,
    Column("version", Integer, primary_key=True),
    Column("time", DateTime(timezone=True), nullable=False),
    Column("actor", String(100), nullable=False),
    Column("change", Text, nullable=False),
    schema=SCHEMA,
)
entity_types = Table(
    "entity_types",
    metadata,
    Column("code", String(50), primary_key=True),
    Column("title", String(100), nullable=False),
    Column("parent", String(50)),
    Column("deprecated_by", String(50)),
    schema=SCHEMA,
)
relation_types = Table(
    "relation_types",
    metadata,
    Column("code", String(50), primary_key=True),
    Column("spec", JSON, nullable=False),  # названия, концы, родитель, свойства, семейства…
    Column("deprecated_by", String(50)),
    schema=SCHEMA,
)
qualifiers = Table(
    "qualifiers",
    metadata,
    Column("code", String(50), primary_key=True),
    Column("title", String(100), nullable=False),
    Column("value_kind", String(20), nullable=False),
    Column("allowed", JSON),
    schema=SCHEMA,
)
recipes = Table(
    "recipes",
    metadata,
    Column("code", String(50), primary_key=True),
    Column("spec", JSON, nullable=False),
    schema=SCHEMA,
)
proposals = Table(
    "type_proposals",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kind", String(20), nullable=False),
    Column("payload", JSON, nullable=False),
    Column("status", String(20), nullable=False),  # pending | accepted | rejected
    schema=SCHEMA,
)

# --- сущности ---
entities = Table(
    "entities",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("type", String(50), nullable=False, index=True),
    Column("primary", JSON, nullable=False),  # копия основных значений: даты, описание
    Column("redirect_to", String(40)),
    Column("retired_run", String(64)),  # запуск миграции, снявший сущность (knowledge:9)
    Column("retired_reason", String(20)),  # причина правила названий
    schema=SCHEMA,
)
names = Table(
    "names",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("entity_id", String(40), nullable=False, index=True),
    Column("lang", String(10), nullable=False),
    Column("text", String(300), nullable=False),
    Column("normalized", String(300), nullable=False, index=True),
    Column("kind", String(20), nullable=False),  # primary | variant | original
    schema=SCHEMA,
)
external_ids = Table(
    "external_ids",
    metadata,
    Column("entity_id", String(40), nullable=False),
    Column("system", String(30), primary_key=True),
    Column("value", String(100), primary_key=True),
    schema=SCHEMA,
)
merges = Table(
    "merges",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kept", String(40), nullable=False),
    Column("removed", String(40), nullable=False),
    Column("moved", JSON, nullable=False),  # что перенесено: для отмены
    Column("undone", Boolean, nullable=False),
    schema=SCHEMA,
)

# --- утверждения ---
statements = Table(
    "statements",
    metadata,
    Column("id", String(40), primary_key=True),
    Column("subject", String(40), nullable=False, index=True),
    Column("type", String(50), nullable=False, index=True),
    Column("object", String(40), index=True),
    Column("value", JSON),
    Column("qualifiers", JSON, nullable=False),
    Column("key", String(64), nullable=False, index=True),  # для объединения повторов
    Column("status", String(20), nullable=False),  # verified | sourced | generated | rejected
    Column("consensus", String(20), nullable=False),
    Column("consensus_manual", Boolean, nullable=False),
    Column("rank", String(20), nullable=False),  # preferred | normal | deprecated
    Column("provenance", JSON, nullable=False),
    Column("scope", String(100), nullable=False),
    Column("warnings", JSON, nullable=False),
    UniqueConstraint("key", "scope"),
    schema=SCHEMA,
)
attributions = Table(
    "attributions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("statement_id", String(40), nullable=False, index=True),
    Column("who_kind", String(20), nullable=False),  # entity | source | common
    Column("who", String(100)),
    Column("stance", String(20), nullable=False),  # asserts | disputes | mentions
    Column("place", String(200)),
    Column("run_id", String(64)),
    Column("hidden", Boolean, nullable=False),  # источник снят с публикации
    schema=SCHEMA,
)
evidence = Table(
    "evidence",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("statement_id", String(40), nullable=False, index=True),
    Column("paragraph_id", String(40), nullable=False, index=True),
    Column("source_id", String(40)),
    Column("quote", Text, nullable=False),
    Column("supports", Boolean, nullable=False),
    Column("lost", Boolean, nullable=False),
    Column("run_id", String(64)),
    schema=SCHEMA,
)
journal = Table(
    "journal",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("statement_id", String(40), nullable=False, index=True),
    Column("time", DateTime(timezone=True), nullable=False),
    Column("actor", String(100), nullable=False),
    Column("change", JSON, nullable=False),
    schema=SCHEMA,
)
processed = Table(
    "processed_events",
    metadata,
    Column("event_id", String(64), primary_key=True),
    schema=SCHEMA,
)

migrations = Migrations(SCHEMA, metadata)
migrations.add(1, "онтология: реестр, сущности, утверждения")(
    migrations.create_tables(
        "registry_versions",
        "entity_types",
        "relation_types",
        "qualifiers",
        "recipes",
        "type_proposals",
        "entities",
        "names",
        "external_ids",
        "merges",
        "statements",
        "attributions",
        "evidence",
        "journal",
        "processed_events",
    )
)

# --- наполнение и проверка (миграция 2) ---
filling_runs = Table(
    "filling_runs",
    metadata,
    Column("run_id", String(64), primary_key=True),
    Column("kind", String(30), nullable=False),  # extraction | core | wikidata | sample
    Column("target", String(100)),  # источник или версия
    Column("model", String(100)),
    Column("template_version", String(40)),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("created", Integer, nullable=False),
    Column("dropped", Integer, nullable=False),
    Column("cost_usd", JSON),
    Column("status", String(20), nullable=False),  # running | done | failed | rolled_back
    # Метрики запуска (миграция 10): извлекатель, источник, объём, время, токены, причины.
    Column("extractor", String(20)),  # gateway | external
    Column("source_id", String(100)),
    Column("fragments", Integer),
    Column("duration_seconds", Float),
    Column("input_tokens", Integer),
    Column("output_tokens", Integer),
    Column("drop_reasons", JSON),  # {код: число}
    Column("failure", Text),
    schema=SCHEMA,
)
review_items = Table(
    "review_items",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("kind", String(30), nullable=False),  # ambiguous_link | duplicate | proposal
    Column("payload", JSON, nullable=False),
    Column("status", String(20), nullable=False),  # open | resolved
    Column("resolution", JSON),
    schema=SCHEMA,
)
statement_views = Table(
    "statement_views",
    metadata,
    Column("statement_id", String(40), primary_key=True),
    Column("views", Integer, nullable=False),
    schema=SCHEMA,
)
review_samples = Table(
    "review_samples",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("sample", String(64), nullable=False, index=True),
    Column("statement_id", String(40), nullable=False),
    Column("decision", String(20)),  # correct | wrong
    schema=SCHEMA,
)
migrations.add(2, "наполнение и проверка")(
    migrations.create_tables("filling_runs", "review_items", "statement_views", "review_samples")
)

# --- упоминания в тексте (миграция 3) ---
mentions = Table(
    "mentions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("target_id", String(40), nullable=False, index=True),  # абзац, сноска или раздел
    Column("target_kind", String(20), nullable=False),  # paragraph | footnote | heading
    Column("source_id", String(40), nullable=False, index=True),
    Column("chapter_id", String(40)),
    Column("source_title", Text),  # для указателя «где читать» без запроса к библиотеке
    Column("chapter_title", Text),
    Column("entity_id", String(40), nullable=False, index=True),
    Column("start", Integer, nullable=False),
    Column("end", Integer, nullable=False),
    Column("method", String(20), nullable=False),  # name | context | model
    # Порядок абзаца в версии (миграция 6): первый абзац с упоминанием в главе для «Где читать».
    Column("position", Integer),
    schema=SCHEMA,
)
migrations.add(3, "упоминания в тексте")(migrations.create_tables("mentions"))

# Граф уже достраивался моделью: повторный запрос берёт сохранённое, модель не вызывается.
graph_extensions = Table(
    "graph_extensions",
    metadata,
    Column("entity_id", String(40), primary_key=True),
    Column("recipe", String(40), primary_key=True),
    Column("proposed", Integer, nullable=False),
    Column("time", DateTime(timezone=True), nullable=False),
    schema=SCHEMA,
)
migrations.add(4, "достройка графов")(migrations.create_tables("graph_extensions"))


def _lifespan_dash(conn: Connection) -> None:
    """Годы жизни через короткое тире без пробелов: «1724 – 1804» → «1724–1804».

    Меняются только записи типа ``lifespan`` с точной старой записью и копии дат в
    ``entities.primary``; ключ объединения повторов пересчитывается, потому что в него входит
    значение (тот же расчёт, что ``Statements._key`` для связи без объекта).
    """
    from philograph.knowledge.dates import LIFESPAN_DASH, OLD_LIFESPAN_DASH

    def fixed(value):
        if isinstance(value, dict) and OLD_LIFESPAN_DASH in str(value.get("original", "")):
            return {
                **value,
                "original": value["original"].replace(OLD_LIFESPAN_DASH, LIFESPAN_DASH),
            }
        return None

    rows = conn.execute(
        select(
            statements.c.id, statements.c.subject, statements.c.value, statements.c.qualifiers
        ).where(statements.c.type == "lifespan")
    ).all()
    changed: dict[str, tuple[str, str]] = {}  # сущность → (старая запись, новая)
    for row in rows:
        value = fixed(row.value)
        if value is None:
            continue
        payload = json.dumps(
            [[row.subject, None], "lifespan", value, row.qualifiers],
            sort_keys=True,
            ensure_ascii=False,
            default=str,
        )
        key = hashlib.sha256(payload.encode()).hexdigest()
        conn.execute(
            update(statements).where(statements.c.id == row.id).values(value=value, key=key)
        )
        changed[row.subject] = (row.value["original"], value["original"])
    # Копия дат в карточке сущности — только у тех, чьи годы жизни переписаны, и только
    # если копия совпадает со старой записью.
    for entity_id, (old, new) in changed.items():
        found = conn.execute(select(entities.c.primary).where(entities.c.id == entity_id)).first()
        primary = (found.primary if found else None) or {}
        dates = primary.get("dates")
        if isinstance(dates, dict) and dates.get("original") == old:
            conn.execute(
                update(entities)
                .where(entities.c.id == entity_id)
                .values(primary={**primary, "dates": {**dates, "original": new}})
            )


migrations.add(5, "даты: короткое тире без пробелов")(_lifespan_dash)


def _mention_position(conn: Connection) -> None:
    """Столбец ``position``: старые строки остаются без порядка до пересчёта упоминаний,
    «Где читать» для них берёт порядок вставки."""
    from sqlalchemy import inspect, text

    columns = {c["name"] for c in inspect(conn).get_columns("mentions", schema=SCHEMA)}
    if "position" not in columns:
        conn.execute(text(f"ALTER TABLE {SCHEMA}.mentions ADD COLUMN position INTEGER"))


migrations.add(6, "порядок абзаца у упоминания")(_mention_position)

# --- портреты персон (миграция 7) ---
portraits = Table(
    "portraits",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("entity_id", String(40), nullable=False, index=True),
    Column("file_id", String(64), nullable=False),  # sha256 в FileStore
    Column("width", Integer, nullable=False),
    Column("height", Integer, nullable=False),
    Column("author", String(500)),
    # Год — свободная строка, как его даёт источник: «1790», «after 330 BC», «2009 (фото)».
    Column("year", String(40)),
    Column("license", String(50), nullable=False),
    Column("license_url", String(500)),
    Column("source_url", String(500), nullable=False),
    Column("origin", String(200), nullable=False),  # wikidata:{qid} | commons:{File:...}
    Column("phash", String(64), nullable=False),
    Column("position", Integer, nullable=False),  # 0 — главное
    Column("status", String(20), nullable=False, server_default="draft"),  # draft | approved
    Column("hidden", Boolean, nullable=False, server_default=text("false")),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("entity_id", "phash"),
    schema=SCHEMA,
)
migrations.add(7, "портреты персон")(migrations.create_tables("portraits"))

# --- журнал действий запуска вне утверждений ---
# Что команда оператора изменила помимо утверждений (внешний QID, переименование, снятие):
# откат запуска читает его в обратном порядке ``seq``.
run_actions = Table(
    "run_actions",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("run_id", String(40), nullable=False, index=True),
    Column("seq", Integer, nullable=False),
    Column("kind", String(30), nullable=False),  # external | …
    Column("payload", JSON, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    schema=SCHEMA,
)
migrations.add(8, "журнал действий запуска")(migrations.create_tables("run_actions"))


def active(entities: Table = entities) -> Any:
    """Условие «действующая сущность»: не перенаправлена слиянием и не снята миграцией.
    Одно на всех потребителей (снимок, упоминания, поиск, дубли, внешние id)."""
    return and_(entities.c.redirect_to.is_(None), entities.c.retired_run.is_(None))


def retired(entities: Table = entities) -> Any:
    """Условие «снята миграцией»."""
    return entities.c.retired_run.is_not(None)


# Движки, у которых столбец снятия уже найден. Слабые ссылки: ``id`` движка после сборки
# мусора может достаться другому. «Нет» не запоминается: та же база может пройти миграцию
# до ``knowledge:9`` в этом же процессе, а столбец, раз появившись, не исчезает.
_HAS_RETIRED: weakref.WeakSet[Any] = weakref.WeakSet()


def has_retired(conn: Connection) -> bool:
    """Есть ли столбец снятия (схема ``knowledge:9``). Замер на чтение работает и на базе
    до миграции: там снятых нет. Проверка схемы кэшируется на движок."""
    engine = conn.engine
    if engine in _HAS_RETIRED:
        return True
    from sqlalchemy import inspect

    columns = {c["name"] for c in inspect(conn).get_columns("entities", schema=SCHEMA)}
    if "retired_run" in columns:
        _HAS_RETIRED.add(engine)
        return True
    return False


def active_in(conn: Connection) -> Any:
    """``active()`` для этой базы; на схеме до ``knowledge:9`` — только «не перенаправлена»."""
    return active() if has_retired(conn) else entities.c.redirect_to.is_(None)


def retired_ids(conn: Connection) -> set[str]:
    """Снятые сущности базы (на схеме до ``knowledge:9`` — пусто)."""
    if not has_retired(conn):
        return set()
    return set(conn.scalars(select(entities.c.id).where(retired())))


def _retired_columns(conn: Connection) -> None:
    """Столбцы снятия: старые строки — действующие (``NULL``)."""
    from sqlalchemy import inspect, text

    columns = {c["name"] for c in inspect(conn).get_columns("entities", schema=SCHEMA)}
    for name in ("retired_run VARCHAR(64)", "retired_reason VARCHAR(20)"):
        if name.split()[0] not in columns:
            conn.execute(text(f"ALTER TABLE {SCHEMA}.entities ADD COLUMN {name}"))


migrations.add(9, "снятие мусорных сущностей")(_retired_columns)


# Столбцы метрик запуска (knowledge:10): тип ``JSON`` есть и в Postgres, и в SQLite.
RUN_METRICS = (
    ("extractor", "VARCHAR(20)"),
    ("source_id", "VARCHAR(100)"),
    ("fragments", "INTEGER"),
    ("duration_seconds", "FLOAT"),
    ("input_tokens", "INTEGER"),
    ("output_tokens", "INTEGER"),
    ("drop_reasons", "JSON"),
    ("failure", "TEXT"),
)


def _run_metrics(conn: Connection) -> None:
    """Метрики запуска: старые строки сохраняются, у них столбцы пусты. Свежая база получает
    столбцы из метаданных в ``knowledge:2`` — здесь они пропускаются."""
    from sqlalchemy import inspect, text

    inspector = inspect(conn)
    if not inspector.has_table("filling_runs", schema=SCHEMA):
        return  # частичная схема (проверки отдельных миграций): столбцы придут с таблицей
    columns = {c["name"] for c in inspector.get_columns("filling_runs", schema=SCHEMA)}
    for name, kind in RUN_METRICS:
        if name not in columns:
            conn.execute(text(f"ALTER TABLE {SCHEMA}.filling_runs ADD COLUMN {name} {kind}"))


migrations.add(10, "метрики запусков извлечения")(_run_metrics)


def _mention_titles_wider(conn: Connection) -> None:
    """Названия источников и глав бывают длиннее 500 знаков — расширяем столбцы до text."""
    if conn.dialect.name != "postgresql":
        return  # в SQLite (тесты и локальный запуск) TEXT уже не имеет предела
    for column in ("source_title", "chapter_title"):
        conn.execute(text(f"ALTER TABLE {SCHEMA}.mentions ALTER COLUMN {column} TYPE text"))


migrations.add(11, "длинные названия источников в упоминаниях")(_mention_titles_wider)
