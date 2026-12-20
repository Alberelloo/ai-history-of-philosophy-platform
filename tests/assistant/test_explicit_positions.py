"""Требования add-explicit-positions: явный показ позиций ассистентом.

Стенд ассистента (настоящие библиотека, поиск и сервис LLM) дополнен настоящим сервисом
знаний: позиции собираются из онтологии, модель отвечает по сценарию, fallback строится кодом.
"""

from __future__ import annotations

import re

import pytest

from philograph.assistant.ontology import KnowledgeHttp, Ontology
from philograph.knowledge import schema as knowledge_schema
from philograph.knowledge.app import build_app as knowledge_app
from philograph.knowledge.app import library_paragraphs
from philograph.knowledge.assist import AssistantKnowledge
from philograph.knowledge.entities import Entities
from philograph.knowledge.mentions import Mentions
from philograph.knowledge.positions import MAX_POSITIONS
from philograph.knowledge.registry import OntologyRegistry
from philograph.knowledge.statements import Attribution, Evidence, Provenance, Statements
from philograph.platform.client import ServiceClient, ServiceUnavailable

from ..helpers import asgi_transport

req = pytest.mark.req
AG = "answer-grounding"
OR = "ontology-retrieval"


@pytest.fixture
def pb(bot, engine_for, clock):
    """Стенд позиций: термин «идея» с тремя значениями и спорное «Спиноза — атеист»."""
    rig = bot.rig
    library = rig.indexer.library.client
    engine = engine_for(knowledge_schema.migrations)
    registry = OntologyRegistry(engine, clock)
    registry.load_defaults()
    entities = Entities(engine, registry)
    statements = Statements(engine, registry, entities, library_paragraphs(library), clock)
    ids: dict[str, str] = {}

    def person(key, name):
        ids[key] = entities.create("person", [("ru", name, "primary")])

    def concept(key, name):
        ids[key] = entities.create("concept", [("ru", name, "primary")])

    person("plato", "Платон")
    person("locke", "Локк")
    person("hegel", "Гегель")
    person("voltaire", "Вольтер")
    person("ern", "Эрн")
    person("spinoza", "Спиноза")
    concept("idea_plato", "Платоновы идеи")
    concept("idea_locke", "явление цвета")
    concept("idea_hegel", "род и вид")
    ids["atheism"] = entities.create("position", [("ru", "атеизм", "primary")])
    ids["idea"] = entities.create("term", [("ru", "идея", "primary")])
    textbook = rig.ids["ru"]

    def para(needle: str) -> str:
        return rig.paragraph("ru", needle)

    # Термин «идея» → три идеи с разными авторами и подтверждающими абзацами.
    statements.add(
        ids["idea"],
        "denotes",
        obj=ids["idea_plato"],
        attributions=[Attribution("entity", ids["plato"])],
        evidence=[
            Evidence(para("tabula rasa"), "tabula rasa восходит к Аристотелю", source_id=textbook)
        ],
        provenance=Provenance("extracted"),
    )
    statements.add(
        ids["idea"],
        "denotes",
        obj=ids["idea_locke"],
        attributions=[Attribution("entity", ids["locke"])],
        evidence=[
            Evidence(para("чистой доской"), "Локк сравнивал ум с чистой доской", source_id=textbook)
        ],
        provenance=Provenance("extracted"),
    )
    statements.add(
        ids["idea"],
        "denotes",
        obj=ids["idea_hegel"],
        attributions=[Attribution("entity", ids["hegel"])],
        evidence=[Evidence(para("Кант отвечает Юму"), "Кант отвечает Юму", source_id=textbook)],
        provenance=Provenance("extracted"),
    )
    # Спорное утверждение: разные стороны, без подтверждающего абзаца (manual).
    statements.add(
        ids["spinoza"],
        "holds",
        obj=ids["atheism"],
        attributions=[
            Attribution("entity", ids["voltaire"]),
            Attribution("entity", ids["ern"], stance="disputes"),
        ],
        provenance=Provenance("manual"),
    )
    mentions = Mentions(statements, library)
    knowledge = ServiceClient(
        "knowledge",
        "http://knowledge",
        transport=asgi_transport(
            knowledge_app(statements, assistant=AssistantKnowledge(statements, mentions))
        ),
    )
    bot.assistant.ontology = Ontology(KnowledgeHttp(knowledge))

    def prompt() -> str:
        return bot.model.requests[-1].messages[-1].content

    def block(name: str) -> str:
        match = re.search(rf'<data name="{name}">\n(.*?)\n</data>', prompt(), re.S)
        return match.group(1) if match else ""

    def number(needle: str) -> int:
        return int(re.search(rf"\[(\d+)\] [^\n]*{re.escape(needle)}", prompt()).group(1))

    return type(
        "PB",
        (),
        {
            "bot": bot,
            "ids": ids,
            "statements": statements,
            "entities": entities,
            "block": staticmethod(block),
            "number": staticmethod(number),
            "prompt": staticmethod(prompt),
            "knowledge": AssistantKnowledge(statements, mentions),
        },
    )


