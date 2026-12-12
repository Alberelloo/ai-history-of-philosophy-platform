"""reader-settings: пояснение режимов и «Область по умолчанию» (clarify-settings-modes).

Тесты по дельте ``openspec/changes/clarify-settings-modes``. Экран настроек — настоящий клиент
против стенда библиотеки; значения настроек хранятся в браузере.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

req = pytest.mark.req
SET = "reader-settings"


@req(SET, "Набор настроек", scenario="Область по умолчанию названа честно")
def test_default_scope_section_named(page, site):
    page.goto(f"{site.url}/settings#sources")
    section = page.locator("#sources")
    expect(section.get_by_role("heading", name="Область по умолчанию")).to_be_visible()
    expect(section.locator(".settings__lead")).to_contain_text("карточки, граф и ассистент")
    # Оглавление ведёт в переименованный раздел.
    toc = page.locator(".settings__toc").get_by_role("link", name="Область по умолчанию")
    expect(toc).to_have_attribute("href", "#sources")


@req(SET, "Связь настроек", scenario="Пояснение режимов")
def test_modes_explained(page, site):
    page.goto(f"{site.url}/settings#assistant")
    note = page.locator("[data-settings-modes]")
    expect(note).to_be_visible()
    text = note.inner_text()
    assert "независимы" in text
    assert "карточк" in text and "граф" in text and "ассистент" in text
    # Пояснение не переключатель: в блоке нет чекбоксов.
    assert note.locator("input").count() == 0


@req(SET, "Связь настроек", scenario="Настройки независимы")
def test_modes_independent(page, site):
    page.goto(f"{site.url}/settings#assistant")
    switches = page.locator(".generation-settings .pg-switch__input")
    generation = switches.nth(0)
    sources_only = switches.nth(1)
    expect(generation).to_be_checked()
    expect(sources_only).not_to_be_checked()
    sources_only.check()
    # Включение «только по источникам» не выключает генерацию: настройки ортогональны.
    expect(generation).to_be_checked()
    expect(sources_only).to_be_checked()
    summary = page.locator("[data-settings-modes-current]")
    expect(summary).to_contain_text("генерация включена")
    expect(summary).to_contain_text("только по источникам")
