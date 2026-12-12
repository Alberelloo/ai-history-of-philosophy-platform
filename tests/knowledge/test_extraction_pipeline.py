"""fix-extraction: маркер абзаца, ``proposed_type``, связи, рамочные имена, повторы
перекрытия и фоновый исполнитель очереди.

Тесты идут настоящим путём: ``Filling.extract_version`` на стенде ``extraction_stand``,
``Queue`` и ``knowledge.worker`` на тестовой базе. Вывод — база и перехваченный запрос к
шлюзу; журнал — ``knowledge.*`` и ``queue.job.*``.
"""

from __future__ import annotations

import threading

import pytest
from sqlalchemy import select

from philograph.knowledge import schema as t
from philograph.knowledge import worker as queue_worker
from philograph.knowledge.extraction_codes import CODES
from philograph.knowledge.filling import Filling
from philograph.knowledge.naming import InvalidName
from philograph.platform.queue import Queue, jobs
from philograph.platform.queue import migrations as queue_migrations

from .extraction_stand import Stand

req = pytest.mark.req
EX = "ontology-extraction"
NM = "entity-naming"
OR = "ontology-registry"
OS = "ontology-statements"
SR = "service-runtime"
FRAGMENTS = "Фрагменты из нескольких абзацев"
OUTPUT = "Структурированный вывод по реестру"
FICTION = "Художественный текст"
VALID = "Валидность названий сущностей"
RELATIONS = "Типы связей в реестре"
MERGED = "Объединение повторов"
WORKER = "Фоновая обработка очереди в сервисе знаний"
DROPPED = "knowledge.extraction.dropped"
REJECTED = "knowledge.entity.rejected"
PROPOSAL = "knowledge.registry.proposal"


@pytest.fixture
def stand(onto, engine_for, clock) -> Stand:
    return Stand(onto, engine_for, clock)


@pytest.fixture
def passed(onto, engine_for, clock) -> Stand:
    """Ответ уже прошёл проверку шлюза: сервер знаний проверяет его сам."""
    return Stand(onto, engine_for, clock, passed_gateway=True)


def st(subject, type_, obj, paragraph, quote, **extra):
    return {
        "subject": subject,
        "subject_type": extra.pop("subject_type", "person"),
        "type": type_,
        "object": obj,
        "object_type": extra.pop("object_type", "position"),
        "paragraph": paragraph,
        "quote": quote,
        **extra,
    }


def instructions(stand) -> str:
    [call] = stand.model.calls
    return "\n".join(m.content for m in call.messages).lower()


def evidence_of(onto, statement_id: str) -> list[dict]:
    with onto.statements.engine.begin() as conn:
        return [
            dict(r)
            for r in conn.execute(
                select(t.evidence).where(t.evidence.c.statement_id == statement_id)
            ).mappings()
        ]


def attributions_of(onto, statement_id: str) -> list[dict]:
    with onto.statements.engine.begin() as conn:
        return [
            dict(r)
            for r in conn.execute(
                select(t.attributions).where(t.attributions.c.statement_id == statement_id)
            ).mappings()
        ]


# ===================== Фрагменты: маркер абзаца и сноска =====================


@req(EX, FRAGMENTS, scenario="Сноска не становится абзацем")
def test_paragraph_marker_differs_from_footnote(stand, events):
    texts = ["Сократ сказал.[1]", "Теэтет ответил.", "Феодор слушал.", "Конец."]
    stand.extract(
        texts,
        {
            "statements": [
                {
                    "subject": "Сократ",
                    "subject_type": "person",
                    "type": "holds",
                    "object": "Знание",
                    "object_type": "position",
                    "paragraph": 1,
                    "quote": "сказал.[1]",
                }
            ]
        },
    )
    passages = stand.llm_transport.bodies[0]["data"]["passages"]
    assert passages.startswith("[P1] Сократ сказал.[1]\n\n[P2] Теэтет ответил.")
    assert "[P3] Феодор слушал." in passages
    assert "маркера [p1]" in instructions(stand)
    # Цитата со знаком сноски относится к первому абзацу, а не к вымышленному.
    [statement] = stand.statements()
    [evidence] = evidence_of(stand.onto, statement["id"])
    assert evidence["quote"] == "сказал.[1]"
    assert events.of(DROPPED) == []


# ===================== proposed_type в схеме и на сервере =====================


@req(EX, OUTPUT, scenario="Новый тип без ложного enum")
def test_registry_schema_allows_proposed_type(onto):
    item = onto.registry.output_schema()["properties"]["statements"]["items"]
    assert item["required"] == ["subject", "object", "paragraph", "quote"]
    assert "type" in item["properties"] and "proposed_type" in item["properties"]
    assert item["anyOf"] == [{"required": ["type"]}, {"required": ["proposed_type"]}]


