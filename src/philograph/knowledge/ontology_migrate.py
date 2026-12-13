"""Миграция существующей онтологии (спецификация ontology-migration): язык, мусор, русские
названия, дубли персон — без удаления сущностей и утверждений, с откатом по запуску.

Шаги — данные ``STEPS``, по порядку спецификации. У каждого шага есть планировщик
``plan(view) → [Action]`` над проекцией ``View`` (сущности, названия, QID, снятые — в памяти)
и запись действия в базу. Сухой прогон (``plan``) применяет действия только к проекции:
база не меняется, модель не вызывается (кроме одной пробы ``--estimate``). Настоящий запуск
(``run``) выполняет те же действия и пишет каждое в журнал действий запуска ``run_actions``;
``rollback`` отменяет их в обратном порядке.

1. ``normalize_names`` — текст названия в форме strip+NFC (``naming.clean``), ключ поиска
   ``normalized`` — по текущему ``naming.normalize`` (О24).
2. ``manifest_qids`` — решения манифеста QID (``LifeDates.apply`` с общим ``run_id``); пары
   ``qid_taken`` с ``accepted`` — шагу ``dedupe`` как подтверждённые, ``pending`` с держателем
   — в очередь ``review:qid_candidate``.
3. ``lang_fix`` — язык названия по письменности (``naming.lang_for``).
4. ``retire`` — снятие сущности (кроме источников), чья подпись не проходит правило названий.
5. ``wikidata_labels`` — подпись ``ru`` записи Wikidata основным названием.
6. ``translate`` — перевод моделью пакетами, только при ``translate="model"``.
7. ``dedupe`` — слияние вариантов персон (``dedupe.plan``); совпадения основных названий у
   не-персон одного типа — в очередь (``review:same_name``).
8. ``verify`` — ``integrity.compare``: потеря — аварийный откат (код 1).

В событиях — только идентификаторы, коды и числа; названия видны лишь в отчёте JSON.

    python -m philograph.knowledge.ontology_migrate plan [--manifest M] [--from-file WD] [--estimate] [--batch 50] [--limit N]
    python -m philograph.knowledge.ontology_migrate run [--manifest M] [--translate off|model] [--from-file WD] [--batch 50] [--limit N]
    python -m philograph.knowledge.ontology_migrate retire <id>... --reason not_historical|not_a_person [--dry-run]
    python -m philograph.knowledge.ontology_migrate rollback <run_id>
"""  # noqa: E501

from __future__ import annotations

import argparse
import copy
import json
import math
import os
import sys
import time
import uuid
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import partial
from itertools import combinations
from pathlib import Path
from typing import Any

import httpx
import yaml
from sqlalchemy import and_, delete, select, update

from philograph.knowledge import dedupe, integrity, run_actions
from philograph.knowledge import schema as t
from philograph.knowledge.entities import merge_names
from philograph.knowledge.epoch_dates import ManifestError, load_manifest
from philograph.knowledge.geo_enrich import file_fetch
from philograph.knowledge.life_dates import LifeDates, check_manifest
from philograph.knowledge.naming import (
    check_name,
    clean,
    is_russian,
    lang_for,
    normalize,
)
from philograph.knowledge.snapshot import label_of
from philograph.knowledge.statements import Statements
from philograph.knowledge.wikidata import Fetch, WikidataError, fetch_entity, http_fetch
from philograph.platform import context, events
from philograph.platform.client import ServiceClient, ServiceUnavailable

events.define(
    "knowledge.migration.step",
    "info",
    "Шаг миграции онтологии",
    required=("run_id", "step", "actions", "dry_run"),
)
events.define(
    "knowledge.migration.translated",
    "info",
    "Пакет перевода названий проверен",
    required=("run_id", "batch", "accepted", "rejected"),
)
events.define(
    "knowledge.migration.run",
    "info",
    "Миграция онтологии завершена",
    required=(
        "run_id",
        "dry_run",
        "translate",
        "retired",
        "renamed_wikidata",
        "renamed_model",
        "merged",
        "folded",
        "review",
        "statements_before",
        "statements_after",
        "lost",
        "a1_before",
        "a1_after",
    ),
)
events.define(
    "knowledge.migration.aborted",
    "error",
    "Миграция потеряла утверждения и откачена",
    required=("run_id", "lost", "lost_attributions"),
)
events.define(
    "knowledge.migration.failed",
    "error",
    "Миграция прервалась исключением; откат — по run_id",
    required=("run_id", "dry_run", "error"),
)
events.define(
    "knowledge.migration.rolled_back",
    "info",
    "Запуск миграции откачен",
    required=("run_id", "actions", "merges_undone", "restored", "kept"),
)
events.define(
    "knowledge.entity.retired",
    "info",
    "Сущность снята миграцией",
    required=("entity_id", "type", "reason", "run_id"),
)
events.define(
    "knowledge.entities.retired",
    "info",
    "Запуск снятия сущностей оператором",
    required=("run_id", "reason", "retired", "dry_run"),
)
events.define(
    "knowledge.entity.restored",
    "info",
    "Снятая сущность возвращена",
    required=("entity_id", "run_id"),
)

STEPS = (
    "normalize_names",
    "manifest_qids",
    "lang_fix",
    "retire",
    "wikidata_labels",
    "translate",
    "dedupe",
    "verify",
)
SOURCE = "source"
PERSON = "person"
QID_SYSTEM = "wikidata"
SAME_NAME = "review:same_name"  # совпали основные названия у не-персон одного типа
DEFAULT_BATCH = 50
FETCH_ERRORS = (WikidataError, httpx.HTTPError, KeyError, ValueError, TypeError)
REASONS = ("unknown_item", "duplicate_item", "not_russian")
# Причины снятия оператором (подкоманда ``retire``): не правило названий, а содержание.
# ``not_historical`` — мифологическая, божественная или вымышленная фигура; ``not_a_person`` —
# этноним, прозвище или описание вместо имени лица. Закрытый перечень: неизвестная причина —
# отказ команды до изменений.
RETIRE_REASONS = ("not_historical", "not_a_person")
TRANSLATION_SCHEMA = {
    "type": "object",
    "required": ["translations"],
    "properties": {
        "translations": {
            "type": "array",
            "items": {
                "type": "object",
                "required": ["n", "ru"],
                "properties": {"n": {"type": "integer"}, "ru": {"type": "string"}},
            },
        }
    },
}


