"""entity-catalog: язык показанного названия в справочнике (complete-en-localization).

Тесты по дельте ``openspec/changes/complete-en-localization/specs/entity-catalog``:
ответ называет язык названия, чтобы клиент отметил оригинал, а не выдал его за перевод.
"""

from __future__ import annotations

import pytest

req = pytest.mark.req
EC = "entity-catalog"


def items_by_label(body: dict) -> dict[str, dict]:
    return {item["label"]: item for item in body["items"]}


@req(EC, "Список справочника", scenario="Язык названия в ответе")
def test_label_lang_marks_original(svc, events):
    """Английское название — ``label_lang=en``; без перевода — ``ru``."""
    w = svc.world.base()
    svc.onto.entities.add_name(w["kant"], "en", "Kant", kind="primary")
    body, rid = svc.catalog_ok({"lang": "en"})
    items = items_by_label(body)
    assert items["Kant"]["label_lang"] == "en"
    assert items["Критика чистого разума"]["label"] == "Критика чистого разума"
    assert items["Критика чистого разума"]["label_lang"] == "ru"
    event = events.where("knowledge.catalog.listed", request_id=rid)
    assert len(event) == 1


@req(EC, "Список справочника", scenario="Язык названия в ответе")
def test_label_lang_matches_interface_language(svc, events):
    """На русском интерфейсе русское название — это язык интерфейса, не оригинал."""
    svc.world.base()
    body, _ = svc.catalog_ok({"lang": "ru"})
    langs = {item["label_lang"] for item in body["items"]}
    assert langs == {"ru"}
