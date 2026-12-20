"""Требования add-explicit-positions для карточек: блок «Разные трактовки» по данным."""

from __future__ import annotations

import pytest

from philograph.knowledge.cards import Cards
from philograph.knowledge.statements import Attribution, Provenance

req = pytest.mark.req
EC = "entity-cards"


@req(EC, "Разные трактовки в карточке")
def test_term_with_several_meanings_shows_positions(onto, events):
    plato = onto.person("Платон")
    locke = onto.person("Локк")
    hegel = onto.person("Гегель")
    idea = onto.thing("term", "идея")
    i1 = onto.thing("concept", "Платоновы идеи")
    i2 = onto.thing("concept", "явление цвета")
    i3 = onto.thing("concept", "род и вид")
    onto.statements.add(idea, "denotes", obj=i1, attributions=[Attribution("entity", plato)])
    onto.statements.add(idea, "denotes", obj=i2, attributions=[Attribution("entity", locke)])
    onto.statements.add(idea, "denotes", obj=i3, attributions=[Attribution("entity", hegel)])
    card = Cards(onto.statements).card(idea)
    assert len(card["positions"]) == 3
    assert {p["label"] for p in card["positions"]} == {
        "Платоновы идеи",
        "явление цвета",
        "род и вид",
    }
    assert {p["authors"][0] for p in card["positions"]} == {"Платон", "Локк", "Гегель"}
    assert events.one("knowledge.card.served")["positions"] == 3


@req(EC, "Разные трактовки в карточке")
def test_no_positions_when_single(onto, events):
    plato = onto.person("Платон")
    idea = onto.thing("term", "идея")
    i1 = onto.thing("concept", "Платоновы идеи")
    onto.statements.add(idea, "denotes", obj=i1, attributions=[Attribution("entity", plato)])
    card = Cards(onto.statements).card(idea)
    assert card["positions"] == []
    assert events.one("knowledge.card.served")["positions"] == 0


@req(EC, "Разные трактовки в карточке")
def test_disputed_position_keeps_sides(onto, events):
    spinoza = onto.person("Спиноза")
    voltaire = onto.person("Вольтер")
    ern = onto.person("Эрн")
    atheism = onto.thing("position", "атеизм")
    onto.statements.add(
        spinoza,
        "holds",
        obj=atheism,
        attributions=[
            Attribution("entity", voltaire),
            Attribution("entity", ern, stance="disputes"),
        ],
        provenance=Provenance("manual"),
    )
    # Вторая позиция — контраст, чтобы блок был (две позиции).
    theism = onto.thing("position", "теизм")
    onto.statements.add(
        atheism, "opposed_to", obj=theism, attributions=[Attribution("entity", voltaire)]
    )
    card = Cards(onto.statements).card(atheism)
    assert len(card["positions"]) == 2
    dispute = next(p for p in card["positions"] if p["axis"] == "dispute")
    assert dispute["authors"] == ["Вольтер"]
    assert dispute["disputed_by"] == ["Эрн"]
    assert dispute["consensus"] == "disputed"
    assert events.one("knowledge.card.served")["positions"] == 2


@req(EC, "Разные трактовки в карточке")
def test_concept_with_several_conceptions_shows_positions(onto, events):
    laches = onto.person("Лахес")
    courage = onto.thing("concept", "мужество")
    c1 = onto.thing("conception", "стойкость в строю")
    c2 = onto.thing("conception", "твёрдость души")
    onto.statements.add(
        c1, "conception_of", obj=courage, attributions=[Attribution("entity", laches)]
    )
    onto.statements.add(
        c2, "conception_of", obj=courage, attributions=[Attribution("entity", laches)]
    )
    card = Cards(onto.statements).card(courage)
    assert [p["axis"] for p in card["positions"]] == ["conception", "conception"]
    assert {p["label"] for p in card["positions"]} == {"стойкость в строю", "твёрдость души"}
    assert events.one("knowledge.card.served")["positions"] == 2


@req(EC, "Разные трактовки в карточке")
def test_person_with_criticizes_has_no_positions(onto, events):
    """Критика персоны — не «трактовка»: блок у персоны не появляется."""
    kant = onto.person("Кант")
    hume = onto.person("Юм")
    locke = onto.person("Локк")
    onto.statements.add(kant, "criticizes", obj=hume, attributions=[Attribution("entity", kant)])
    onto.statements.add(kant, "criticizes", obj=locke, attributions=[Attribution("entity", kant)])
    card = Cards(onto.statements).card(kant)
    assert card["positions"] == []
    assert events.one("knowledge.card.served")["positions"] == 0


@req(EC, "Разные трактовки в карточке")
def test_work_with_criticizes_has_no_positions(onto, events):
    """Критика трудом — не «трактовка»: блок у труда не появляется."""
    work = onto.thing("work", "Критика")
    pos1 = onto.thing("position", "тезис A")
    pos2 = onto.thing("position", "тезис B")
    onto.statements.add(work, "criticizes", obj=pos1, attributions=[Attribution("common")])
    onto.statements.add(work, "criticizes", obj=pos2, attributions=[Attribution("common")])
    card = Cards(onto.statements).card(work)
    assert card["positions"] == []
    assert events.one("knowledge.card.served")["positions"] == 0