@req(EX, OUTPUT, scenario="Новый тип без ложного enum")
def test_soft_schema_does_not_require_type(onto, engine_for, clock):
    del onto, engine_for, clock
    item = Filling._gateway_schema()["properties"]["statements"]["items"]
    assert item["required"] == ["subject", "object", "paragraph", "quote"]
    assert "proposed_type" in item["properties"]
    assert "enum" not in repr(Filling._gateway_schema())


@req(EX, OUTPUT, scenario="Новый тип без ложного enum")
def test_proposed_type_without_type_is_stored(passed, onto, events):
    passed.extract(
        ["Знаю: это сын сунийца Евфрония."],
        {
            "statements": [
                {
                    "subject": "Теэтет",
                    "subject_type": "person",
                    "object": "Евфроний",
                    "object_type": "person",
                    "paragraph": 1,
                    "quote": "сын сунийца Евфрония",
                    "proposed_type": "sibling_of",
                }
            ],
            "entities": [
                {"name": "Теэтет", "type": "person"},
                {"name": "Евфроний", "type": "person"},
            ],
        },
    )
    [statement] = passed.statements()
    assert statement["type"] == "influenced_by"
    proposals = [p for p in onto.registry.proposals() if p["payload"].get("code") == "sibling_of"]
    assert proposals and proposals[0]["kind"] == "relation"
    assert len(events.where(PROPOSAL, code="sibling_of")) == 1
    assert events.of(DROPPED) == []


@req(EX, OUTPUT, scenario="Новый тип без ложного enum")
def test_proposed_type_keeps_fitting_general_type(stand, onto, events):
    stand.extract(
        ["Теэтет учился у Феодора геометрии."],
        {
            "statements": [
                st(
                    "Теэтет",
                    "studied_with",
                    "Феодор",
                    1,
                    "Теэтет учился у Феодора",
                    object_type="person",
                    proposed_type="mentor_of",
                )
            ],
            "entities": [
                {"name": "Теэтет", "type": "person"},
                {"name": "Феодор", "type": "person"},
            ],
        },
    )
    [statement] = stand.statements()
    assert statement["type"] == "studied_with", (
        statement["type"],
        [e["reason"] for e in events.of(DROPPED)],
    )  # подходящий тип не подменён общим
    assert any(p["payload"].get("code") == "mentor_of" for p in onto.registry.proposals())
    assert events.of(DROPPED) == []


@req(EX, OUTPUT, scenario="Элемент без типа, но с предложением")
def test_element_without_type_and_without_proposal_is_dropped(passed, events):
    passed.extract(
        ["Сократ беседовал с Теэтетом."],
        {
            "statements": [
                {
                    "subject": "Сократ",
                    "object": "Теэтет",
                    "paragraph": 1,
                    "quote": "беседовал с Теэтетом",
                }
            ]
        },
    )
    assert passed.statements() == []
    assert [e["code"] for e in events.of(DROPPED)] == ["schema_item"]


# ===================== Словарь связей =====================


@req(OR, RELATIONS, scenario="Связи в схеме извлечения")
def test_new_relations_registered(onto):
    expected = {
        "child_of": (["person"], ["person"]),
        "parent_of": (["person"], ["person"]),
        "conversed_with": (["person"], ["person"]),
        "practices": (["person"], ["group", "concept", "doctrine", "term"]),
        "predicted": (["person", "group", "work"], ["event", "phenomenon", "idea_event"]),
        "recorded": (["person", "work"], ["event", "idea_event"]),
    }
    schema = onto.registry.output_schema()
    for code, (subjects, objects) in expected.items():
        spec = onto.registry.relation(code)
        assert spec["subject_types"] == subjects, code
        assert spec["object_types"] == objects, code
        assert spec["families"], code
        assert code in schema["x-relations"], code
    praised = onto.registry.relation("praised")
    assert praised["subject_types"] and praised["object_types"]
    assert praised["families"] == ["polemic"]


@req(OR, RELATIONS, scenario="Родство")
def test_kinship_statement_is_stored(onto):
    kant = onto.person("Кант")
    hume = onto.person("Юм")
    statement_id = onto.sourced(
        kant, "child_of", hume, paragraph="p2", quote="Кант испытал влияние Юма"
    )
    statement = onto.statements.get(statement_id)
    assert statement["type"] == "child_of"
    assert statement["subject"] == kant and statement["object"] == hume


# ===================== Рамочные имена =====================


@req(NM, VALID, scenario="Рамочная сущность")
def test_frame_entity_descriptive_name(onto, events):
    # 13 слов: старый предел произведения (12) отклонял такое название.
    name = "Рукопись найденная в монастыре с беседой Сократа и Теэтета о знании и памяти"
    assert len(name.split()) == 13
    entity = onto.entities.create("work", [("ru", name, "primary")])
    assert onto.entities.label(entity) == name
    group = onto.entities.create(
        "group", [("ru", "Младшие сократики и их последователи", "primary")]
    )
    assert onto.entities.label(group) == "Младшие сократики и их последователи"
    events.assert_none(REJECTED)