class Aborted(Exception):
    """Проверка сохранности нашла потери: запуск откачен."""

    def __init__(self, report: Report) -> None:
        super().__init__("потеряны утверждения или атрибуции")
        self.report = report


class Failed(Exception):
    """Запуск прервался исключением; база может быть в промежуточном состоянии.

    Автоотката нет: номер запуска ``run_id`` — для ``rollback`` оператором. Исходное
    исключение — в ``__cause__``."""

    def __init__(self, run_id: str, *, dry_run: bool = False) -> None:
        super().__init__(f"запуск {run_id} прервался")
        self.run_id = run_id
        self.dry_run = dry_run


class Interrupted(KeyboardInterrupt):
    """``KeyboardInterrupt`` посреди запуска с его ``run_id``: прерывание не глотается, но
    оператор знает, что откатывать. Исходное прерывание — в ``__cause__``."""

    def __init__(self, run_id: str, *, dry_run: bool = False) -> None:
        super().__init__(f"запуск {run_id} прерван")
        self.run_id = run_id
        self.dry_run = dry_run


class UnknownRun(LookupError):
    """Такого запуска не было: нет ни отметки начала, ни действий, ни слияний."""


class RetireError(ValueError):
    """Список снятия не прошёл проверку: команда ничего не изменила."""


@dataclass(frozen=True)
class Action:
    step: str
    kind: str
    payload: dict[str, Any]

    def to_json(self) -> dict[str, Any]:
        return {"step": self.step, "kind": self.kind, **self.payload}


# --- проекция -------------------------------------------------------------------------


@dataclass
class View:
    """Проекция онтологии в памяти: действующие сущности с названиями, QID и датами."""

    entities: dict[str, dict[str, Any]]  # id → {type, names: [строки names], qid, dates}
    retired: dict[str, str] = field(default_factory=dict)  # id → причина
    redirect: dict[str, str] = field(default_factory=dict)  # слито: removed → kept

    @classmethod
    def load(cls, engine: Any) -> View:
        with engine.begin() as conn:
            rows = conn.execute(select(t.entities).where(t.active())).mappings().all()
            names: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for r in conn.execute(select(t.names).order_by(t.names.c.id)).mappings():
                names[r["entity_id"]].append(dict(r))
            qids = dict(
                conn.execute(
                    select(t.external_ids.c.entity_id, t.external_ids.c.value)
                    .where(t.external_ids.c.system == QID_SYSTEM)
                    .order_by(t.external_ids.c.value.desc())
                ).all()
            )
        return cls(
            entities={
                r["id"]: {
                    "type": r["type"],
                    "names": names.get(r["id"], []),
                    "qid": qids.get(r["id"]),
                    "dates": (r["primary"] or {}).get("dates"),
                }
                for r in rows
            }
        )

    def active(self) -> list[str]:
        return sorted(e for e in self.entities if e not in self.retired and e not in self.redirect)

    def label(self, entity_id: str) -> str:
        return label_of(self.entities[entity_id]["names"], entity_id)

    def apply(self, action: Action) -> None:
        p = action.payload
        if action.kind == "name_text":
            for n in self.entities[p["entity"]]["names"]:
                if n["id"] == p["name_id"]:
                    n["text"], n["normalized"] = p["text"], p["normalized"]
        elif action.kind == "lang":
            for n in self.entities[p["entity"]]["names"]:
                if n["id"] == p["name_id"]:
                    n["lang"] = p["lang"]
        elif action.kind == "retire":
            self.retired[p["entity"]] = p["reason"]
        elif action.kind == "rename":
            _rename_names(self.entities[p["entity"]]["names"], p["lang"], p["text"])
        elif action.kind == "external":
            self.entities[p["entity"]]["qid"] = p["qid"]
        elif action.kind == "merge":
            kept, removed = self.entities[p["kept"]], self.entities[p["removed"]]
            # Правило ``Entities.merge`` — одна функция ``merge_names``.
            kept_kinds, removed_kinds = merge_names(kept["names"], removed["names"])
            names = []
            for n, kind in zip(
                [*kept["names"], *removed["names"]], [*kept_kinds, *removed_kinds], strict=True
            ):
                if kind is not None:
                    names.append({**n, "kind": kind})
            kept["names"] = names
            kept["qid"] = kept["qid"] or removed["qid"]
            kept["dates"] = kept["dates"] or removed["dates"]
            self.redirect[p["removed"]] = p["kept"]

    def persons(self) -> list[dedupe.Entity]:
        return [
            dedupe.Entity(
                id=e,
                type=self.entities[e]["type"],
                names=tuple(
                    sorted((n["kind"], normalize(n["text"])) for n in self.entities[e]["names"])
                ),
                dates=self.entities[e]["dates"],
                qid=self.entities[e]["qid"],
            )
            for e in self.active()
            if self.entities[e]["type"] == PERSON
        ]


def _rename_names(names: list[dict[str, Any]], lang: str, text: str) -> None:
    """Правило ``Entities.set_primary_name`` в проекции: прежние основные — варианты."""
    key = normalize(text)
    for n in names:
        if n["kind"] == "primary":
            n["kind"], n["lang"] = "variant", lang_for(n["text"], n["lang"])
    same = next((n for n in names if n["normalized"] == key), None)
    if same is not None:
        same.update(kind="primary", lang=lang_for(text, lang), text=text)
    else:
        names.append(
            {
                "id": None,
                "lang": lang_for(text, lang),
                "text": text,
                "normalized": key,
                "kind": "primary",
            }
        )


def a1(view: View) -> float:
    """Доля действующих сущностей, кроме источников, с русской подписью (А1)."""
    ids = [e for e in view.active() if view.entities[e]["type"] != SOURCE]
    if not ids:
        return 1.0
    return round(sum(is_russian(view.label(e)) for e in ids) / len(ids), 4)


