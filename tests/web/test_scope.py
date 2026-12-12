"""source-scope и assistant-dialog: переключатель источников в разделе «Ассистент».

Тесты по дельте ``openspec/changes/fix-assistant-textbook-scope``: область — текущая открытая
книга, подсказка называет её, без книги переключатель выключен с объяснением, а запрос в режиме
«только учебник» несёт ``source_id`` открытой книги.

Стенд — ``site`` с настоящей библиотекой; ответ ассистента подменяется ``AskStub``.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from ..assistant.browser import AskStub, answer, ask, fragment
from .test_assistant_dialogs import open_book

req = pytest.mark.req
SS = "source-scope"
AD = "assistant-dialog"


def scope_toggle(page):
    return page.get_by_label("Только выбранный учебник")


def scope_label(page):
    return page.locator("label.pg-switch").filter(has=scope_toggle(page))


@req(SS, "Переключатель источников", scenario="Книга открыта в разделе «Ассистент»")
def test_scope_active_with_open_book(page, site):
    open_book(page, site)
    page.goto(f"{site.url}/assistant")
    page.locator(".assistant-page").wait_for()
    toggle = scope_toggle(page)
    expect(toggle).to_be_enabled()
    expect(scope_label(page)).to_have_attribute(
        "title", "Область: открытая книга. Влияет на карточки, граф и ответы ассистента."
    )
    expect(page.locator("[data-assistant-scope]")).to_contain_text(
        "ограничивает ответы открытой книгой"
    )


@req(SS, "Переключатель источников", scenario="Нет открытой книги")
def test_scope_disabled_without_book(page, site):
    page.goto(f"{site.url}/assistant")
    page.locator(".assistant-page").wait_for()
    toggle = scope_toggle(page)
    expect(toggle).to_be_disabled()
    expect(scope_label(page)).to_have_attribute("title", "Сначала выберите учебник в библиотеке")
    expect(page.locator("[data-assistant-scope]")).to_contain_text("Откройте книгу")


@req(SS, "Переключатель источников", scenario="Значение не сбрасывается")
def test_scope_value_survives_book_close(page, site):
    open_book(page, site)
    page.goto(f"{site.url}/assistant")
    scope_toggle(page).check()
    expect(scope_toggle(page)).to_be_checked()
    # Закрываем все книги в настройках: значение остаётся, но переключатель выключен.
    page.goto(f"{site.url}/settings#books")
    page.get_by_role("button", name="Закрыть все").click()
    page.goto(f"{site.url}/assistant")
    page.locator(".assistant-page").wait_for()
    toggle = scope_toggle(page)
    expect(toggle).to_be_disabled()
    expect(toggle).to_be_checked()
    expect(page.locator("[data-assistant-scope]")).to_contain_text("Откройте книгу")


@req(AD, "Раздел «Ассистент»", scenario="Область по открытой книге")
def test_scope_request_uses_open_book(page, site):
    stub = AskStub(page).reply(answer(fragment("Ответ по книге.", grounded=False)))
    sid = open_book(page, site)
    page.goto(f"{site.url}/assistant")
    page.locator(".assistant-page").wait_for()
    scope_toggle(page).check()
    ask(page.locator(".assistant-page"), "Что такое опыт?")
    page.locator(".assistant-page .turn").first.wait_for()
    assert stub.requests, "запрос к ассистенту не ушёл"
    sent = stub.requests[-1]
    assert sent["scope"] == "current"
    assert sent["source_id"] == sid


@req(AD, "Раздел «Ассистент»", invariant="выключенный режим не сужает запрос по книге")
def test_scope_off_does_not_send_book(page, site):
    stub = AskStub(page).reply(answer(fragment("Ответ по библиотеке.", grounded=False)))
    open_book(page, site)
    page.goto(f"{site.url}/assistant")
    page.locator(".assistant-page").wait_for()
    expect(scope_toggle(page)).not_to_be_checked()
    ask(page.locator(".assistant-page"), "Что такое опыт?")
    page.locator(".assistant-page .turn").first.wait_for()
    sent = stub.requests[-1]
    assert sent["scope"] == "all"
    assert sent["source_id"] in (None, "")
