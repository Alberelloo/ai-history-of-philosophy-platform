"""Утверждения: связи и значения с атрибуцией, подтверждениями, согласием, статусом.

Ошибки целостности не допускаются в базу, предупреждения ставят утверждение в очередь
проверки (поле ``warnings``). Повтор того же утверждения не создаёт записи, а добавляет
атрибуции и подтверждения. Выведенное не хранится, а считается при запросе.
"""

from __future__ import annotations

import hashlib
import json
import math
import uuid
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

from sqlalchemy import Engine, and_, delete, func, or_, select, update
from sqlalchemy.exc import NoResultFound

from philograph.knowledge import quotes
from philograph.knowledge import schema as t
from philograph.knowledge.dates import FuzzyDate
from philograph.knowledge.entities import Entities
from philograph.knowledge.registry import OntologyRegistry, RegistryError
from philograph.platform import events
from philograph.platform.clock import Clock, SystemClock

events.define(
    "knowledge.entity.merge_proposed",
    "info",
    "Пара персон поставлена в очередь проверки дублей",
    required=("kept", "removed", "reason"),
)

Status = Literal["verified", "sourced", "generated", "rejected"]
STRENGTH = {"verified": 3, "sourced": 2, "generated": 1, "rejected": 0}
# Порядок показа строк по статусу (раздел карточки «Исторический контекст», связи контекста
# эпохи): проверенные, по источникам, сгенерированные; прочее — после.
STATUS_ORDER = {"verified": 0, "sourced": 1, "generated": 2}
INFLUENCE = "influenced_by"
# Типы, чьё основное значение копируется в ``entities.primary`` (ключ копии).
PRIMARY_TYPES = {"lifespan": "dates", "dating": "dates", "description": "description"}

events.define(
    "knowledge.statement.created",
    "info",
    "Записано утверждение",
    required=("statement_id", "type", "status"),
)
events.define(
    "knowledge.statement.merged", "info", "Повтор утверждения объединён", required=("statement_id",)
)
events.define(
    "knowledge.statement.refused",
    "warning",
    "Утверждение не записано: ошибка",
    required=("type", "reason"),
    # Код отказа — у проверок, которым он нужен (geo-timeline): geo_not_number,
    # geo_out_of_range, attribution_required. Прежние отказы его не пишут.
    optional=("code",),
)
events.define(
    "knowledge.statement.warning",
    "warning",
    "Предупреждение целостности, утверждение в очереди проверки",
    required=("statement_id", "warning"),
)
events.define(
    "knowledge.statement.status",
    "info",
    "Статус утверждения изменился",
    required=("statement_id", "old", "new", "reason"),
)
events.define(
    "knowledge.statement.rejected_repeat",
    "info",
    "Повтор отклонённого утверждения не показывается",
    required=("statement_id",),
)
events.define(
    "knowledge.run.rolled_back",
    "info",
    "Запуск наполнения откачен",
    required=("run_id", "statements", "attributions", "evidence"),
)
events.define(
    "knowledge.library.event",
    "info",
    "Онтология обработала событие библиотеки",
    required=("event_id", "kind", "lost", "moved", "rechecked"),
)


class StatementError(Exception):
    """Утверждение не записано. ``code`` — машинный код причины, если он есть."""

    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code


def _finite(x: float) -> bool:
    """Конечное число; целое, не помещающееся во float (``10**400``), — не число."""
    try:
        return math.isfinite(x)
    except OverflowError:
        return False


def normalize_geo(value: Any) -> dict[str, float]:
    """Координаты ``{lat, lon}``: конечные числа (не ``bool``) → пределы −90…90 и −180…180
    включительно на исходном значении → округление ``round(x, 2)``. Ключ утверждения
    считается по результату: 54.7104 и 54.71 — одно утверждение."""
    lat = value.get("lat") if isinstance(value, dict) else None
    lon = value.get("lon") if isinstance(value, dict) else None
    for x in (lat, lon):
        if isinstance(x, bool) or not isinstance(x, int | float) or not _finite(x):
            raise StatementError(
                "координаты должны быть конечными числами: широта и долгота", "geo_not_number"
            )
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise StatementError(
            "координаты вне пределов: широта −90…90, долгота −180…180", "geo_out_of_range"
        )
    return {"lat": round(float(lat), 2), "lon": round(float(lon), 2)}


# Нормализация значения по виду: значение приводится к хранимому виду до вычисления ключа.
NORMALIZE: dict[str, Callable[[Any], Any]] = {"geo": normalize_geo}


@dataclass
class Attribution:
    who_kind: Literal["entity", "source", "common"]
    who: str | None = None
    stance: Literal["asserts", "disputes", "mentions"] = "asserts"
    place: str | None = None


@dataclass
class Evidence:
    paragraph_id: str
    quote: str
    source_id: str | None = None
    supports: bool = True


@dataclass
class Provenance:
    method: Literal["manual", "extracted", "imported", "generated", "derived"]
    run_id: str | None = None
    model: str | None = None
    template: str | None = None
    actor: str | None = None
    extra: dict[str, Any] = field(default_factory=dict)


ParagraphText = Callable[[str], str | None]


def attributed_sources(s: dict[str, Any], who_kinds: tuple[str, ...] | None = None) -> set[str]:
    """Кому атрибутировано утверждение и чьи абзацы его подтверждают — одно правило для
    «в учебнике» (карточка, граф, карта, ассистент) и раздела справочника.

    В множестве — ``who`` нескрытых атрибуций и ``source_id`` непотерянных подтверждений.
    ``who_kinds`` ограничивает атрибуции видом: справочнику для перечня «известных онтологии
    учебников» нужны только атрибуции источникам (``("source",)``), иначе учебником
    считался бы и id персоны из атрибуции ``entity``. Без ограничения — как всегда было
    у ``Statements._attributed``: сравнивается с id учебника, а id сущностей и источников
    не пересекаются."""
    found = {
        a["who"]
        for a in s["attributions"]
        if a["who"] and not a["hidden"] and (who_kinds is None or a["who_kind"] in who_kinds)
    }
    found |= {e["source_id"] for e in s["evidence"] if e["source_id"] and not e["lost"]}
    return found


