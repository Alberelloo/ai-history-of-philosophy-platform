"""C12 honor-generation-off-in-cards: в DOM карточки нет сгенерированного при generation=false.

Инвариант браузера: при выключенной генерации в карточке нет `[data-mark=generated]`,
`[data-legend=generated]` и `[data-unverified=true]`, а API-ответ не содержит `generated`.
Стенд — ``knowledge_stack``; карточка открывается из справочника.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from philograph.knowledge.statements import Provenance

from . import card_world as cw
from .test_card_content import open_card, panel, served

req = pytest.mark.req
EC = "entity-cards"
RS = "reader-settings"

# Настройки читателя: генерация выключена (и уведомление первого входа уже закрыто).
STORAGE_OFF = """
(() => {
  const k = 'philograph:v4';
  let s = {};
  try { s = JSON.parse(localStorage.getItem(k) || '{}'); } catch (e) {}
  s.version = 4;
  s.notice = '2026-12';
  s.settings = Object.assign({}, s.settings || {}, { generation: false });
  localStorage.setItem(k, JSON.stringify(s));
})();
"""


def open_with_generation_off(make, stack):
    context = make(1440, 900)
    context.add_init_script(STORAGE_OFF)
    page = context.new_page()
    page.set_default_timeout(8000)
    return open_card(make, stack, "Иммануил Кант", page=page)


def generated_parts(value, path: str = "") -> list[str]:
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
@req(
    RS,
    "Связь настроек",
    invariant="в DOM карточки нет меток generated и сгенерированного описания",
)
def test_no_generated_marks_in_dom(knowledge_context, knowledge_stack, events):
    world = knowledge_stack.world
    kant = world.person("Иммануил Кант", "1724", "1804")
    hume = world.person("Дэвид Юм", "1711", "1776")
    leibniz = world.person("Готфрид Лейбниц", "1646", "1716")
    cw.add(world, kant, "influenced_by", obj=hume, attributions=cw.src(), status="verified")
    cw.add(world, kant, "influenced_by", obj=leibniz, provenance=Provenance("generated"))
    cw.add(world, kant, "person_role", value="philosopher", provenance=Provenance("generated"))
    cw.add(
        world,
        kant,
        "description",
        value="Сгенерированное описание карточки.",
        provenance=Provenance("generated"),
    )

    page, response = open_with_generation_off(knowledge_context, knowledge_stack)
    data = response.json()
    assert data["description"] is None, "сгенерированное описание не должно приходить"
    assert generated_parts(data) == [], data["legend"]
    assert "generated" not in data["legend"]

    card = panel(page)
    expect(card.locator("[data-mark=generated]")).to_have_count(0)
    expect(card.locator("[data-legend=generated]")).to_have_count(0)
    expect(card.locator("[data-unverified=true]")).to_have_count(0)
    text = card.locator(".pg-panel__body").inner_text()
    assert "Сгенерированное описание карточки" not in text, text
    assert "Сгенерировано" not in text, text
    # Страница живёт: проверенная строка на месте, консольных ошибок нет.
    assert re.search("Дэвид Юм", text)
    served(events, response, type="person", generation=False)