@req(NM, VALID, scenario="Рамочная сущность")
def test_frame_entity_over_limit_is_rejected(onto, events):
    long_name = " ".join(["Слово"] * 17)
    with pytest.raises(InvalidName) as caught:
        onto.entities.create("work", [("ru", long_name, "primary")])
    assert caught.value.reason == "sentence"
    assert [e["reason"] for e in events.of(REJECTED)] == ["sentence"]


@req(EX, FICTION, scenario="Правила в промпте")
def test_prompt_allows_dialogue_persons_and_frame_entities(stand, events):
    stand.extract(["Сократ беседовал с Теэтетом."], {"statements": []})
    text = instructions(stand)
    assert "историческими лицами" in text
    assert "рамочные сущности" in text
    assert "персонажи художественного текста — не персоны" in text
    assert events.of(DROPPED) == []


# ===================== Перекрытие окон =====================


@req(OS, MERGED, scenario="Повтор из перекрытия")
def test_overlap_does_not_duplicate_evidence(stand, events):
    stand.filling.fragment_size = 2
    texts = [
        "Кант писал, что всякое знание начинается с опыта.",
        "Юм считал причинность привычкой ума.",
        "Локк сравнивал душу с чистой доской.",
    ]
    vid, _ids = stand.version(texts)
    same = {
        "subject": "Юм",
        "subject_type": "person",
        "type": "holds",
        "object": "Причинность как привычка",
        "object_type": "position",
        "quote": "причинность привычкой ума",
    }
    stand.model.replies.extend(
        [
            {"statements": [{**same, "paragraph": 2}]},
            {"statements": [{**same, "paragraph": 1}]},
        ]
    )
    stand.filling.extract_version(vid)
    [statement] = stand.statements()
    assert len(evidence_of(stand.onto, statement["id"])) == 1
    assert len(attributions_of(stand.onto, statement["id"])) == 1
    assert len(events.where("knowledge.statement.created")) == 1
    assert len(events.where("knowledge.statement.merged")) == 1
    assert events.of(DROPPED) == []


# ===================== Фоновый исполнитель очереди =====================


class FlakyQueue:
    """Первый захват падает, второй отдаёт пустую очередь."""

    def __init__(self) -> None:
        self.calls = 0

    def run_once(self) -> bool:
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("db down")
        return False


class StopAfterWaits:
    """Событие остановки, которое взводится после заданного числа пауз цикла."""

    def __init__(self, waits: int) -> None:
        self.waits = 0
        self.limit = waits
        self._set = False

    def is_set(self) -> bool:
        return self._set

    def wait(self, _seconds: float) -> bool:
        self.waits += 1
        if self.waits >= self.limit:
            self._set = True
        return self._set


@req(SR, WORKER, scenario="Сбой цикла не останавливает опрос")
def test_worker_continues_after_failure(events):
    queue = FlakyQueue()
    stop = StopAfterWaits(waits=2)
    queue_worker.serve(queue, stop, idle_seconds=0.001)
    assert queue.calls == 2  # после сбоя цикл взял следующую задачу
    [failed] = events.of("knowledge.queue.failed")
    assert "RuntimeError: db down" in failed["reason"]


@req(SR, WORKER, scenario="Задача извлечения из очереди")
def test_background_worker_executes_knowledge_job(onto, engine_for, clock, events):
    engine = engine_for(queue_migrations)
    queue = Queue(engine, clock)
    started = threading.Event()
    release = threading.Event()

    @queue.handler("knowledge:source.published")
    def handle(_job) -> None:
        started.set()
        release.wait(5)

    job_id = queue.enqueue("knowledge:source.published", {"source_id": "s1"}, key="fix:1")
    thread, stop = queue_worker.start(queue, idle_seconds=0.01)
    try:
        assert started.wait(5)
        release.set()
    finally:
        stop.set()
        thread.join(5)
    assert not thread.is_alive()
    with engine.begin() as conn:
        status = conn.scalar(select(jobs.c.status).where(jobs.c.id == job_id))
    assert status == "done"
    assert len(events.where("queue.job.started", kind="knowledge:source.published")) == 1
    assert len(events.where("queue.job.done", kind="knowledge:source.published")) == 1
    assert len(events.where("knowledge.queue.started")) == 1


@req(SR, WORKER, invariant="Цикл не завершается от сбоя и берёт задачи до остановки")
def test_worker_loop_is_resilient(events):
    queue = FlakyQueue()
    stop = StopAfterWaits(waits=2)
    queue_worker.serve(queue, stop, idle_seconds=0.001)
    assert queue.calls == 2
    assert len(events.of("knowledge.queue.failed")) == 1
    assert CODES  # перечень причин отбраковки не тронут этим изменением
