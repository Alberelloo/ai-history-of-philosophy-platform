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
    (``disputes``). Пересказ чужого мнения (``mentions``) в авторы не попадает. Стороны не
    сливаются: спорное остаётся спорным.
    """
    spec = statements.registry.relation(s["type"])
    visible = [a for a in s["attributions"] if not a["hidden"] and not hidden_by_region(a, closed)]
    authors = list(
        dict.fromkeys(attribution_label(statements, a) for a in visible if a["stance"] == "asserts")
    )
    disputed_by = list(
        dict.fromkeys(
            attribution_label(statements, a) for a in visible if a["stance"] == "disputes"
        )
    )
    subject = statements.entities.label(s["subject"])
    value = s.get("value")
    if s["object"]:
        other = statements.entities.label(s["object"])
    elif isinstance(value, dict):
        other = str(value.get("original", value))
    else:
        other = str(value)
    claim = f"{subject} — {spec['title']} — {other}"
    sources = [a["who"] for a in visible if a["who_kind"] == "source" and a["who"]]
    sources += [
        e["source_id"]
        for e in s["evidence"]
        if e["source_id"] and not e["lost"] and e["source_id"] not in closed
    ]
    return {
        "axis": axis,
        "label": label,
        "claim": claim,
        "statement_id": s["id"],
        "entity_id": s["subject"],
        "authors": authors,
        "disputed_by": disputed_by,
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
