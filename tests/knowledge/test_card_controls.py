"""C13 refine-card-controls: действия карточки приходят данными сервера.

Тесты написаны по дельте ``openspec/changes/refine-card-controls`` (MODIFIED
``entity-cards`` «Разделы карточки по типу»). Действия места — «На карте» и «Кто здесь жил»;
у остальных типов — рецепты графа. Журнал — ``knowledge.card.served`` этого ``request_id``.
"""

from __future__ import annotations

import itertools
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from philograph.knowledge.app import build_app
from philograph.knowledge.cards import Cards
from philograph.knowledge.statements import Attribution, Provenance

req = pytest.mark.req
EC = "entity-cards"
SERVED = "knowledge.card.served"
REQUEST_IDS = itertools.count(1)


def src(who: str = "s_a") -> list[Attribution]:
    return [Attribution("source", who)]


def imported() -> Provenance:
    return Provenance("imported")


@pytest.fixture
def svc(onto, events) -> SimpleNamespace:
    cards = Cards(onto.statements)
    client = TestClient(build_app(onto.statements, cards=cards))
    return SimpleNamespace(onto=onto, cards=cards, client=client, events=events)


def get(svc, entity_id: str) -> tuple[dict, str]:
    rid = f"rid-actions-{next(REQUEST_IDS)}"
    response = svc.client.get(f"/v1/entities/{entity_id}/card", headers={"X-Request-Id": rid})
    assert response.status_code == 200, response.text
    assert len(svc.events.where(SERVED, request_id=rid)) == 1
    return response.json(), rid


def codes(card: dict) -> list[str]:
    return [a["code"] for a in card["actions"]]


@req(EC, "Разделы карточки по типу", scenario="Действия места")
def test_place_actions_are_map_and_residents(svc):
    """У места нет «Полемики» и «Контекста»: только карта и жители."""
    st = svc.onto.statements
    amsterdam = svc.onto.thing("place", "Амстердам")
    locke = svc.onto.person("Джон Локк", "1632", "1704")
    spinoza = svc.onto.person("Бенедикт Спиноза", "1632", "1677")
    st.add(locke, "lived_in", obj=amsterdam, attributions=src(), provenance=imported())
    st.add(spinoza, "lived_in", obj=amsterdam, attributions=src(), provenance=imported())
    event = svc.onto.thing("event", "Издание трактата")
    st.add(event, "happened_in", obj=amsterdam, attributions=src(), provenance=imported())

    card, rid = get(svc, amsterdam)
    assert codes(card) == ["map", "residents"]
    assert card["actions"] == [
        {"code": "map", "title": "На карте", "kind": "graph", "target": None},
        {
            "code": "residents",
            "title": "Кто здесь жил",
            "kind": "section",
            "target": "residents",
        },
    ]
    assert "polemic" not in codes(card) and "context" not in codes(card)
    # Раздел, к которому ведёт действие, действительно не пуст.
    assert [s["code"] for s in card["sections"]] == ["residents", "events"]
    [served] = svc.events.where(SERVED, request_id=rid)
    assert served["type"] == "place"


@req(EC, "Разделы карточки по типу", scenario="Действия места")
def test_place_without_residents_has_only_map(svc):
    """«Кто здесь жил» без жителей не показывается: действие не ведёт в пустой раздел."""
    place = svc.onto.thing("place", "Пустое место")
    card, _ = get(svc, place)
    assert codes(card) == ["map"]


@req(EC, "Разделы карточки по типу", scenario="Действия идеи")
def test_idea_actions_are_graph_recipes(svc):
    """У понятия действия — прежние рецепты графа, по одному на рецепт, kind=graph."""
    concept = svc.onto.thing("concept", "Причинность")
    card, rid = get(svc, concept)
    assert codes(card) == [r["code"] for r in card["recipes"]]
    assert codes(card)
    assert all(a["kind"] == "graph" and a["target"] == a["code"] for a in card["actions"])
    [served] = svc.events.where(SERVED, request_id=rid)
    assert served["type"] == "concept"