def fragments(items):
    return [i for i in items if i["type"] == "fragment"]


def positions_event(items):
    return [i for i in items if i["type"] == "positions"]


@req(OR, "Позиции из онтологии")
def test_term_with_several_meanings_becomes_positions(pb, events):
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["идея"]})
    pb.bot.ask(question="как разные авторы понимают идею?")
    assert events.one("knowledge.assistant.context")["positions"] == 3
    block = pb.block("positions")
    assert "Платоновы идеи" in block and "явление цвета" in block and "род и вид" in block


@req(OR, "Позиции из онтологии")
def test_disputed_statement_keeps_sides(pb, events):
    # Только «Спиноза» в именах: спор показывается по субъекту, без требования разрешить «атеизм».
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["Спиноза"]})
    pb.bot.ask(question="Спиноза был атеистом?")
    assert events.one("knowledge.assistant.context")["positions"] >= 1
    block = pb.block("positions")
    assert "так считает: Вольтер" in block
    assert "оспаривают: Эрн" in block
    assert "согласие: disputed" in block


@req(OR, "Позиции из онтологии")
def test_concept_with_several_conceptions_becomes_positions(pb, events):
    courage = pb.entities.create("concept", [("ru", "мужество", "primary")])
    c1 = pb.entities.create("conception", [("ru", "стойкость в строю", "primary")])
    c2 = pb.entities.create("conception", [("ru", "твёрдость души", "primary")])
    laches = pb.ids["spinoza"]  # любая персона как атрибуция
    pb.statements.add(
        c1, "conception_of", obj=courage, attributions=[Attribution("entity", laches)]
    )
    pb.statements.add(
        c2, "conception_of", obj=courage, attributions=[Attribution("entity", laches)]
    )
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["мужество"]})
    pb.bot.ask(question="как понимают мужество?")
    assert events.one("knowledge.assistant.context")["positions"] == 2
    block = pb.block("positions")
    assert "стойкость в строю" in block and "твёрдость души" in block


@req(AG, "Явный показ позиций")
def test_model_not_separating_gets_fallback(pb, events):
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["идея"]})
    items = pb.bot.ask(question="как разные авторы понимают идею?")
    fallback = positions_event(items)
    assert len(fallback) == 1 and fallback[0]["covered"] is False
    positions = fallback[0]["positions"]
    assert len(positions) == 3
    assert {p["label"] for p in positions} == {"Платоновы идеи", "явление цвета", "род и вид"}
    assert all(p["authors"] for p in positions)
    assert events.one("assistant.positions.fallback")["positions"] == 3


@req(AG, "Явный показ позиций")
def test_model_separating_positions_no_fallback(pb, events):
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["идея"]})
    pb.bot.model.answers.append(
        lambda prompt: (
            f"Платон понимал идею как образец [{pb.number('Платоновы идеи')}], "
            f"а Локк — как явление цвета [{pb.number('явление цвета')}]."
        )
    )
    items = pb.bot.ask(question="как разные авторы понимают идею?")
    assert positions_event(items) == []
    assert events.one("assistant.positions.covered")["cited"] >= 2


@req(AG, "Явный показ позиций")
def test_single_position_no_block_no_fabrication(pb, events):
    # Вопрос о понятии с одной позицией (атеизм — не спорное здесь, спор только о Спинозе).
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["атеизм"]})
    items = pb.bot.ask(question="какие есть трактовки атеизма?")
    assert positions_event(items) == []
    assert not events.of("assistant.positions.fallback")
    assert not events.of("assistant.positions.covered")


