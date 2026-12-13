"""retire-mythological-persons: снятие мифологических персон оператором.

Тесты написаны по дельте ``openspec/changes/retire-mythological-persons``: спецификация
``ontology-migration`` («Снятие по решению оператора», журнал и откат) и
``ontology-extraction`` («Художественный текст» — мифологические фигуры, вымышленные герои,
названия по происхождению). Вывод — база, карточка и отчёт команды; журнал — события
``knowledge.entity.retired`` / ``knowledge.entities.retired`` / ``knowledge.entity.restored``.
"""

from __future__ import annotations

import json
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from philograph.knowledge import schema as ks
from philograph.knowledge.app import build_app
from philograph.knowledge.cards import Cards
from philograph.knowledge.ontology_migrate import RETIRE_REASONS, Migration, RetireError
from philograph.knowledge.snapshot import fingerprint, load
from philograph.knowledge.statements import Attribution

from .dump import dump

req = pytest.mark.req
OM = "ontology-migration"
RETIRE = "Снятие по решению оператора"
CHECK = "Проверка списка и сухой прогон"
JOURNAL = "Журнал снятия оператором"
ROLLBACK = "Откат снятия оператором"
INVARIANT = "Инвариант снятия оператором"


def snapshot(onto):
    engine = onto.statements.engine
    return load(engine, fingerprint(engine), datetime(2026, 1, 1, tzinfo=UTC))


def card_status(onto, entity_id: str) -> int:
    cards = Cards(onto.statements, None, None)
    client = TestClient(build_app(onto.statements, cards=cards))
    return client.get(f"/v1/entities/{entity_id}/card").status_code


def count(onto, table) -> int:
    with onto.statements.engine.begin() as conn:
        return conn.scalar(select(func.count()).select_from(table))


@req(OM, RETIRE, scenario="Снятие мифологической персоны")
def test_retire_mythological_person(onto, events):
    kant = onto.person("Кант", "1724", "1804")
    zeus = onto.person("Зевс")
    statement = onto.statements.add(
        kant, "influenced_by", obj=zeus, attributions=[Attribution("source", "s1")]
    )
    before = dump(onto.statements.engine)

    report = Migration(onto.statements).retire([zeus], "not_historical")

    assert report.reason == "not_historical" and report.dry_run is False
    assert [(e["id"], e["type"]) for e in report.retired] == [(zeus, "person")]
    assert onto.entities.find("Зевс") == []
    assert zeus not in snapshot(onto).entities
    assert card_status(onto, zeus) == 404
    assert statement not in {s["id"] for s in onto.statements.about(kant)}
    after = dump(onto.statements.engine)
    assert after["statements"] == before["statements"]
    assert after["attributions"] == before["attributions"]
    assert after["names"] == before["names"]
    retired = events.one("knowledge.entity.retired")
    assert (retired["entity_id"], retired["type"], retired["reason"]) == (
        zeus,
        "person",
        "not_historical",
    )
    assert retired["run_id"] == report.run_id
    summary = events.one("knowledge.entities.retired")
    assert (summary["run_id"], summary["reason"], summary["retired"], summary["dry_run"]) == (
        report.run_id,
        "not_historical",
        1,
        False,
    )


@req(OM, CHECK, scenario="Сухой прогон")
def test_retire_dry_run_changes_nothing(onto, events):
    zeus = onto.person("Зевс")
    before = dump(onto.statements.engine)
    run_actions_before = count(onto, ks.run_actions)

    report = Migration(onto.statements).retire([zeus], "not_historical", dry_run=True)

    assert report.dry_run is True and [e["id"] for e in report.retired] == [zeus]
    assert dump(onto.statements.engine) == before
    assert count(onto, ks.run_actions) == run_actions_before
    assert events.of("knowledge.entity.retired") == []
    summary = events.one("knowledge.entities.retired")
    assert summary["dry_run"] is True and summary["retired"] == 1


@req(OM, CHECK, scenario="Отказ до изменений")
def test_retire_refuses_whole_list_before_changes(onto, events):
    person = onto.person("Зевс")
    source = onto.entities.create(
        "source", [("ru", "Учебник", "primary")], external={"library": "s1"}
    )
    before = dump(onto.statements.engine)
    run_actions_before = count(onto, ks.run_actions)

    with pytest.raises(RetireError):
        Migration(onto.statements).retire([person, source], "not_historical")

    assert dump(onto.statements.engine) == before
    assert count(onto, ks.run_actions) == run_actions_before
    assert events.of("knowledge.entity.retired") == []
    assert events.of("knowledge.entities.retired") == []


