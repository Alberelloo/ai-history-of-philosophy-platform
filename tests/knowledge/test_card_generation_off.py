"""C12 honor-generation-off-in-cards: сервер не отдаёт сгенерированное при generation=false.

Тесты написаны по дельте ``openspec/changes/honor-generation-off-in-cards`` (MODIFIED
``reader-settings`` «Связь настроек» и ``entity-cards`` «Описание моделью»). Карточка
запрашивается по HTTP; журнал — ``knowledge.card.served`` этого ``request_id``.
"""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from philograph.knowledge.app import build_app
from philograph.knowledge.cards import Cards
from philograph.knowledge.registry_data import ENTITY_TYPES
from philograph.knowledge.statements import Attribution, Provenance

req = pytest.mark.req
EC = "entity-cards"
RS = "reader-settings"
SERVED = "knowledge.card.served"
TYPES = [code for code, _, _ in ENTITY_TYPES if code != "source"]
REQUEST_IDS = itertools.count(1)


def src(who: str = "s_a") -> list[Attribution]:
    return [Attribution("source", who)]


def generated() -> Provenance:
    return Provenance("generated")


@pytest.fixture
def svc(onto, events) -> SimpleNamespace:
    cards = Cards(onto.statements)
    client = TestClient(build_app(onto.statements, cards=cards))
    return SimpleNamespace(onto=onto, cards=cards, client=client, events=events)


def get(svc, entity_id: str, **params) -> tuple[dict, str]:
    rid = f"rid-gen-{next(REQUEST_IDS)}"
    response = svc.client.get(
        f"/v1/entities/{entity_id}/card", params=params, headers={"X-Request-Id": rid}
    )
    assert response.status_code == 200, response.text
    [event] = svc.events.where(SERVED, request_id=rid)
    card = response.json()
    rows = [r for s in card["sections"] for r in s["rows"]]
    assert (event["sections"], event["rows"]) == (len(card["sections"]), len(rows))
    return card, rid


def generated_parts(value, path: str = "") -> list[str]:
    """Все места ответа, где стоит признак сгенерированного: ``generated=true`` или ``mark``."""
    found: list[str] = []
    if isinstance(value, dict):
        if value.get("generated") is True:
            found.append(f"{path}.generated")
        if value.get("mark") == "generated":
            found.append(f"{path}.mark")
        for key, item in value.items():
            found.extend(generated_parts(item, f"{path}.{key}"))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            found.extend(generated_parts(item, f"{path}[{i}]"))
    return found


@req(EC, "Описание моделью", scenario="Генерация выключена — без сгенерированного")
@req(RS, "Связь настроек", scenario="Карточка при выключенной генерации")
def test_generation_off_drops_generated_description_and_rows(svc):
    """Сохранённое сгенерированное описание и строки не приходят; проверенные остаются."""
    st = svc.onto.statements
    kant = svc.onto.person("Иммануил Кант", "1724", "1804")
    hume = svc.onto.person("Дэвид Юм", "1711", "1776")
    leibniz = svc.onto.person("Готфрид Лейбниц", "1646", "1716")
    st.add(kant, "influenced_by", obj=hume, attributions=src(), provenance=Provenance("imported"))
    st.add(kant, "influenced_by", obj=leibniz, provenance=generated())
    st.add(kant, "person_role", value="philosopher", provenance=generated())
    st.add(kant, "description", value="Сгенерированное описание.", provenance=generated())

    card, rid = get(svc, kant, generation="false")
    assert card["description"] is None
    assert card["description_pending"] is False
    assert generated_parts(card) == []
    assert "generated" not in card["legend"]
    # Проверенная строка осталась и учтена в легенде.
    rows = [r for s in card["sections"] for r in s["rows"]]
    assert [(r["label"], r["mark"]) for r in rows] == [("Дэвид Юм", "sourced")]
    assert card["legend"] == ["verified", "sourced"]  # годы жизни — проверенное утверждение
    # Годы из записи остаются, сгенерированная роль — нет.
    assert card["summary"]["roles"] == []
    assert card["summary"]["years"] == "1724–1804"
    assert card["summary"]["years_row"]["generated"] is False

    [event] = svc.events.where(SERVED, request_id=rid)
    assert event["generation"] is False
    assert event["rows"] == len(rows)


@req(EC, "Описание моделью", invariant="при generation=true сгенерированное остаётся видимым")
def test_generation_on_keeps_generated(svc):
    """Настройка не выключает показ сгенерированного сама по себе: контроль к предыдущему тесту."""
    st = svc.onto.statements
    kant = svc.onto.person("Иммануил Кант", "1724", "1804")
    leibniz = svc.onto.person("Готфрид Лейбниц", "1646", "1716")
    st.add(kant, "influenced_by", obj=leibniz, provenance=generated())
    st.add(kant, "description", value="Сгенерированное описание.", provenance=generated())

    card, rid = get(svc, kant)
    assert card["description"]["generated"] is True
    assert "generated" in card["legend"]
    [event] = svc.events.where(SERVED, request_id=rid)
    assert event["generation"] is True


@req(
    RS,
    "Связь настроек",
    invariant=(
        "при generation=false в ответе нет ни одного generated=true "
        "и ни одной строки mark=generated"
    ),
)
@req(EC, "Описание моделью", scenario="Генерация выключена — без сгенерированного")
@pytest.mark.parametrize("type_", TYPES)
def test_no_generated_field_or_row_in_any_type(svc, type_):
    """Инвариант API на всех типах карточки: сгенерированного нет ни в одном поле."""
    thing = svc.onto.thing(type_, "Объект проверки")
    svc.onto.statements.add(thing, "description", value="Текст модели.", provenance=generated())

    card, rid = get(svc, thing, generation="false")
    assert generated_parts(card) == []
    assert "generated" not in card["legend"]
    assert card["description"] is None
    [event] = svc.events.where(SERVED, request_id=rid)
    assert event["generation"] is False


@req(EC, "Пустые разделы", scenario="Мало данных")
def test_only_generated_card_becomes_honestly_empty(svc):
    """Если после отсечения не осталось ничего, карточка честно пустая, а не «с данными»."""
    concept = svc.onto.thing("concept", "Причинность")
    svc.onto.statements.add(concept, "description", value="Текст модели.", provenance=generated())

    card, rid = get(svc, concept, generation="false")
    assert (card["sections"], card["legend"], card["empty"]) == ([], [], True)
    [event] = svc.events.where(SERVED, request_id=rid)
    assert (event["sections"], event["rows"], event["empty"]) == (0, 0, True)
