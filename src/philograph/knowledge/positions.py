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


def position_of(
    statements: Statements,
    s: dict[str, Any],
    axis: str,
    *,
    closed: frozenset[str] = frozenset(),
    label: str | None = None,
) -> dict[str, Any]:
    """Позиция из утверждения: авторы, оспаривающие, формулировка, статус, согласие, ссылки.

    ``authors`` — кто так считает (asserts/mentions), ``disputed_by`` — кто оспаривает
    (disputes). Стороны не сливаются: спорное остаётся спорным.
    """
    spec = statements.registry.relation(s["type"])
    visible = [a for a in s["attributions"] if not a["hidden"] and not hidden_by_region(a, closed)]
    authors = list(
        dict.fromkeys(
            attribution_label(statements, a) for a in visible if a["stance"] != "disputes"
        )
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


def conflicting(s: dict[str, Any]) -> bool:
    """Есть ли одновременно утверждающие и оспаривающие разные источники/авторы.

    Артефакт извлечения, когда один источник и asserts, и disputes, не считается разногласием
    (см. docs/research/ontology-evidence.md, раздел 2.2).
    """
    asserts = {
        (a["who_kind"], a["who"])
        for a in s["attributions"]
        if a["stance"] == "asserts" and not a["hidden"]
    }
    disputes = {
        (a["who_kind"], a["who"])
        for a in s["attributions"]
        if a["stance"] == "disputes" and not a["hidden"]
    }
    return bool((asserts - disputes) and (disputes - asserts))