@req(OM, CHECK, scenario="Отказ до изменений")
@pytest.mark.parametrize("case", ["unknown", "retired", "merged", "reason"])
def test_retire_refuses_invalid_entity(onto, events, case):
    person = onto.person("Зевс")
    reason = "not_historical"
    if case == "unknown":
        ids = [person, "e_unknown"]
    elif case == "retired":
        Migration(onto.statements).retire([person], reason)
        events.clear()
        ids = [person]
    elif case == "merged":
        keeper = onto.person("Кант")
        onto.entities.merge(keeper, person)
        ids = [person]
    else:
        ids = [person]
        reason = "myth"
    with pytest.raises(RetireError):
        Migration(onto.statements).retire(ids, reason)
    assert events.of("knowledge.entity.retired") == []


@req(OM, ROLLBACK, scenario="Откат снятия")
def test_rollback_restores_retired_person(onto, events):
    zeus = onto.person("Зевс")
    before = dump(onto.statements.engine)
    migration = Migration(onto.statements)
    report = migration.retire([zeus], "not_historical")

    summary = migration.rollback(report.run_id)

    assert summary["restored"] == 1
    assert onto.entities.find("Зевс")[0]["id"] == zeus
    assert dump(onto.statements.engine) == before
    restored = events.one("knowledge.entity.restored")
    assert (restored["entity_id"], restored["run_id"]) == (zeus, report.run_id)
    assert events.one("knowledge.migration.rolled_back")["run_id"] == report.run_id


@req(OM, JOURNAL, scenario="Журнал снятия")
def test_journal_has_no_names_and_two_entities_share_run(onto, events):
    first = onto.person("Зевс")
    second = onto.person("Ганимед")
    report = Migration(onto.statements).retire([first, second], "not_historical")

    retired = events.of("knowledge.entity.retired")
    assert {e["entity_id"] for e in retired} == {first, second}
    assert {e["run_id"] for e in retired} == {report.run_id}
    assert all(set(e.fields) >= {"entity_id", "type", "reason", "run_id"} for e in retired)
    summary = events.one("knowledge.entities.retired")
    assert (summary["retired"], summary["reason"], summary["dry_run"]) == (
        2,
        "not_historical",
        False,
    )
    journal = json.dumps([e.fields for e in events.items], ensure_ascii=False)
    assert "Зевс" not in journal and "Ганимед" not in journal


@req(OM, INVARIANT, invariant="Снятие не удаляет строки и не трогает не снятые сущности")
def test_retire_invariant_rows_and_reasons(onto, events):
    kant = onto.person("Кант", "1724", "1804")
    persons = [onto.person(f"Персона {i}") for i in range(5)]
    for person in persons:
        onto.statements.add(
            kant, "influenced_by", obj=person, attributions=[Attribution("source", "s1")]
        )
    before = dump(onto.statements.engine)
    counts = {
        "entities": count(onto, ks.entities),
        "names": count(onto, ks.names),
        "statements": count(onto, ks.statements),
        "attributions": count(onto, ks.attributions),
    }
    migration = Migration(onto.statements)

    reports = [
        migration.retire(persons[:2], "not_historical"),
        migration.retire(persons[2:3], "not_a_person"),
    ]

    assert {
        "entities": count(onto, ks.entities),
        "names": count(onto, ks.names),
        "statements": count(onto, ks.statements),
        "attributions": count(onto, ks.attributions),
    } == counts
    shown = snapshot(onto)
    assert not {p for p in persons[:3]} & set(shown.entities)
    assert {p for p in persons[3:]} <= set(shown.entities)
    with onto.statements.engine.begin() as conn:
        reasons = {
            r
            for r in conn.scalars(
                select(ks.entities.c.retired_reason).where(ks.entities.c.retired_run.is_not(None))
            )
        }
    assert reasons <= set(RETIRE_REASONS)

    for report in reports:
        migration.rollback(report.run_id)
    assert dump(onto.statements.engine) == before


@req(OM, INVARIANT, invariant="Снятая сущность не показывается в упоминаниях и контексте")
def test_retired_person_hidden_from_mentions_and_context(onto, events):
    kant = onto.person("Кант")
    zeus = onto.person("Зевс")
    onto.statements.add(kant, "influenced_by", obj=zeus, attributions=[Attribution("source", "s1")])
    snapshot(onto)
    Migration(onto.statements).retire([zeus], "not_historical")

    shown = snapshot(onto)
    assert zeus not in shown.entities
    assert all(zeus not in ends for ends in shown.mentions.values())
    for statement in shown.statements:
        assert statement["subject"] != zeus and statement["object"] != zeus