@req(AG, "Атрибуция не смешивается")
def test_each_position_has_own_authors(pb, events):
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["идея"]})
    items = pb.bot.ask(question="как разные авторы понимают идею?")
    positions = positions_event(items)[0]["positions"]
    by_label = {p["label"]: p["authors"] for p in positions}
    assert by_label["Платоновы идеи"] == ["Платон"]
    assert by_label["явление цвета"] == ["Локк"]
    assert by_label["род и вид"] == ["Гегель"]


@req(AG, "Явный показ позиций")
def test_done_event_reports_positions_offered_and_fallback(pb, events):
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["идея"]})
    items = pb.bot.ask(question="как разные авторы понимают идею?")
    done = next(i for i in items if i["type"] == "done")
    assert done["positions_offered"] == 3
    assert done["positions_covered"] is False  # модель по умолчанию не покрыла 2+ позиции


@req(AG, "Явный показ позиций")
def test_done_event_reports_covered_when_model_separates(pb, events):
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["идея"]})
    pb.bot.model.answers.append(
        lambda prompt: (
            f"Платон понимал идею как образец [{pb.number('Платоновы идеи')}], "
            f"а Локк — как явление цвета [{pb.number('явление цвета')}]."
        )
    )
    items = pb.bot.ask(question="как разные авторы понимают идею?")
    done = next(i for i in items if i["type"] == "done")
    assert done["positions_offered"] == 3
    assert done["positions_covered"] is True


@req(AG, "Явный показ позиций")
def test_positions_survive_context_timeout(pb, events):
    """Быстрый путь: полный контекст знаний не ответил, а позиции уже получены."""
    fast = pb.knowledge.positions(
        text="как понимают идею?", names=["идея"], paragraphs=[], closed=frozenset()
    )
    assert fast["positions"]

    class PartialKnowledge:
        def positions(self, **body):
            return fast

        def context(self, **body):
            raise ServiceUnavailable("knowledge", "таймаут")

    ctx = Ontology(PartialKnowledge()).prepare(
        text="как понимают идею?", names=["идея"], paragraphs=[], recipe=None, textbook=None
    )
    assert ctx is not None and len(ctx.positions) == 3
    assert ctx.paragraphs  # абзацы опоры доехали
    assert events.one("assistant.ontology.partial")["positions"] == 3


@req(AG, "Явный показ позиций")
def test_position_without_evidence_not_shown(pb, events):
    """Позиция без подтверждающего абзаца не выдаётся как подтверждённая."""
    data = pb.knowledge.positions(
        text="Спиноза был атеистом?", names=["Спиноза", "атеизм"], paragraphs=[], closed=frozenset()
    )
    assert data["positions"] == []  # спорное «Спиноза — атеист» без абзаца отсечено


@req(AG, "Явный показ позиций")
def test_person_criticizes_is_not_a_position(pb, events):
    """Критика персоны/идеи персоной — не «трактовка» (шум q004 не воспроизводится)."""
    kant = pb.entities.create("person", [("ru", "Кант", "primary")])
    hume = pb.entities.create("person", [("ru", "Юм", "primary")])
    idea = pb.entities.create("concept", [("ru", "трансцендентальное", "primary")])
    pb.statements.add(kant, "criticizes", obj=hume, attributions=[Attribution("entity", kant)])
    pb.statements.add(kant, "criticizes", obj=idea, attributions=[Attribution("entity", kant)])
    data = pb.knowledge.positions(text="Кант", names=["Кант"], paragraphs=[], closed=frozenset())
    assert data["positions"] == []


@req(AG, "Явный показ позиций")
def test_contrast_between_ideas_is_a_position(pb, events):
    """Противопоставление двух идей — трактовка (полный контекст, без фильтра опоры)."""
    rationalism = pb.entities.create("doctrine", [("ru", "рационализм", "primary")])
    empiricism = pb.entities.create("doctrine", [("ru", "эмпиризм", "primary")])
    pb.statements.add(
        rationalism, "opposed_to", obj=empiricism, attributions=[Attribution("common")]
    )
    data = pb.knowledge.context(
        text="чем отличается рационализм от эмпиризма",
        names=["рационализм", "эмпиризм"],
        paragraphs=[],
        steps=["context"],
    )
    assert any(p["axis"] == "contrast" for p in data["positions"])