# --- отчёт ----------------------------------------------------------------------------


@dataclass
class Report:
    run_id: str
    dry_run: bool
    translate: str
    names_normalized: int = 0
    lang_fixed: int = 0
    retired: Counter[str] = field(default_factory=Counter)
    retired_list: list[dict[str, Any]] = field(default_factory=list)
    renamed: Counter[str] = field(default_factory=lambda: Counter({"wikidata": 0, "model": 0}))
    renamed_list: list[dict[str, Any]] = field(default_factory=list)
    untranslated: Counter[str] = field(default_factory=Counter)
    to_translate: int = 0
    batches: int = 0
    failed_batches: int = 0
    externals: int = 0
    merged: int = 0
    folded: int = 0
    review: int = 0
    statements: dict[str, int] = field(default_factory=dict)
    attributions: dict[str, int] = field(default_factory=dict)
    a1: dict[str, float] = field(default_factory=dict)
    estimate_usd: float | None = None
    steps: dict[str, int] = field(default_factory=dict)
    actions: list[Action] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "dry_run": self.dry_run,
            "translate": self.translate,
            "steps": {s: self.steps.get(s, 0) for s in STEPS},
            "names_normalized": self.names_normalized,
            "lang_fixed": self.lang_fixed,
            "retired": dict(sorted(self.retired.items())),
            "retired_list": self.retired_list,
            "renamed": dict(self.renamed),
            "renamed_list": self.renamed_list,
            "untranslated": dict(sorted(self.untranslated.items())),
            "to_translate": self.to_translate,
            "batches": self.batches,
            "failed_batches": self.failed_batches,
            "externals": self.externals,
            "merged": self.merged,
            "folded": self.folded,
            "review": self.review,
            "statements": self.statements,
            "attributions": self.attributions,
            "a1": self.a1,
            "estimate_usd": self.estimate_usd,
        }


# --- снятие оператором ----------------------------------------------------------------


@dataclass
class RetireReport:
    """Отчёт подкоманды ``retire``: что снято, с какой причиной, был ли сухой прогон."""

    run_id: str
    reason: str
    dry_run: bool
    retired: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, Any]] = field(default_factory=list)

    def to_json(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "dry_run": self.dry_run,
            "reason": self.reason,
            "retired": self.retired,
            "skipped": self.skipped,
        }


# --- миграция -------------------------------------------------------------------------


