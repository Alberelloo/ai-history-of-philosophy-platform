"""Позиции онтологии: различимые трактовки как данные (add-explicit-positions).

Одна функция строит позицию из утверждения; сбор по осям делают ``AssistantKnowledge`` (по
сущностям вопроса) и ``Cards`` (по одной сущности карточки) поверх уже полученных утверждений —
новых запросов к базе нет. Мультиисточник (несколько атрибуций одной связи) — не отдельная
позиция: это «одна позиция, много свидетелей», авторы остаются списком.
"""

from __future__ import annotations

from typing import Any

from philograph.knowledge.graph import attribution_label, hidden_by_region
from philograph.knowledge.statements import Statements

# Оси: термин → несколько идей; понятие → несколько концепций; спор; контраст/полемика.
# Код оси ``conception`` отвечает связи ``conception_of`` (ось для показа, тип связи для поиска).
DENOTES = "denotes"
CONCEPTION = "conception"
CONCEPTION_OF = "conception_of"
DISPUTE = "dispute"
CONTRAST = "contrast"

# Карточка показывает блок «Разные трактовки» только для этих типов (spec entity-cards).
POSITION_TYPES = ("term", "concept", "doctrine", "problem", "position", "argument", "conception")
# Концы оси contrast — идеи: критика персоны/группы/труда — не «трактовка».
IDEA_TYPES = ("concept", "doctrine", "problem", "position", "argument", "conception")
# Предел позиций в одном ответе/карточке: компактный, релевантный блок, без шума.
MAX_POSITIONS = 8


def _source_author(statements: Statements, source_id: str) -> str | None:
    """Философ — автор источника через «издание → труд → автор»; нет — ``None``.

    Работает и когда внешний идентификатор ведёт прямо на труд (без сущности-источника).
    """
    entity = statements.entities.by_external("library", source_id)
    if not entity:
        return None
    entity_type = statements.entities.get(entity)["type"]
    if entity_type == "work":
        return _work_author(statements, entity)
    for edition in statements.about(entity, types=["edition_of"], derived=False):
        if edition["type"] == "edition_of" and edition["direction"] == "out":
            author = _work_author(statements, edition["object"])
            if author:
                return author
    return None


def _work_author(statements: Statements, work_id: str) -> str | None:
    for authored in statements.about(work_id, types=["author"], derived=False):
        if authored["type"] == "author" and authored["direction"] == "out":
            return statements.entities.label(authored["object"])
    return None


def _display_who(statements: Statements, a: dict[str, Any]) -> str:
    """Имя для показа: философ-автор источника (если известен), иначе подпись атрибуции."""
    if a["who_kind"] == "source" and a["who"]:
        author = _source_author(statements, a["who"])
        if author:
            return author
    return attribution_label(statements, a)


def position_of(
    statements: Statements,
    s: dict[str, Any],
    axis: str,
    *,
    closed: frozenset[str] = frozenset(),
    label: str | None = None,
) -> dict[str, Any]:
    """Позиция из утверждения: авторы, оспаривающие, формулировка, статус, согласие, ссылки.

    ``authors`` — кто так считает (только stance ``asserts``); ``disputed_by`` — кто оспаривает
    (``disputes``). Для источника ``authors`` несёт философа-автора (если известен), а сам
    источник — в ``sources`` названием только тогда, когда автор известен (без дубля названия).
    Пересказ чужого мнения (``mentions``) в авторы не попадает. Стороны не сливаются.
    """
    spec = statements.registry.relation(s["type"])
    visible = [a for a in s["attributions"] if not a["hidden"] and not hidden_by_region(a, closed)]
    authors: list[str] = []
    disputed_by: list[str] = []
    sources: list[str] = []
    for a in visible:
        who = _display_who(statements, a)
        author = (
            _source_author(statements, a["who"]) if a["who_kind"] == "source" and a["who"] else None
        )
        if a["stance"] == "asserts":
            authors.append(who)
        elif a["stance"] == "disputes":
            disputed_by.append(who)
        if author:
            sources.append(attribution_label(statements, a))
    subject = statements.entities.label(s["subject"])
    value = s.get("value")
    if s["object"]:
        other = statements.entities.label(s["object"])
    elif isinstance(value, dict):
        other = str(value.get("original", value))
    else:
        other = str(value)
    claim = f"{subject} — {spec['title']} — {other}"
    return {
        "axis": axis,
        "label": label,
        "claim": claim,
        "statement_id": s["id"],
        "entity_id": s["subject"],
        "authors": list(dict.fromkeys(authors)),
        "disputed_by": list(dict.fromkeys(disputed_by)),
        "sources": list(dict.fromkeys(sources)),
        "status": s["status"],
        "consensus": s["consensus"],
        "evidence": [
            {"paragraph_id": e["paragraph_id"], "source_id": e["source_id"]}
            for e in s["evidence"]
            if not e["lost"] and e["source_id"] not in closed
        ],
    }


def conflicting(s: dict[str, Any], *, closed: frozenset[str] = frozenset()) -> bool:
    """Есть ли одновременно утверждающие и оспаривающие разные источники/авторы.

    Атрибуции закрытых для региона источников не учитываются так же, как в ``position_of``.
    Артефакт извлечения, когда один источник и asserts, и disputes, не считается разногласием
    (см. docs/research/ontology-evidence.md, раздел 2.2).
    """
    visible = [a for a in s["attributions"] if not a["hidden"] and not hidden_by_region(a, closed)]
    asserts = {(a["who_kind"], a["who"]) for a in visible if a["stance"] == "asserts"}
    disputes = {(a["who_kind"], a["who"]) for a in visible if a["stance"] == "disputes"}
    return bool((asserts - disputes) and (disputes - asserts))