@req(AG, "Явный показ позиций")
def test_contrast_not_included_for_non_comparative(pb, events):
    """Без явного сравнения ось contrast не включается (не тащит случайные контрасты)."""
    rationalism = pb.entities.create("doctrine", [("ru", "рационализм", "primary")])
    empiricism = pb.entities.create("doctrine", [("ru", "эмпиризм", "primary")])
    pb.statements.add(
        rationalism, "opposed_to", obj=empiricism, attributions=[Attribution("common")]
    )
    data = pb.knowledge.context(
        text="что такое рационализм", names=["рационализм"], paragraphs=[], steps=["context"]
    )
    assert not any(p["axis"] == "contrast" for p in data["positions"])


@req(AG, "Явный показ позиций")
def test_positions_volume_capped(pb, events):
    """Много контрастов в сравнительном вопросе — блок компактный, не больше MAX_POSITIONS."""
    notion = pb.entities.create("concept", [("ru", "знание", "primary")])
    for i in range(20):
        other = pb.entities.create("concept", [("ru", f"понятие {i}", "primary")])
        pb.statements.add(notion, "opposed_to", obj=other, attributions=[Attribution("common")])
    data = pb.knowledge.context(
        text="сравни знание с другими понятиями", names=["знание"], paragraphs=[], steps=["context"]
    )
    assert len(data["positions"]) == MAX_POSITIONS


@req(OR, "Позиции из онтологии")
def test_source_attribution_names_author_philosopher(pb, events):
    """Атрибуция источника показывает философа-автора и название источника."""
    src = pb.entities.source_entity("s_shopen", "Мир как воля и представление")
    work = pb.entities.create("work", [("ru", "Мир как воля и представление", "primary")])
    shopen = pb.entities.create("person", [("ru", "Шопенгауэр", "primary")])
    pb.statements.add(src, "edition_of", obj=work, attributions=[Attribution("common")])
    pb.statements.add(work, "author", obj=shopen, attributions=[Attribution("common")])
    term = pb.entities.create("term", [("ru", "воля", "primary")])
    idea = pb.entities.create("concept", [("ru", "воля к жизни", "primary")])
    pb.statements.add(term, "denotes", obj=idea, attributions=[Attribution("source", "s_shopen")])
    data = pb.knowledge.context(text="воля", names=["воля"], paragraphs=[], steps=["context"])
    [position] = data["positions"]
    assert position["authors"] == ["Шопенгауэр"]
    assert position["sources"] == ["Мир как воля и представление"]


@req(AG, "Явный показ позиций")
def test_single_disputed_position_shown(pb, events):
    """Спорное «Спиноза — атеист» с опорой: разногласие показывается даже одной позицией."""
    textbook = pb.bot.rig.ids["ru"]
    para = pb.bot.rig.paragraph("ru", "Кант отвечает Юму")
    pb.statements.add(
        pb.ids["spinoza"],
        "holds",
        obj=pb.ids["atheism"],
        evidence=[Evidence(para, "Кант отвечает Юму", source_id=textbook)],
        provenance=Provenance("extracted"),
    )
    pb.bot.model.routes.append({"type": "knowledge", "confidence": 0.9, "names": ["Спиноза"]})
    items = pb.bot.ask(question="Спиноза был атеистом?")
    positions = positions_event(items)
    assert len(positions) == 1 and positions[0]["covered"] is False
    [position] = positions[0]["positions"]
    assert position["axis"] == "dispute"
    assert position["authors"] == ["Вольтер"]
    assert position["disputed_by"] == ["Эрн"]
    assert position["evidence"]


@req(OR, "Позиции из онтологии")
def test_dispute_not_pulled_for_unrelated_concept(pb, events):
    """Вопрос о понятии не тянет спор со-упомянутой персоны о чужом тезисе."""
    kant = pb.entities.create("person", [("ru", "Кант", "primary")])
    truth = pb.entities.create("position", [("ru", "истина", "primary")])
    pb.statements.add(
        kant,
        "holds",
        obj=truth,
        attributions=[
            Attribution("entity", pb.ids["voltaire"]),
            Attribution("entity", pb.ids["ern"], stance="disputes"),
        ],
        provenance=Provenance("manual"),
    )
    pb.entities.create("doctrine", [("ru", "категорический императив", "primary")])
    data = pb.knowledge.context(
        text="что такое категорический императив",
        names=["категорический императив", "Кант"],
        paragraphs=[],
        steps=["context"],
    )
    assert not any(p["axis"] == "dispute" for p in data["positions"])