class Migration:
    def __init__(
        self,
        statements: Statements,
        review: Any = None,
        fetch: Fetch | None = None,
        llm: ServiceClient | None = None,
    ) -> None:
        self.statements = statements
        self.entities = statements.entities
        self.engine = statements.engine
        self.review = review
        self.fetch = fetch
        self.llm = llm

    # --- общий проход ---

    def plan(
        self,
        *,
        manifest: dict[str, Any] | None = None,
        estimate: bool = False,
        batch: int = DEFAULT_BATCH,
        limit: int | None = None,
    ) -> Report:
        """Сухой прогон: тот же отчёт без записи в базу и без модели (кроме ``estimate``)."""
        return self._pass(
            dry_run=True,
            translate="off",
            manifest=manifest,
            batch=batch,
            limit=limit,
            estimate=estimate,
        )

    def run(
        self,
        *,
        manifest: dict[str, Any] | None = None,
        translate: str = "off",
        batch: int = DEFAULT_BATCH,
        limit: int | None = None,
    ) -> Report:
        """Запуск; потеря утверждений или атрибуций — откат и ``Aborted``."""
        if translate not in ("off", "model"):
            raise ValueError("translate: off | model")
        return self._pass(
            dry_run=False, translate=translate, manifest=manifest, batch=batch, limit=limit
        )

    def retire(self, entity_ids: list[str], reason: str, *, dry_run: bool = False) -> RetireReport:
        """Снять сущности по решению оператора (спецификация ``ontology-migration``,
        «Снятие по решению оператора»).

        Список проверяется целиком до первой записи: нет сущности, снята, слита или источник —
        ``RetireError``, и не снимается никто. Снятие — та же запись ``retired_run`` /
        ``retired_reason``, что у шага ``retire``; строки не удаляются. Действие идёт в
        ``run_actions`` (откат — общей командой ``rollback``), события — после коммита.
        """
        if reason not in RETIRE_REASONS:
            raise RetireError(f"причина: {' | '.join(RETIRE_REASONS)}")
        ids = list(dict.fromkeys(entity_ids))
        if not ids:
            raise RetireError("список снятия пуст")
        with self.engine.begin() as conn:
            rows = conn.execute(select(t.entities).where(t.entities.c.id.in_(ids))).mappings().all()
            names: dict[str, list[dict[str, Any]]] = defaultdict(list)
            for n in conn.execute(
                select(t.names).where(t.names.c.entity_id.in_(ids)).order_by(t.names.c.id)
            ).mappings():
                names[n["entity_id"]].append(dict(n))
        by_id = {r["id"]: r for r in rows}
        for entity_id in ids:
            row = by_id.get(entity_id)
            if row is None:
                raise RetireError(f"{entity_id}: сущности нет")
            if row["type"] == SOURCE:
                raise RetireError(f"{entity_id}: источник библиотеки не снимается")
            if row["redirect_to"]:
                raise RetireError(f"{entity_id}: сущность слита")
            if row["retired_run"]:
                raise RetireError(f"{entity_id}: сущность уже снята")

        report = RetireReport(run_id=f"ret_{uuid.uuid4().hex[:12]}", reason=reason, dry_run=dry_run)
        report.retired = [
            {
                "id": entity_id,
                "type": by_id[entity_id]["type"],
                "label": label_of(names.get(entity_id, []), entity_id),
            }
            for entity_id in ids
        ]
        if dry_run:
            events.emit(
                "knowledge.entities.retired",
                run_id=report.run_id,
                reason=reason,
                retired=len(report.retired),
                dry_run=True,
            )
            return report

        run_actions.start(self.engine, report.run_id)
        with self.engine.begin() as conn:
            for entry in report.retired:
                changed = conn.execute(
                    update(t.entities)
                    .where(
                        and_(
                            t.entities.c.id == entry["id"],
                            t.entities.c.retired_run.is_(None),
                            t.entities.c.redirect_to.is_(None),
                        )
                    )
                    .values(retired_run=report.run_id, retired_reason=reason)
                ).rowcount
                if not changed:
                    raise RetireError(f"{entry['id']}: сущность изменилась до записи")
                run_actions.record_in(
                    conn,
                    report.run_id,
                    "retire",
                    {"entity": entry["id"], "type": entry["type"], "reason": reason},
                )
        for entry in report.retired:
            events.emit(
                "knowledge.entity.retired",
                entity_id=entry["id"],
                type=entry["type"],
                reason=reason,
                run_id=report.run_id,
            )
        events.emit(
            "knowledge.entities.retired",
            run_id=report.run_id,
            reason=reason,
            retired=len(report.retired),
            dry_run=False,
        )
        return report

    def _pass(
        self,
        *,
        dry_run: bool,
        translate: str,
        manifest: dict[str, Any] | None,
        batch: int,
        limit: int | None,
        estimate: bool = False,
    ) -> Report:
        if manifest is not None:
            check_manifest(manifest)
        if batch < 1:
            raise ValueError("batch ≥ 1")
        if limit is not None and limit < 0:
            raise ValueError("limit ≥ 0")
        report = Report(run_id=f"mig_{uuid.uuid4().hex[:12]}", dry_run=dry_run, translate=translate)
        base = integrity.baseline(self.engine)
        view = View.load(self.engine)
        report.statements = {"before": len(base.statements)}
        report.attributions = {"before": sum(sum(c.values()) for c in base.attributions.values())}
        report.a1["before"] = a1(view)
        if not dry_run:
            run_actions.start(self.engine, report.run_id)
        try:
            self._steps(report, base, view, manifest, translate, batch, limit, estimate)
        except Aborted:
            raise
        except Exception as exc:
            # База могла остаться в промежуточном состоянии: номер запуска — в журнал и
            # вызывающему, чтобы оператор мог откатить (``rollback <run_id>``).
            self._emit_failed(report, exc)
            raise Failed(report.run_id, dry_run=dry_run) from exc
        except KeyboardInterrupt as exc:
            # Прерывание оператором — то же промежуточное состояние; прерывание идёт дальше,
            # но уже с номером запуска.
            self._emit_failed(report, exc)
            raise Interrupted(report.run_id, dry_run=dry_run) from exc
        self._emit_run(report)
        return report

    def _steps(
        self,
        report: Report,
        base: Any,
        view: View,
        manifest: dict[str, Any] | None,
        translate: str,
        batch: int,
        limit: int | None,
        estimate: bool,
    ) -> None:
        dry_run = report.dry_run
        confirmed: list[tuple[str, str]] = []
        for step in STEPS:
            if step == "verify":
                continue
            found = getattr(self, f"_step_{step}")(
                view,
                report,
                manifest=manifest,
                translate=translate,
                batch=batch,
                limit=limit,
                estimate=estimate,
                confirmed=confirmed,
            )
            for action in found:
                view.apply(action)
            report.steps[step] = len(found)
            report.actions.extend(found)
            events.emit(
                "knowledge.migration.step",
                run_id=report.run_id,
                step=step,
                actions=len(found),
                dry_run=dry_run,
            )
        self._verify(report, base, view)
        report.steps["verify"] = 0
        events.emit(
            "knowledge.migration.step",
            run_id=report.run_id,
            step="verify",
            actions=0,
            dry_run=dry_run,
        )
        if report.statements.get("lost") or report.attributions.get("lost"):
            self._abort(report)

    def _emit_failed(self, report: Report, exc: BaseException) -> None:
        events.emit(
            "knowledge.migration.failed",
            error_kind="exception",
            run_id=report.run_id,
            dry_run=report.dry_run,
            error=type(exc).__name__,
        )

    def _emit_run(self, report: Report) -> None:
        events.emit(
            "knowledge.migration.run",
            run_id=report.run_id,
            dry_run=report.dry_run,
            translate=report.translate,
            retired=sum(report.retired.values()),
            renamed_wikidata=report.renamed["wikidata"],
            renamed_model=report.renamed["model"],
            merged=report.merged,
            folded=report.folded,
            review=report.review,
            statements_before=report.statements["before"],
            statements_after=report.statements["after"],
            lost=report.statements["lost"],
            a1_before=report.a1["before"],
            a1_after=report.a1["after"],
        )

    def _record(self, report: Report, action: Action) -> None:
        """Действие без записи в базу через ``engine`` (слияние ведёт свой журнал ``merges``)."""
        if not report.dry_run:
            run_actions.record(self.engine, report.run_id, action.kind, action.to_json())

    # --- шаги ---

    def _life(self) -> LifeDates:
        return LifeDates(self.statements, self.fetch or _no_fetch, self.review)

    def _step_manifest_qids(
        self, view: View, report: Report, *, manifest, confirmed, **_: Any
    ) -> list[Action]:
        if manifest is None:
            return []
        life = self._life()
        result = life.apply(manifest, dry_run=report.dry_run, run_id=report.run_id, merge=False)
        confirmed.extend(result.confirmed)
        report.externals = result.externals
        found = [Action("manifest_qids", "external", dict(x)) for x in result.externals_list]
        # Записи без решения, у кандидата которых есть держатель, — в очередь.
        open_, distinct = dedupe.duplicate_items(self.engine)
        for entry in manifest["entities"]:
            if entry.get("decision", "pending") != "pending":
                continue
            for c in entry.get("candidates") or []:
                holder = c.get("holder")
                if (
                    not holder
                    or holder not in view.entities
                    or entry["entity"] not in view.entities
                ):
                    continue
                pair = tuple(sorted((entry["entity"], holder)))
                if pair in open_ or pair in distinct:
                    continue
                report.review += 1
                if report.dry_run:
                    open_.add(pair)
                else:
                    dedupe.propose(
                        self.engine,
                        entry["entity"],
                        holder,
                        "review:qid_candidate",
                        open_,
                        run_id=report.run_id,
                    )
        return found

    def _step_normalize_names(self, view: View, report: Report, **_: Any) -> list[Action]:
        """Хранимый текст — strip+NFC, ключ поиска — текущий ``normalize``: иначе запрос не
        находит название, а дубль не сливается (О24)."""
        found = []
        for entity_id in view.active():
            for n in view.entities[entity_id]["names"]:
                text = clean(n["text"])
                key = normalize(text)
                if text == n["text"] and key == n["normalized"]:
                    continue
                action = Action(
                    "normalize_names",
                    "name_text",
                    {
                        "entity": entity_id,
                        "name_id": n["id"],
                        "old_text": n["text"],
                        "old_normalized": n["normalized"],
                        "text": text,
                        "normalized": key,
                    },
                )
                if not report.dry_run:
                    with self.engine.begin() as conn:
                        conn.execute(
                            update(t.names)
                            .where(t.names.c.id == n["id"])
                            .values(text=text, normalized=key)
                        )
                        run_actions.record_in(conn, report.run_id, action.kind, action.to_json())
                found.append(action)
        report.names_normalized = len(found)
        return found

    def _step_lang_fix(self, view: View, report: Report, **_: Any) -> list[Action]:
        found = []
        for entity_id in view.active():
            for n in view.entities[entity_id]["names"]:
                lang = lang_for(n["text"], n["lang"])
                if lang == n["lang"]:
                    continue
                action = Action(
                    "lang_fix",
                    "lang",
                    {"entity": entity_id, "name_id": n["id"], "old_lang": n["lang"], "lang": lang},
                )
                if not report.dry_run:
                    with self.engine.begin() as conn:
                        conn.execute(
                            update(t.names).where(t.names.c.id == n["id"]).values(lang=lang)
                        )
                        run_actions.record_in(conn, report.run_id, action.kind, action.to_json())
                found.append(action)
        report.lang_fixed = len(found)
        return found

    def _step_retire(self, view: View, report: Report, **_: Any) -> list[Action]:
        found = []
        for entity_id in view.active():
            type_ = view.entities[entity_id]["type"]
            if type_ == SOURCE:
                continue
            label = view.label(entity_id)
            reason = check_name(type_, label)
            if reason is None:
                continue
            action = Action(
                "retire", "retire", {"entity": entity_id, "type": type_, "reason": reason}
            )
            if not report.dry_run:
                with self.engine.begin() as conn:
                    conn.execute(
                        update(t.entities)
                        .where(t.entities.c.id == entity_id)
                        .values(retired_run=report.run_id, retired_reason=reason)
                    )
                    run_actions.record_in(conn, report.run_id, action.kind, action.to_json())
                events.emit(
                    "knowledge.entity.retired",
                    entity_id=entity_id,
                    type=type_,
                    reason=reason,
                    run_id=report.run_id,
                )
            report.retired[reason] += 1
            report.retired_list.append(
                {"id": entity_id, "type": type_, "label": label, "reason": reason}
            )
            found.append(action)
        return found

    def _not_russian(self, view: View) -> list[str]:
        return [
            e
            for e in view.active()
            if view.entities[e]["type"] != SOURCE and not is_russian(view.label(e))
        ]

    def _rename(
        self, view: View, report: Report, step: str, entity_id: str, text: str, by: str
    ) -> Action:
        old = view.label(entity_id)
        action = Action(step, "rename", {"entity": entity_id, "lang": "ru", "text": text, "by": by})
        if not report.dry_run:
            # Переименование и его запись для отката — одна транзакция; событие — после коммита.
            with self.engine.begin() as conn:
                before = [
                    dict(r)
                    for r in conn.execute(
                        select(t.names)
                        .where(t.names.c.entity_id == entity_id)
                        .order_by(t.names.c.id)
                    ).mappings()
                ]
                renamed = self.entities.rename_in(conn, entity_id, "ru", text)
                run_actions.record_in(
                    conn,
                    report.run_id,
                    action.kind,
                    {
                        **action.to_json(),
                        "names_before": [_name_json(n) for n in before],
                    },
                )
            events.emit("knowledge.entity.renamed", **renamed)
        report.renamed[by] += 1
        report.renamed_list.append({"id": entity_id, "from": old, "to": text, "by": by})
        return action

    def _step_wikidata_labels(self, view: View, report: Report, **_: Any) -> list[Action]:
        if self.fetch is None:
            return []
        found = []
        for entity_id in self._not_russian(view):
            qid = view.entities[entity_id]["qid"]
            if not qid:
                continue
            try:
                record = fetch_entity(qid, self.fetch)
            except FETCH_ERRORS:
                continue
            ru = (record.labels.get("ru") or "").strip()
            type_ = view.entities[entity_id]["type"]
            if not ru or not is_russian(ru) or check_name(type_, ru) is not None:
                continue
            found.append(self._rename(view, report, "wikidata_labels", entity_id, ru, "wikidata"))
        return found

    def _step_translate(
        self, view: View, report: Report, *, translate, batch, limit, estimate, **_: Any
    ) -> list[Action]:
        todo = self._not_russian(view)
        if limit is not None:
            todo = todo[:limit]
        report.to_translate = len(todo)
        report.batches = math.ceil(len(todo) / batch) if todo else 0
        packs = [todo[i : i + batch] for i in range(0, len(todo), batch)]
        if estimate and packs and self.llm is not None:
            reply = self._ask(report, 1, packs[0], view)
            cost = self._run_cost(report.run_id)
            report.estimate_usd = round(cost * report.batches, 6) if reply is not None else None
            if reply is not None:
                self._check(report, 1, packs[0], view, reply)  # счёт причин; не записывается
            return []
        if translate != "model" or self.llm is None or report.dry_run:
            return []
        found = []
        for number, pack in enumerate(packs, start=1):
            reply = self._ask(report, number, pack, view)
            if reply is None:
                report.failed_batches += 1
                continue
            for entity_id, ru in self._check(report, number, pack, view, reply):
                found.append(self._rename(view, report, "translate", entity_id, ru, "model"))
        return found

    def _ask(self, report: Report, number: int, pack: list[str], view: View) -> list | None:
        items = [
            {"n": i, "type": view.entities[e]["type"], "label": view.label(e)}
            for i, e in enumerate(pack, start=1)
        ]
        assert self.llm is not None
        try:
            with context.scope(run_id=report.run_id):
                response = self.llm.post(
                    "structured",
                    json={
                        "role": "main",
                        "template": "ontology.translate_names",
                        "caller": "knowledge",
                        "operation": "translate_names",
                        "budget": "filling",
                        "json_schema": TRANSLATION_SCHEMA,
                        "data": {"items": json.dumps(items, ensure_ascii=False)},
                    },
                )
        except ServiceUnavailable:
            return None
        if response.status_code != 200:
            return None
        value = response.json().get("value") or {}
        translations = value.get("translations")
        return translations if isinstance(translations, list) else None

    def _check(
        self, report: Report, number: int, pack: list[str], view: View, reply: list
    ) -> list[tuple[str, str]]:
        """Проверка ответа по порядку спецификации; принятые (сущность, название)."""
        counts = Counter(p.get("n") for p in reply if isinstance(p, dict))
        accepted: list[tuple[str, str]] = []
        rejected = 0
        proposed: set[int] = set()
        for p in reply:
            n = p.get("n") if isinstance(p, dict) else None
            ru = p.get("ru") if isinstance(p, dict) else None
            if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= len(pack):
                reason = "unknown_item"
            else:
                proposed.add(n)
                type_ = view.entities[pack[n - 1]]["type"]
                if counts[n] > 1:
                    reason = "duplicate_item"
                elif not isinstance(ru, str) or not is_russian(ru):
                    reason = "not_russian"
                elif (bad := check_name(type_, ru)) is not None:
                    reason = f"invalid:{bad}"
                else:
                    accepted.append((pack[n - 1], ru.strip()))
                    continue
            report.untranslated[reason] += 1
            rejected += 1
        report.untranslated["missing"] += len(pack) - len(proposed)
        events.emit(
            "knowledge.migration.translated",
            run_id=report.run_id,
            batch=number,
            accepted=len(accepted),
            rejected=rejected,
        )
        return accepted

    def _run_cost(self, run_id: str) -> float:
        assert self.llm is not None
        try:
            response = self.llm.get("spend", params={"days": 3650, "group_by": "run_id"})
        except ServiceUnavailable:
            return 0.0
        if response.status_code != 200:
            return 0.0
        return round(
            sum(r.get("cost_usd") or 0 for r in response.json() if r.get("run_id") == run_id), 6
        )

    def _step_dedupe(self, view: View, report: Report, *, confirmed, **_: Any) -> list[Action]:
        confirmed = [(view.redirect.get(a, a), view.redirect.get(b, b)) for a, b in confirmed]
        open_, distinct = dedupe.duplicate_items(self.engine)
        persons = view.persons()
        counts = dedupe.link_counts(self.engine, [p.id for p in persons])
        result = dedupe.plan(persons, confirmed=confirmed, distinct=distinct, counts=counts)
        found = []
        for kept, removed, reason in result.merges:
            for other in removed:
                action = Action(
                    "dedupe", "merge", {"kept": kept, "removed": other, "reason": reason}
                )
                if not report.dry_run:
                    self.statements.merge_entities(kept, other, reason=reason, run_id=report.run_id)
                self._record(report, action)
                found.append(action)
                report.merged += 1
        queue = [(a, b, r) for a, b, r in result.review]
        queue += self._same_name_pairs(view)
        for a, b, reason in queue:
            pair = tuple(sorted((a, b)))
            if pair in open_ or pair in distinct:
                continue
            report.review += 1
            if report.dry_run:
                open_.add(pair)
            else:
                dedupe.propose(self.engine, a, b, reason, open_, run_id=report.run_id)
        return found

    @staticmethod
    def _same_name_pairs(view: View) -> list[tuple[str, str, str]]:
        groups: dict[tuple[str, str], set[str]] = defaultdict(set)
        for e in view.active():
            row = view.entities[e]
            if row["type"] in (PERSON, SOURCE):
                continue
            for n in row["names"]:
                if n["kind"] == "primary" and normalize(n["text"]):
                    groups[(row["type"], normalize(n["text"]))].add(e)
        pairs = {(a, b) for members in groups.values() for a, b in combinations(sorted(members), 2)}
        return [(a, b, SAME_NAME) for a, b in sorted(pairs)]

    # --- проверка ---

    def _verify(self, report: Report, base: integrity.Baseline, view: View) -> None:
        if report.dry_run:
            folded = self._predicted_folds(view)
            garbage = sum(
                1
                for s in base.statements.values()
                if _end(view, s["subject"]) in view.retired
                or (s["object"] and _end(view, s["object"]) in view.retired)
            )
            report.folded = folded
            report.statements.update(
                after=report.statements["before"] - folded,
                folded=folded,
                dropped_garbage=garbage,
                lost=0,
            )
            report.attributions["lost"] = 0
            report.a1["after"] = a1(view)
            return
        result = integrity.compare(base, self.engine)
        live = integrity.baseline(self.engine)
        report.folded = result["folded"]
        report.statements.update(
            after=len(live.statements),
            folded=result["folded"],
            dropped_garbage=result["dropped_garbage"],
            lost=len(result["lost"]),
        )
        report.attributions["lost"] = len(result["lost_attributions"])
        report.a1["after"] = a1(View.load(self.engine))

    def _predicted_folds(self, view: View) -> int:
        """Свёртки слияний плана: утверждения, чей ключ после перенаправления концов совпал
        с ключом другого (правило ``Statements.merge_entities``)."""
        if not view.redirect:
            return 0
        with self.engine.begin() as conn:
            rows = conn.execute(select(t.statements)).mappings().all()
        keys: Counter[tuple[str, str]] = Counter()
        touched: set[tuple[str, str]] = set()
        for r in rows:
            subject, obj = (
                _end(view, r["subject"]),
                _end(view, r["object"]) if r["object"] else None,
            )
            key = self.statements._key(subject, r["type"], obj, r["value"], r["qualifiers"])
            keys[(key, r["scope"])] += 1
            if subject != r["subject"] or obj != r["object"]:
                touched.add((key, r["scope"]))
        return sum(keys[k] - 1 for k in touched if keys[k] > 1)

    def _abort(self, report: Report) -> None:
        events.emit(
            "knowledge.migration.aborted",
            error_kind="integrity_lost",
            run_id=report.run_id,
            lost=report.statements["lost"],
            lost_attributions=report.attributions["lost"],
        )
        self.rollback(report.run_id)
        raise Aborted(report)

    # --- откат ---

    def rollback(self, run_id: str) -> dict[str, Any]:
        done = run_actions.actions(self.engine, run_id, reverse=True)
        with self.engine.begin() as conn:
            merges = conn.execute(
                select(t.merges.c.id, t.merges.c.moved)
                .where(t.merges.c.undone.is_(False))
                .order_by(t.merges.c.id.desc())
            ).all()
        mine = [m for m in merges if (m[1] or {}).get("run_id") == run_id]
        if not done and not mine and not run_actions.known(self.engine, run_id):
            raise UnknownRun(run_id)
        merges_undone = 0
        for merge_id, _moved in mine:
            self.statements.undo_merge(merge_id)
            merges_undone += 1
        restored = kept = 0
        externals: list[dict[str, Any]] = []
        for item in done:
            p, kind = item["payload"], item["kind"]
            if kind == "rename":
                kept += 0 if self._undo_rename(p) else 1
            elif kind == "retire":
                with self.engine.begin() as conn:
                    changed = conn.execute(
                        update(t.entities)
                        .where(
                            and_(t.entities.c.id == p["entity"], t.entities.c.retired_run == run_id)
                        )
                        .values(retired_run=None, retired_reason=None)
                    ).rowcount
                if changed:
                    restored += 1
                    events.emit("knowledge.entity.restored", entity_id=p["entity"], run_id=run_id)
            elif kind == "name_text":
                # Прежние текст и ключ; если текст с тех пор сменили — чужое изменение.
                with self.engine.begin() as conn:
                    changed = conn.execute(
                        update(t.names)
                        .where(and_(t.names.c.id == p["name_id"], t.names.c.text == p["text"]))
                        .values(text=p["old_text"], normalized=p["old_normalized"])
                    ).rowcount
                kept += 0 if changed else 1
            elif kind == "lang":
                with self.engine.begin() as conn:
                    conn.execute(
                        update(t.names)
                        .where(and_(t.names.c.id == p["name_id"], t.names.c.lang == p["lang"]))
                        .values(lang=p["old_lang"])
                    )
            elif kind == "external":
                externals.append(p)
        # Шаг QID из манифеста — общим правилом ``LifeDates``: QID, на который ссылается
        # проверенное утверждение или утверждение другого запуска, остаётся и идёт в ``kept``.
        kept += self._life().rollback_externals(run_id, externals)["kept"]
        self._close_review(run_id)
        summary = {
            "run_id": run_id,
            "actions": len(done),
            "merges_undone": merges_undone,
            "restored": restored,
            "kept": kept,
        }
        events.emit("knowledge.migration.rolled_back", **summary)
        return summary

    def _undo_rename(self, p: dict[str, Any]) -> bool:
        """Названия до переименования. Чужое не трогается, сущность тогда — в ``kept``:
        основное с тех пор сменили — откат пропускается; названия, добавленные после запуска
        (человеком или слиянием другого запуска), остаются. Удаляется только строка, которую
        вставил сам запуск."""
        entity_id = p["entity"]
        with self.engine.begin() as conn:
            rows = (
                conn.execute(select(t.names).where(t.names.c.entity_id == entity_id))
                .mappings()
                .all()
            )
            before = {n["id"]: n for n in p["names_before"]}
            ours = _own_name(p, rows, before)
            if ours is None or ours["kind"] != "primary":
                return False  # переименовали после запуска: чужое изменение
            if ours["id"] not in before:
                conn.execute(delete(t.names).where(t.names.c.id == ours["id"]))
            for n in before.values():
                conn.execute(
                    update(t.names)
                    .where(t.names.c.id == n["id"])
                    .values(
                        lang=n["lang"], text=n["text"], normalized=n["normalized"], kind=n["kind"]
                    )
                )
        later = [r for r in rows if r["id"] not in before and r["id"] != ours["id"]]
        return not later

    def _close_review(self, run_id: str) -> None:
        with self.engine.begin() as conn:
            rows = conn.execute(
                select(t.review_items.c.id, t.review_items.c.payload).where(
                    and_(t.review_items.c.kind == "duplicate", t.review_items.c.status == "open")
                )
            ).all()
            for item_id, payload in rows:
                if (payload or {}).get("run_id") == run_id:
                    conn.execute(
                        update(t.review_items)
                        .where(t.review_items.c.id == item_id)
                        .values(status="rolled_back")
                    )


