"""entity-catalog / visual-design: язык оригинала и текущее значение темы.

Тесты по дельте ``openspec/changes/complete-en-localization``: название без перевода помечено
как оригинал; кнопка темы называет текущее значение, а не только иконку.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

req = pytest.mark.req
EC = "entity-catalog"
VD = "visual-design"
CATALOG = "**/api/knowledge/v1/catalog*"


def open_english(make, stack):
    context = make(1920, 1080)
    page = context.new_page()
    page.set_default_timeout(8000)
    page.add_init_script(
        "localStorage.setItem('philograph:v4', JSON.stringify({version: 4, lang: 'en'}))"
    )
    with page.expect_response(CATALOG):
        page.goto(stack.url + "/reference")
    page.locator('.reference__list[aria-busy="false"]').wait_for()
    return page


def entry(page, label: str):
    return page.locator(".reference-item").filter(
        has=page.locator(".reference-item__name", has_text=re.compile(f"^{re.escape(label)}$"))
    )


@req(EC, "Список справочника", scenario="Язык названия в ответе")
def test_original_language_marked_on_english(knowledge_context, knowledge_stack):
    w = knowledge_stack.world.base()
    knowledge_stack.world.entities.add_name(w["kant"], "en", "Kant", kind="primary")
    page = open_english(knowledge_context, knowledge_stack)
    # Есть английское основное название — перевода достаточно, метки нет.
    expect(entry(page, "Kant").locator(".reference-item__lang")).to_have_count(0)
    # Перевода нет — название честно помечено как оригинал.
    mark = entry(page, "Критика чистого разума").locator(".reference-item__lang")
    expect(mark).to_have_count(1)
    expect(mark).to_have_attribute("data-label-lang", "ru")
    expect(mark).to_contain_text("original: RU")


@req(VD, "Язык интерфейса", scenario="Кнопка темы с текущим значением")
def test_theme_button_names_current_theme(knowledge_context, knowledge_stack):
    knowledge_stack.world.base()
    page = open_english(knowledge_context, knowledge_stack)
    button = page.get_by_role("button", name=re.compile(r"^Theme: "))
    assert button.count() == 1
    label = button.get_attribute("aria-label") or ""
    title = button.get_attribute("title") or ""
    assert "Theme: system" in label and "Switch to" in label
    assert title == label
    # Словесное текущее значение есть в содержимом кнопки, не только иконка.
    assert "Theme: system" in button.inner_text()