class Statements:
    def __init__(
        self,
        engine: Engine,
        registry: OntologyRegistry,
        entities: Entities,
        paragraph_text: ParagraphText,
        clock: Clock | None = None,
    ) -> None:
        self.engine = engine
        self.registry = registry
        self.entities = entities
        self.paragraph_text = paragraph_text
        self.clock = clock or SystemClock()

    # --- запись ---

    def find(
        self,
        subject: str,
        type_: str,
        *,
        obj: str | None = None,
        value: Any = None,
        qualifiers: dict[str, Any] | None = None,
        scope: str = "public",
    ) -> str | None:
        """Утверждение с тем же ключом (концы, тип, значение, уточнители) — в любом статусе.

        Импорт по манифесту проверяет им, есть ли строка, до записи: повторный запуск не
        добавляет ни утверждений, ни повторных атрибуций (``add`` слил бы и дописал их)."""
        subject = self.entities.resolve(subject)
        obj = self.entities.resolve(obj) if obj else None
        try:
            value = self._normalize(type_, value)
        except StatementError:
            return None  # недопустимое значение не может быть записано
        key = self._key(subject, type_, obj, value, qualifiers or {})
        with self.engine.begin() as conn:
            return conn.scalar(
                select(t.statements.c.id).where(
                    and_(t.statements.c.key == key, t.statements.c.scope == scope)
                )
            )

    def _key(
        self, subject: str, type_: str, obj: str | None, value: Any, qualifiers: dict[str, Any]
    ) -> str:
        spec = self.registry.relation(type_)
        ends = [subject, obj]
        if spec.get("symmetric") and obj is not None:
            ends = sorted(ends)  # симметричная связь хранится один раз
        payload = json.dumps(
            [ends, type_, value, qualifiers], sort_keys=True, ensure_ascii=False, default=str
        )
        return hashlib.sha256(payload.encode()).hexdigest()

    def _normalize(self, type_: str, value: Any) -> Any:
        """Значение в хранимом виде (координаты — округлённые); недопустимое —
        ``StatementError`` с кодом. Для прочих видов значение не меняется."""
        normalize = NORMALIZE.get(self.registry.relation(type_).get("value_kind") or "")
        return normalize(value) if normalize is not None and value is not None else value

    def _live(self, type_: str) -> dict[str, Any]:
        spec = self.registry.relation(type_)
        if spec.get("deprecated_by"):
            raise StatementError(f"тип {type_} устарел, используйте {spec['deprecated_by']}")
        return spec

    def _check_value(
        self, type_: str, value: Any, qualifiers: dict[str, Any], attributions: list[Attribution]
    ) -> None:
        """Проверки, которым не нужна сущность: значение, атрибуция, уточнители."""
        spec = self.registry.relation(type_)
        if spec.get("requires_attribution") and not attributions:
            raise StatementError(f"у {type_} обязательна атрибуция", "attribution_required")
        if spec.get("value_kind"):
            if value is None:
                raise StatementError(f"у {type_} должно быть значение")
            if type_ == "definition" and not attributions:
                raise StatementError("у определения обязательна атрибуция")
            allowed = spec.get("values") or []
            if spec["value_kind"] == "enum" and value not in allowed:
                raise StatementError(
                    f"значение {value!r} недопустимо для {type_}; допустимые: {', '.join(allowed)}"
                )
        self.registry.check_qualifiers(type_, qualifiers)

    def check_value(
        self,
        type_: str,
        value: Any = None,
        qualifiers: dict[str, Any] | None = None,
        attributions: list[Attribution] | None = None,
        *,
        emit: bool = False,
    ) -> Any:
        """Сухая проверка без сущности (обогащение до создания места): значение и уточнители
        так, как их проверит ``add``. Возвращает значение в хранимом виде; отказ —
        ``StatementError`` с ``code``, если он есть. Ничего не записывает; с ``emit=True``
        отказ пишет ``knowledge.statement.refused`` — то же одно событие, что у ``add``."""
        try:
            self._live(type_)
            value = self._normalize(type_, value)
            self._check_value(type_, value, qualifiers or {}, attributions or [])
        except (StatementError, RegistryError) as exc:
            if emit:
                raise self._refused(type_, exc) from exc
            raise StatementError(str(exc), getattr(exc, "code", None)) from exc
        return value

    @staticmethod
    def _refused(type_: str, exc: Exception) -> StatementError:
        """Отказ: событие ``knowledge.statement.refused`` (с ``code``, если есть) и ошибка
        с тем же кодом для повторного броска. Одно место для ``add`` и ``check_value``."""
        code = getattr(exc, "code", None)
        fields = {"code": code} if code else {}
        events.emit("knowledge.statement.refused", type=type_, reason=str(exc), **fields)
        return StatementError(str(exc), code)

    def _check(
        self,
        subject: str,
        type_: str,
        obj: str | None,
        value: Any,
        qualifiers: dict[str, Any],
        attributions: list[Attribution],
        evidence: list[Evidence],
    ) -> None:
        spec = self._live(type_)
        subject_type = self.entities.get(subject)["type"]
        if not self.registry.is_a(subject_type, spec["subject_types"]):
            raise StatementError(f"тип субъекта {subject_type} недопустим для {type_}")
        if not spec.get("value_kind"):
            if obj is None:
                raise StatementError(f"у {type_} должен быть объект")
            object_type = self.entities.get(obj)["type"]
            if not self.registry.is_a(object_type, spec["object_types"]):
                raise StatementError(f"тип объекта {object_type} недопустим для {type_}")
        self._check_value(type_, value, qualifiers, attributions)
        for ev in evidence:
            text = self.paragraph_text(ev.paragraph_id)
            if not quotes.found(ev.quote, text):
                raise StatementError(f"цитата не найдена в абзаце {ev.paragraph_id}")

    def add(
        self,
        subject: str,
        type_: str,
        *,
        obj: str | None = None,
        value: Any = None,
        qualifiers: dict[str, Any] | None = None,
        attributions: list[Attribution] | None = None,
        evidence: list[Evidence] | None = None,
        provenance: Provenance | None = None,
        scope: str = "public",
        rank: str = "normal",
        status: Status | None = None,
    ) -> str:
        qualifiers = qualifiers or {}
        attributions = attributions or []
        evidence = evidence or []
        provenance = provenance or Provenance("manual")
        subject = self.entities.resolve(subject)
        obj = self.entities.resolve(obj) if obj else None
        try:
            # Нормализация — до ключа и внутри той же проверки: на любой отказ одно событие.
            value = self._normalize(type_, value)
            self._check(subject, type_, obj, value, qualifiers, attributions, evidence)
        except (StatementError, RegistryError) as exc:
            raise self._refused(type_, exc) from exc
        key = self._key(subject, type_, obj, value, qualifiers)
        with self.engine.begin() as conn:
            existing = (
                conn.execute(
                    select(t.statements).where(
                        and_(t.statements.c.key == key, t.statements.c.scope == scope)
                    )
                )
                .mappings()
                .first()
            )
        if existing is not None:
            self._attach(existing["id"], attributions, evidence, provenance)
            if existing["status"] == "rejected":
                events.emit("knowledge.statement.rejected_repeat", statement_id=existing["id"])
            else:
                events.emit("knowledge.statement.merged", statement_id=existing["id"])
            return existing["id"]
        if status is None:
            status = (
                "verified"
                if provenance.method == "manual" and not evidence
                else "sourced"
                if evidence
                else "generated"
                if provenance.method == "generated"
                else "sourced"
            )
        if status == "sourced" and not evidence and provenance.method != "imported":
            raise StatementError("у утверждения «по источникам» должно быть подтверждение")
        statement_id = f"st_{uuid.uuid4().hex[:12]}"
        with self.engine.begin() as conn:
            conn.execute(
                t.statements.insert().values(
                    id=statement_id,
                    subject=subject,
                    type=type_,
                    object=obj,
                    value=value,
                    qualifiers=qualifiers,
                    key=key,
                    status=status,
                    consensus="unknown",
                    consensus_manual=False,
                    rank=rank,
                    scope=scope,
                    warnings=[],
                    provenance={**provenance.__dict__},
                )
            )
        self._attach(statement_id, attributions, evidence, provenance, new=True)
        self._journal(
            statement_id,
            provenance.actor or provenance.method,
            {"created": type_, "status": status},
        )
        events.emit(
            "knowledge.statement.created", statement_id=statement_id, type=type_, status=status
        )
        for warning in self._integrity(subject, type_, obj):
            self._warn(statement_id, warning)
        if self.registry.relation(type_).get("single") and any(
            other["id"] != statement_id and other["type"] == type_ and other["status"] != "rejected"
            for other in self._raw(subject, side="subject")
        ):
            self._warn(statement_id, "second_value")  # одно значение: какое верно — решит человек
        self._update_primary(subject, type_)
        return statement_id

    def check_proposal(self, subject: str, type_: str, obj: str) -> str | None:
        """Причина отказа от предложенной моделью связи или None, если её можно показать.

        Предложение проходит те же проверки, что и запись, а также проверки целостности;
        совпадающее с отклонённым или уже сохранённым не показывается.
        """
        subject, obj = self.entities.resolve(subject), self.entities.resolve(obj)
        if subject == obj:
            return "self_link"
        try:
            self._check(subject, type_, obj, None, {}, [], [])
        except (StatementError, RegistryError):
            return "invalid"
        warnings = self._integrity(subject, type_, obj)
        if warnings:
            return f"integrity:{warnings[0]}"
        key = self._key(subject, type_, obj, None, {})
        with self.engine.begin() as conn:
            status = conn.scalar(select(t.statements.c.status).where(t.statements.c.key == key))
        if status == "rejected":
            return "rejected_before"
        if status is not None:
            return "exists"
        return None

    def _attach(
        self,
        statement_id: str,
        attributions: list[Attribution],
        evidence: list[Evidence],
        provenance: Provenance,
        new: bool = False,
    ) -> None:
        with self.engine.begin() as conn:
            # Перекрывающиеся окна извлечения приносят тот же факт повторно: одинаковые
            # подтверждение и атрибуция не пишутся второй раз.
            known_attr = {
                (row.who_kind, row.who, row.stance, row.place)
                for row in conn.execute(
                    select(
                        t.attributions.c.who_kind,
                        t.attributions.c.who,
                        t.attributions.c.stance,
                        t.attributions.c.place,
                    ).where(t.attributions.c.statement_id == statement_id)
                )
            }
            known_ev = {
                (row.paragraph_id, row.quote)
                for row in conn.execute(
                    select(t.evidence.c.paragraph_id, t.evidence.c.quote).where(
                        t.evidence.c.statement_id == statement_id
                    )
                )
            }
            for a in attributions:
                key = (a.who_kind, a.who, a.stance, a.place)
                if key in known_attr:
                    continue
                known_attr.add(key)
                conn.execute(
                    t.attributions.insert().values(
                        statement_id=statement_id,
                        who_kind=a.who_kind,
                        who=a.who,
                        stance=a.stance,
                        place=a.place,
                        run_id=provenance.run_id,
                        hidden=False,
                    )
                )
            for ev in evidence:
                key = (ev.paragraph_id, ev.quote)
                if key in known_ev:
                    continue
                known_ev.add(key)
                conn.execute(
                    t.evidence.insert().values(
                        statement_id=statement_id,
                        paragraph_id=ev.paragraph_id,
                        source_id=ev.source_id,
                        quote=ev.quote,
                        supports=ev.supports,
                        lost=False,
                        run_id=provenance.run_id,
                    )
                )
        self._recompute_consensus(statement_id)
        if evidence and not new:
            self._promote(statement_id, "найдено подтверждение")

    def _promote(self, statement_id: str, reason: str) -> None:
        current = self.get(statement_id)
        if current["status"] == "generated":
            self._set_status(statement_id, "sourced", reason)

    def _set_status(
        self, statement_id: str, new: Status, reason: str, actor: str = "system"
    ) -> None:
        old = self.get(statement_id)["status"]
        if old == new:
            return
        with self.engine.begin() as conn:
            conn.execute(
                update(t.statements).where(t.statements.c.id == statement_id).values(status=new)
            )
        self._journal(statement_id, actor, {"status": [old, new], "reason": reason})
        events.emit(
            "knowledge.statement.status", statement_id=statement_id, old=old, new=new, reason=reason
        )
        s = self.get(statement_id)
        self._update_primary(s["subject"], s["type"])  # отклонённое — уже не действующее

    def _journal(self, statement_id: str, actor: str, change: dict[str, Any]) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                t.journal.insert().values(
                    statement_id=statement_id, time=self.clock.now(), actor=actor, change=change
                )
            )

    def _warn(self, statement_id: str, warning: str) -> None:
        current = self.get(statement_id)
        if warning in current["warnings"]:
            return
        with self.engine.begin() as conn:
            conn.execute(
                update(t.statements)
                .where(t.statements.c.id == statement_id)
                .values(warnings=[*current["warnings"], warning])
            )
        events.emit("knowledge.statement.warning", statement_id=statement_id, warning=warning)

    # --- целостность ---

    def _date(self, entity_id: str, key: str) -> FuzzyDate | None:
        raw = self.entities.get(entity_id)["primary"].get(key)
        return FuzzyDate.from_json(raw) if raw else None

    def _integrity(self, subject: str, type_: str, obj: str | None) -> list[str]:
        warnings = []
        if obj is None:
            return warnings
        if type_ in self.registry.relation_subtypes(INFLUENCE):
            life = self._date(subject, "dates")
            available = self._date(obj, "dates")
            if life and available and life.before(available):
                warnings.append("influence_against_time")
        if type_ == "studied_with":
            a, b = self._date(subject, "dates"), self._date(obj, "dates")
            if a and b and (a.before(b) or b.before(a)):
                warnings.append("lives_do_not_overlap")
        if type_ == "source_material":
            event, material = self._date(subject, "dates"), self._date(obj, "dates")
            if event and material and event.before(material):
                warnings.append("source_after_event")
        if type_ == "author":
            work, life = self._date(subject, "dates"), self._date(obj, "dates")
            if work and life and (work.before(life) or life.before(work)):
                warnings.append("work_outside_life")
        return warnings

    def _update_primary(self, entity_id: str, type_: str) -> None:
        """Копия основного значения у сущности: годы жизни, датировка, описание.

        Основное — предпочтённое, иначе первое записанное из действующих (не отклонённых и не
        «устаревших»); пересчитывается при записи, смене ранга и смене статуса."""
        key = PRIMARY_TYPES.get(type_)
        if key is None:
            return
        rows = [
            s
            for s in self._raw(entity_id, side="subject")
            if s["type"] == type_ and s["status"] != "rejected" and s["rank"] != "deprecated"
        ]
        # Действующих не осталось — копии основного значения больше нет.
        current = self.entities.get(entity_id)["primary"].get(key)
        best = sorted(rows, key=lambda s: s["rank"] != "preferred")[0]["value"] if rows else None
        if best != current:
            self.entities.set_primary(entity_id, key, best)

    # --- согласие, ранг, решения ---

    def _recompute_consensus(self, statement_id: str) -> None:
        current = self.get(statement_id)
        if current["consensus_manual"]:
            return
        visible = [a for a in current["attributions"] if not a["hidden"]]
        asserts = {(a["who_kind"], a["who"]) for a in visible if a["stance"] == "asserts"}
        disputes = {(a["who_kind"], a["who"]) for a in visible if a["stance"] == "disputes"}
        if disputes and asserts:
            consensus = "prevailing" if len(asserts) >= 3 * len(disputes) else "disputed"
        elif disputes:
            consensus = "marginal"
        elif len(asserts) >= 3:
            consensus = "accepted"
        elif asserts:
            consensus = "prevailing"
        else:
            consensus = "unknown"
        with self.engine.begin() as conn:
            conn.execute(
                update(t.statements)
                .where(t.statements.c.id == statement_id)
                .values(consensus=consensus)
            )

    def set_consensus(self, statement_id: str, consensus: str, actor: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                update(t.statements)
                .where(t.statements.c.id == statement_id)
                .values(consensus=consensus, consensus_manual=True)
            )
        self._journal(statement_id, actor, {"consensus": consensus})

    def set_rank(self, statement_id: str, rank: str, actor: str) -> None:
        with self.engine.begin() as conn:
            conn.execute(
                update(t.statements).where(t.statements.c.id == statement_id).values(rank=rank)
            )
        self._journal(statement_id, actor, {"rank": rank})
        s = self.get(statement_id)
        self._update_primary(s["subject"], s["type"])

    def confirm(self, statement_id: str, actor: str) -> None:
        self._set_status(statement_id, "verified", "подтвердил человек", actor)

    def reject(self, statement_id: str, actor: str) -> None:
        self._set_status(statement_id, "rejected", "отклонил человек", actor)

    # --- слияние сущностей ---

    def merge_entities(
        self, kept: str, removed: str, reason: str = "merge:review", run_id: str | None = None
    ) -> int:
        """Слияние с перенаправлением и пересчётом утверждений: ключи концов, свёртка повторов
        (атрибуции и подтверждения переходят на оставшееся, строка повтора — в архив слияния),
        петли, основные значения. Отменяется ``undo_merge`` целиком."""
        kept, removed = self.entities.resolve(kept), self.entities.resolve(removed)
        merge_id = self.entities.merge(kept, removed, emit=False)
        with self.engine.begin() as conn:
            moved = conn.scalar(select(t.merges.c.moved).where(t.merges.c.id == merge_id))
        ids = list(dict.fromkeys([*moved["subject"], *moved["object"]]))
        keys: dict[str, str] = {}
        folded: list[dict[str, Any]] = []
        loops: list[str] = []
        attributions = len(moved.get("attributions_who", []))
        for sid in ids:
            with self.engine.begin() as conn:
                row = dict(
                    conn.execute(select(t.statements).where(t.statements.c.id == sid))
                    .mappings()
                    .one()
                )
            if row["object"] is not None and row["subject"] == row["object"]:
                loops.append(sid)
            key = self._key(
                row["subject"], row["type"], row["object"], row["value"], row["qualifiers"]
            )
            if key == row["key"]:
                continue
            with self.engine.begin() as conn:
                survivor = conn.scalar(
                    select(t.statements.c.id).where(
                        and_(
                            t.statements.c.key == key,
                            t.statements.c.scope == row["scope"],
                            t.statements.c.id != sid,
                        )
                    )
                )
            if survivor is not None and row["status"] == "verified":
                # Проверенное человеком не сворачивается в непроверенное: повтор уходит в него,
                # проверенное сохраняет идентификатор и статус и берёт пересчитанный ключ.
                with self.engine.begin() as conn:
                    other = dict(
                        conn.execute(select(t.statements).where(t.statements.c.id == survivor))
                        .mappings()
                        .one()
                    )
                if other["status"] != "verified":
                    fold = self._fold(other, sid)
                    attributions += len(fold["attributions"])
                    folded.append(fold)
                    survivor = None
            if survivor is None:
                keys[sid] = row["key"]
                with self.engine.begin() as conn:
                    conn.execute(
                        update(t.statements).where(t.statements.c.id == sid).values(key=key)
                    )
                continue
            fold = self._fold(row, survivor)
            attributions += len(fold["attributions"])
            folded.append(fold)
        for sid in moved.get("attributions_who", []):
            with self.engine.begin() as conn:
                owner = conn.scalar(
                    select(t.attributions.c.statement_id).where(t.attributions.c.id == sid)
                )
            if owner is not None:
                self._recompute_consensus(owner)
        moved = {
            **moved,
            "keys": keys,
            "folded": folded,
            "loops": loops,
            "reason": reason,
            "run_id": run_id,
        }
        with self.engine.begin() as conn:
            conn.execute(update(t.merges).where(t.merges.c.id == merge_id).values(moved=moved))
        self._refresh_primary(kept)
        events.emit(
            "knowledge.entity.merged",
            kept=kept,
            removed=removed,
            reason=reason,
            statements=len(ids) - len(folded),
            attributions=attributions,
            folded=len(folded),
            loops=len(loops),
        )
        return merge_id

    def _refresh_primary(self, entity_id: str) -> None:
        """Копии основных значений после переноса утверждений. «Годы жизни» и «датировка»
        пишут один ключ ``dates``: пересчитывается тот тип, что есть у сущности."""
        types = {s["type"] for s in self._raw(entity_id, side="subject")}
        dated = [ty for ty in ("lifespan", "dating") if ty in types] or ["lifespan"]
        for type_ in [*dated[:1], "description"]:
            self._update_primary(entity_id, type_)

    def _fold(self, row: dict[str, Any], survivor: str) -> dict[str, Any]:
        """Повтор сворачивается в ``survivor``: его атрибуции (кроме точных повторов) и
        подтверждения переходят туда, строка повтора и пропущенные атрибуции — в архив."""
        sid = row["id"]
        with self.engine.begin() as conn:
            have = {
                (a.who_kind, a.who, a.stance)
                for a in conn.execute(
                    select(t.attributions).where(t.attributions.c.statement_id == survivor)
                )
            }
            attrs = [
                dict(a)
                for a in conn.execute(
                    select(t.attributions).where(t.attributions.c.statement_id == sid)
                ).mappings()
            ]
            moved_attrs, skipped = [], []
            for a in attrs:
                triple = (a["who_kind"], a["who"], a["stance"])
                if triple in have:
                    skipped.append(a)
                else:
                    have.add(triple)
                    moved_attrs.append(a["id"])
            if moved_attrs:
                conn.execute(
                    update(t.attributions)
                    .where(t.attributions.c.id.in_(moved_attrs))
                    .values(statement_id=survivor)
                )
            if skipped:
                conn.execute(
                    delete(t.attributions).where(
                        t.attributions.c.id.in_([a["id"] for a in skipped])
                    )
                )
            evidence = list(
                conn.scalars(select(t.evidence.c.id).where(t.evidence.c.statement_id == sid))
            )
            if evidence:
                conn.execute(
                    update(t.evidence)
                    .where(t.evidence.c.id.in_(evidence))
                    .values(statement_id=survivor)
                )
            conn.execute(delete(t.statements).where(t.statements.c.id == sid))
        self._recompute_consensus(survivor)
        self._journal(survivor, "system", {"folded": sid, "reason": "свёрнуто при слиянии"})
        return {
            "id": sid,
            "into": survivor,
            "row": row,
            "attributions": moved_attrs,
            "skipped": skipped,
            "evidence": evidence,
        }

    def undo_merge(self, merge_id: int) -> dict[str, int]:
        """Отмена слияния: свёрнутые утверждения возвращаются с прежними идентификаторами,
        атрибуциями и подтверждениями; ключи, названия, внешние id, портреты — как были."""
        with self.engine.begin() as conn:
            m = conn.execute(select(t.merges).where(t.merges.c.id == merge_id)).mappings().one()
        moved = m["moved"]
        folded = moved.get("folded") or []
        # Ключи — до возврата свёрнутых: проверенное, принявшее ключ свёрнутого, освобождает его;
        # свёрнутое, чей ключ пересчитан в этом же слиянии, возвращается с прежним ключом.
        keys = moved.get("keys") or {}
        for sid, key in keys.items():
            with self.engine.begin() as conn:
                conn.execute(update(t.statements).where(t.statements.c.id == sid).values(key=key))
        survivors = []
        for fold in reversed(folded):
            with self.engine.begin() as conn:
                row = {**fold["row"], "key": keys.get(fold["id"], fold["row"]["key"])}
                conn.execute(t.statements.insert().values(**row))
                if fold["attributions"]:
                    conn.execute(
                        update(t.attributions)
                        .where(t.attributions.c.id.in_(fold["attributions"]))
                        .values(statement_id=fold["id"])
                    )
                for a in fold["skipped"]:
                    conn.execute(t.attributions.insert().values(**a))
                if fold["evidence"]:
                    conn.execute(
                        update(t.evidence)
                        .where(t.evidence.c.id.in_(fold["evidence"]))
                        .values(statement_id=fold["id"])
                    )
            survivors.append(fold["into"])
        self.entities.undo_merge(merge_id, emit=False)
        touched = set(survivors)
        for aid in moved.get("attributions_who", []):
            with self.engine.begin() as conn:
                owner = conn.scalar(
                    select(t.attributions.c.statement_id).where(t.attributions.c.id == aid)
                )
            if owner is not None:
                touched.add(owner)
        for sid in sorted(touched):
            with self.engine.begin() as conn:
                exists = conn.scalar(select(t.statements.c.id).where(t.statements.c.id == sid))
            if exists:
                self._recompute_consensus(sid)
        for entity in (m["kept"], m["removed"]):
            self._refresh_primary(entity)
        events.emit(
            "knowledge.entity.merge_undone",
            kept=m["kept"],
            removed=m["removed"],
            restored=len(folded),
        )
        return {"restored": len(folded)}

    def folded_into(self, statement_id: str) -> str | None:
        """Куда свёрнуто утверждение при слиянии (по действующим слияниям), или ``None``."""
        with self.engine.begin() as conn:
            rows = conn.execute(
                select(t.merges.c.moved).where(t.merges.c.undone.is_(False))
            ).scalars()
            for moved in rows:
                for fold in moved.get("folded") or []:
                    if fold["id"] == statement_id:
                        return fold["into"]
        return None

    # --- чтение ---

    def get(self, statement_id: str) -> dict[str, Any]:
        """Утверждение по идентификатору; свёрнутое при слиянии отдаёт то, в которое свёрнуто."""
        seen: set[str] = set()
        while True:
            with self.engine.begin() as conn:
                row = (
                    conn.execute(select(t.statements).where(t.statements.c.id == statement_id))
                    .mappings()
                    .one_or_none()
                )
            if row is not None:
                break
            seen.add(statement_id)
            into = self.folded_into(statement_id)
            if into is None or into in seen:
                raise NoResultFound(f"утверждение {statement_id} не найдено")
            statement_id = into
        with self.engine.begin() as conn:
            attrs = (
                conn.execute(
                    select(t.attributions).where(t.attributions.c.statement_id == statement_id)
                )
                .mappings()
                .all()
            )
            evs = (
                conn.execute(select(t.evidence).where(t.evidence.c.statement_id == statement_id))
                .mappings()
                .all()
            )
        return {
            **dict(row),
            "attributions": [dict(a) for a in attrs],
            "evidence": [dict(e) for e in evs],
        }

    def journal(self, statement_id: str) -> list[dict[str, Any]]:
        with self.engine.begin() as conn:
            return [
                dict(r)
                for r in conn.execute(
                    select(t.journal)
                    .where(t.journal.c.statement_id == statement_id)
                    .order_by(t.journal.c.id)
                ).mappings()
            ]

    def _raw(self, entity_id: str, side: str = "both") -> list[dict[str, Any]]:
        cond = {
            "subject": t.statements.c.subject == entity_id,
            "object": t.statements.c.object == entity_id,
            "both": or_(t.statements.c.subject == entity_id, t.statements.c.object == entity_id),
        }[side]
        # Порядок записи — по первой записи журнала (``add`` пишет её при создании); от него
        # зависит «первое записанное» основное значение, поэтому порядок задаётся явно.
        # Подзапрос коррелированный — по индексу journal.statement_id, без агрегата журнала.
        first = (
            select(func.min(t.journal.c.id))
            .where(t.journal.c.statement_id == t.statements.c.id)
            .scalar_subquery()
        )
        query = (
            select(t.statements.c.id)
            .where(cond)
            .order_by(func.coalesce(first, 2**31 - 1), t.statements.c.id)
        )
        with self.engine.begin() as conn:
            ids = list(conn.scalars(query))
        return [self.get(i) for i in ids]

    def about(
        self,
        entity_id: str,
        *,
        families: list[str] | None = None,
        types: list[str] | None = None,
        statuses: list[str] | None = None,
        attributed_to: str | None = None,
        scopes: tuple[str, ...] = ("public",),
        include_deprecated: bool = False,
        derived: bool = True,
    ) -> list[dict[str, Any]]:
        """Утверждения о сущности с обеих сторон связи; отклонённые и отвергнутые скрыты."""
        entity_id = self.entities.resolve(entity_id)
        allowed_types: set[str] | None = None
        if types:
            allowed_types = set().union(*(self.registry.relation_subtypes(x) for x in types))
        if families:
            fam = self.registry.relations_in(families)
            allowed_types = fam if allowed_types is None else allowed_types & fam
        result = []
        with self.engine.begin() as conn:
            retired = t.retired_ids(conn)
        for s in self._raw(entity_id):
            if s["scope"] not in scopes or s["status"] == "rejected":
                continue
            if s["subject"] in retired or (s["object"] and s["object"] in retired):
                continue  # конец снят миграцией: утверждение хранится, но не показывается
            own = s["attributions"]
            s = {
                **s,
                "attributions": [
                    a for a in own if not (a["who_kind"] == "entity" and a["who"] in retired)
                ],
            }
            if own and not s["attributions"]:
                continue  # единственный автор — снятая сущность
            if s["object"] is not None and s["object"] == s["subject"]:
                continue  # петля после слияния: хранится, не показывается
            if s["rank"] == "deprecated" and not include_deprecated:
                continue
            if allowed_types is not None and s["type"] not in allowed_types:
                continue
            if statuses and s["status"] not in statuses:
                continue
            if attributed_to and not self._attributed(s, attributed_to):
                continue
            if s["attributions"] and all(a["hidden"] for a in s["attributions"]):
                continue  # основано только на снятом источнике
            result.append(
                {**s, "derived": False, "direction": "out" if s["subject"] == entity_id else "in"}
            )
        if derived and (allowed_types is None or INFLUENCE in allowed_types):
            result.extend(self._derived_influences(entity_id, scopes))
        return result

    @staticmethod
    def _attributed(s: dict[str, Any], source_id: str) -> bool:
        return source_id in attributed_sources(s)

    def _derived_influences(self, person: str, scopes: tuple[str, ...]) -> list[dict[str, Any]]:
        """Участник идейного события испытал влияние его исходного материала."""
        derived = []
        for p in self._raw(person, side="subject"):
            if p["type"] != "participated" or p["status"] == "rejected" or p["scope"] not in scopes:
                continue
            for m in self._raw(p["object"], side="subject"):
                if m["type"] != "source_material" or m["status"] == "rejected":
                    continue
                weakest = min((p["status"], m["status"]), key=STRENGTH.__getitem__)
                derived.append(
                    {
                        "id": f"derived:{p['id']}:{m['id']}",
                        "subject": person,
                        "type": INFLUENCE,
                        "object": m["object"],
                        "status": weakest,
                        "derived": True,
                        "direction": "out",
                        "attributions": [],
                        "evidence": [],
                        "qualifiers": {},
                        "rank": "normal",
                        "consensus": "unknown",
                        "premises": [p["id"], m["id"]],
                    }
                )
        return derived

    def contemporaries(self, a: str, b: str) -> bool | None:
        da, db = self._date(a, "dates"), self._date(b, "dates")
        if not da or not db:
            return None
        if da.before(db) or db.before(da):
            return False
        # Современники наверняка, если периоды пересекаются при любых уточнениях дат.
        if da.latest_start <= db.earliest_end and db.latest_start <= da.earliest_end:
            return True
        return None

    # --- обход по рецепту ---

    def traverse(
        self,
        recipe_code: str,
        start: list[str],
        *,
        depth: int | None = None,
        max_nodes: int = 60,
        scopes: tuple[str, ...] = ("public",),
        attributed_to: str | None = None,
    ) -> dict[str, Any]:
        recipe = self.registry.recipe(recipe_code)
        depth = min(depth or recipe["depth"], recipe["depth"])
        start = [self.entities.resolve(s) for s in start]
        for s in start:
            entity_type = self.entities.get(s)["type"]
            if not self.registry.is_a(entity_type, recipe["start_types"]):
                raise RegistryError(f"рецепт {recipe_code} не подходит типу {entity_type}")
        nodes: dict[str, int] = {s: 0 for s in start}
        edges: dict[str, dict[str, Any]] = {}
        queue = deque(start)
        truncated = False
        while queue:
            current = queue.popleft()
            if nodes[current] >= depth:
                continue
            found = self.about(
                current, families=recipe["families"], scopes=scopes, attributed_to=attributed_to
            )
            # При пределе узлов остаются самые значимые: сначала проверенное и по источникам.
            for s in sorted(found, key=lambda s: -STRENGTH[s["status"]]):
                outward = s["direction"] == "out"
                if (
                    recipe["direction"] == "backward"
                    and not outward
                    and not self.registry.relation(s["type"]).get("symmetric")
                ):
                    continue
                if (
                    recipe["direction"] == "forward"
                    and outward
                    and not self.registry.relation(s["type"]).get("symmetric")
                ):
                    continue
                other = s["object"] if s["subject"] == current else s["subject"]
                if other is None:
                    continue
                edges.setdefault(s["id"], s)
                if other not in nodes:
                    if len(nodes) >= max_nodes:
                        truncated = True
                        continue
                    nodes[other] = nodes[current] + 1
                    queue.append(other)
        ordered = list(nodes)
        if recipe.get("order") == "time":

            def start_year(entity_id: str) -> float:
                d = self._date(entity_id, "dates")
                return d.earliest_start if d else float("inf")

            ordered.sort(key=start_year)
        return {
            "nodes": [{"id": n, "depth": nodes[n]} for n in ordered],
            "edges": list(edges.values()),
            "truncated": truncated,
        }

    # --- снятие импортированного и откат запуска ---

    def remove_imported(self, entity_id: str, who: str, *, dry_run: bool = False) -> dict[str, int]:
        """Удаляет импортированные утверждения сущности, единственная атрибуция которых — ``who``
        (``wikidata:<QID>``). Проверенное человеком не удаляется: если такое утверждение есть,
        база не меняется, а его число возвращается в ``kept``. Основные значения
        пересчитываются по оставшимся утверждениям. ``dry_run`` только считает."""
        entity_id = self.entities.resolve(entity_id)
        s, a = t.statements, t.attributions
        with self.engine.begin() as conn:
            rows = {
                row["id"]: row
                for row in conn.execute(
                    select(s.c.id, s.c.status, s.c.provenance)
                    .join(a, a.c.statement_id == s.c.id)
                    .where(and_(s.c.subject == entity_id, a.c.who == who))
                )
                .mappings()
                .all()
            }
            counts = {
                sid: conn.scalar(select(func.count()).select_from(a).where(a.c.statement_id == sid))
                for sid in rows
            }
        verified = {row["id"] for row in rows.values() if row["status"] == "verified"}
        if verified:
            return {"statements": 0, "kept": len(verified)}
        ids = sorted(
            {
                row["id"]
                for row in rows.values()
                if counts[row["id"]] == 1 and (row["provenance"] or {}).get("method") == "imported"
            }
        )
        if not ids:
            return {"statements": 0, "kept": 0}
        if not dry_run:
            with self.engine.begin() as conn:
                conn.execute(delete(a).where(a.c.statement_id.in_(ids)))
                conn.execute(delete(t.evidence).where(t.evidence.c.statement_id.in_(ids)))
                conn.execute(delete(s).where(s.c.id.in_(ids)))
            self._refresh_primary(entity_id)
        return {"statements": len(ids), "kept": 0}

    def rollback_run(self, run_id: str) -> dict[str, int]:
        """Убирает всё, что добавил запуск, кроме проверенного человеком."""
        # Проверенное утверждение остаётся вместе со своими атрибуциями и подтверждениями.
        verified = select(t.statements.c.id).where(t.statements.c.status == "verified")
        with self.engine.begin() as conn:
            attrs = conn.execute(
                delete(t.attributions).where(
                    t.attributions.c.run_id == run_id,
                    t.attributions.c.statement_id.not_in(verified),
                )
            ).rowcount
            evs = conn.execute(
                delete(t.evidence).where(
                    t.evidence.c.run_id == run_id, t.evidence.c.statement_id.not_in(verified)
                )
            ).rowcount
            candidates = (
                conn.execute(select(t.statements).where(t.statements.c.status != "verified"))
                .mappings()
                .all()
            )
        removed = 0
        touched: set[str] = set()
        for s in candidates:
            if s["provenance"].get("run_id") != run_id:
                continue
            full = self.get(s["id"])
            if not full["attributions"] and not full["evidence"]:
                with self.engine.begin() as conn:
                    conn.execute(delete(t.statements).where(t.statements.c.id == s["id"]))
                removed += 1
                if s["type"] in PRIMARY_TYPES:
                    touched.add(s["subject"])
        for entity_id in sorted(touched):  # копии основных значений — по оставшимся
            self._refresh_primary(entity_id)
        events.emit(
            "knowledge.run.rolled_back",
            run_id=run_id,
            statements=removed,
            attributions=attrs,
            evidence=evs,
        )
        return {"statements": removed, "attributions": attrs, "evidence": evs}

    def handle_library_event(self, kind: str, payload: dict[str, Any]) -> dict[str, int]:
        event_id = payload["event_id"]
        with self.engine.begin() as conn:
            if conn.scalar(
                select(t.processed.c.event_id).where(t.processed.c.event_id == event_id)
            ):
                return {"lost": 0, "moved": 0, "rechecked": 0}
        counts = {"lost": 0, "moved": 0, "rechecked": 0}
        if kind == "source.published":
            for old, new in (payload.get("redirected") or {}).items():
                with self.engine.begin() as conn:
                    counts["moved"] += conn.execute(
                        update(t.evidence)
                        .where(t.evidence.c.paragraph_id == old)
                        .values(paragraph_id=new)
                    ).rowcount
            for pid in payload.get("removed", []):
                counts["lost"] += self._lose_evidence(pid, "абзац удалён")
            for pid in payload.get("changed", []):
                counts["rechecked"] += 1
                text = self.paragraph_text(pid)
                with self.engine.begin() as conn:
                    rows = (
                        conn.execute(
                            select(t.evidence).where(
                                and_(t.evidence.c.paragraph_id == pid, t.evidence.c.lost.is_(False))
                            )
                        )
                        .mappings()
                        .all()
                    )
                for ev in rows:
                    if not quotes.found(ev["quote"], text):
                        counts["lost"] += self._lose_evidence(
                            pid, "цитата не найдена", only=ev["id"]
                        )
            self._set_source_hidden(payload["source_id"], False)
        elif kind in ("source.unpublished", "source.deleted"):
            self._set_source_hidden(payload["source_id"], True)
        with self.engine.begin() as conn:
            conn.execute(t.processed.insert().values(event_id=event_id))
        events.emit("knowledge.library.event", event_id=event_id, kind=kind, **counts)
        return counts

    def _lose_evidence(self, paragraph_id: str, reason: str, only: int | None = None) -> int:
        cond = and_(t.evidence.c.paragraph_id == paragraph_id, t.evidence.c.lost.is_(False))
        if only is not None:
            cond = and_(cond, t.evidence.c.id == only)
        with self.engine.begin() as conn:
            affected = list(conn.scalars(select(t.evidence.c.statement_id).where(cond)))
            conn.execute(update(t.evidence).where(cond).values(lost=True))
        for statement_id in set(affected):
            s = self.get(statement_id)
            if not [e for e in s["evidence"] if not e["lost"]] and s["status"] == "sourced":
                self._set_status(statement_id, "generated", reason)
            self._warn(statement_id, "evidence_lost")
        return len(affected)

    def _set_source_hidden(self, source_id: str, hidden: bool) -> None:
        with self.engine.begin() as conn:
            ids = list(
                conn.scalars(
                    select(t.attributions.c.statement_id).where(t.attributions.c.who == source_id)
                )
            )
            conn.execute(
                update(t.attributions)
                .where(t.attributions.c.who == source_id)
                .values(hidden=hidden)
            )
        for statement_id in set(ids):
            self._recompute_consensus(statement_id)