def _end(view: View, entity_id: str | None) -> str | None:
    seen = set()
    while entity_id in view.redirect and entity_id not in seen:
        seen.add(entity_id)
        entity_id = view.redirect[entity_id]
    return entity_id


def _own_name(p: dict[str, Any], rows: list[Any], before: dict[int, Any]) -> dict[str, Any] | None:
    """Строка названия, которую сделал основной запуск: основная с его ключом и его текстом
    (``clean``). Строка не из ``names_before`` — вставлена запуском (её откат удаляет), иначе —
    повышена им из варианта. Если текст с тех пор сменили, даже на тот же ключ («Объем» →
    «Объём», регистр), строка уже чужая: ``None``, откат её не трогает."""
    key, text = normalize(p["text"]), clean(p["text"])
    primary = [
        dict(r)
        for r in rows
        if r["kind"] == "primary" and r["normalized"] == key and r["text"] == text
    ]
    primary.sort(key=lambda r: r["id"] in before)
    return primary[0] if primary else None


def _name_json(n: dict[str, Any]) -> dict[str, Any]:
    return {k: n[k] for k in ("id", "lang", "text", "normalized", "kind")}


def _no_fetch(url: str) -> dict[str, Any]:
    raise WikidataError("загрузка Wikidata не задана")


# --- CLI ------------------------------------------------------------------------------


def _failure(exc: Failed | Interrupted) -> str:
    """Строка stderr о прерванном запуске: ``run_id`` и, если база менялась, команда отката.
    Сухой прогон базу не меняет, и ``rollback`` его номера дал бы ``UnknownRun``."""
    if exc.dry_run:
        return f"сухой прогон {exc.run_id} прервался; база не менялась, откат не нужен"
    return (
        f"запуск {exc.run_id} прервался; база может быть в промежуточном состоянии,"
        f" откат: rollback {exc.run_id}"
    )


def _llm_client() -> ServiceClient:
    """Шлюз моделей из настроек сервиса знаний, как в ``knowledge.main``."""
    return ServiceClient("llm", os.environ["PHILOGRAPH_LLM_URL"], timeout=120)


def _service(fetch: Fetch | None, llm: ServiceClient | None) -> Migration:
    from philograph.knowledge import schema
    from philograph.knowledge.entities import Entities
    from philograph.knowledge.registry import OntologyRegistry
    from philograph.platform.db import make_engine

    engine = make_engine(os.environ["PHILOGRAPH_DATABASE_URL"], [schema.SCHEMA])
    schema.migrations.upgrade(engine)
    registry = OntologyRegistry(engine)
    registry.load_defaults()
    entities = Entities(engine, registry)
    statements = Statements(engine, registry, entities, lambda _: None)
    return Migration(statements, None, fetch, llm)


def main(
    argv: list[str] | None = None,
    *,
    fetch: Fetch | None = None,
    llm: ServiceClient | None = None,
    service: Callable[[Fetch | None, ServiceClient | None], Migration] = _service,
) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        prog="python -m philograph.knowledge.ontology_migrate",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name, help_ in (("plan", "сухой прогон"), ("run", "запуск миграции")):
        p = sub.add_parser(name, help=help_)
        p.add_argument("--manifest", type=Path, default=None, help="манифест QID (manifest_qids)")
        p.add_argument("--from-file", type=Path, default=None, help="записи Wikidata из файла")
        p.add_argument("--batch", type=int, default=DEFAULT_BATCH)
        p.add_argument("--limit", type=int, default=None, help="не больше N названий к переводу")
        if name == "plan":
            p.add_argument("--estimate", action="store_true", help="одна проба модели")
        else:
            p.add_argument("--translate", choices=("off", "model"), default="off")
    p = sub.add_parser("retire", help="снять сущности по решению оператора")
    p.add_argument("entity_ids", nargs="+", help="идентификаторы действующих сущностей")
    p.add_argument("--reason", required=True, choices=RETIRE_REASONS)
    p.add_argument("--dry-run", action="store_true", help="показать отчёт без записи")
    p = sub.add_parser("rollback", help="откатить запуск")
    p.add_argument("run_id")
    args = parser.parse_args(argv)

    manifest = None
    if args.command in ("plan", "run"):
        if args.batch < 1:
            print("--batch: не меньше 1", file=sys.stderr)
            return 2
        if args.limit is not None and args.limit < 0:
            print("--limit: не меньше 0", file=sys.stderr)
            return 2
        if args.manifest is not None:
            try:
                manifest = load_manifest(args.manifest)
                check_manifest(manifest)
            except (ManifestError, yaml.YAMLError, OSError) as exc:
                print(f"манифест {args.manifest}: {exc}", file=sys.stderr)
                return 2
        if args.from_file is not None:
            try:
                fetch = file_fetch(args.from_file)
            except (OSError, ValueError) as exc:
                print(f"файл записей: {exc}", file=sys.stderr)
                return 2
    fetch = fetch or partial(http_fetch, wait=time.sleep)
    wants_model = (args.command == "run" and args.translate == "model") or (
        args.command == "plan" and args.estimate
    )
    if wants_model and llm is None:
        llm = _llm_client()
    migration = service(fetch, llm if wants_model else None)
    if args.command == "retire":
        try:
            report = migration.retire(args.entity_ids, args.reason, dry_run=args.dry_run)
        except RetireError as exc:
            print(f"retire: {exc}", file=sys.stderr)
            return 2
        print(json.dumps(report.to_json(), ensure_ascii=False, indent=2))
        return 0
    if args.command == "rollback":
        try:
            summary = migration.rollback(args.run_id)
        except UnknownRun:
            print(f"rollback: запуск {args.run_id} не найден, ничего не изменено", file=sys.stderr)
            return 2
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0
    try:
        if args.command == "plan":
            report = migration.plan(
                manifest=copy.deepcopy(manifest),
                estimate=args.estimate,
                batch=args.batch,
                limit=args.limit,
            )
        else:
            report = migration.run(
                manifest=manifest, translate=args.translate, batch=args.batch, limit=args.limit
            )
    except Aborted as exc:
        print(json.dumps(exc.report.to_json(), ensure_ascii=False, indent=2))
        return 1
    except Failed as exc:
        cause = exc.__cause__
        print(f"{_failure(exc)} ({type(cause).__name__}: {cause})", file=sys.stderr)
        return 1
    except Interrupted as exc:
        print(f"{_failure(exc)} (KeyboardInterrupt)", file=sys.stderr)
        raise
    print(json.dumps(report.to_json(), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    # Журнал подключается только при запуске командой: stdout занят отчётом, события
    # идут в stderr. Вызов main() из тестов оставляет приёмник фикстуры как есть.
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    events.configure(sinks=[events.json_sink(sys.stderr)])
    sys.exit(main())
