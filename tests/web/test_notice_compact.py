"""Требования first-run-notice: компактное уведомление и один контрол режима.

Аудит LIB-04 и SET-02, изменение compact-first-run-notice (поток S2).
"""

from __future__ import annotations

import pytest

from ..helpers import NOTICE_VERSION, reader_context

req = pytest.mark.req
FR = "first-run-notice"
KEY = "philograph:v4"


def open_first_visit(browser, site, width: int = 1024, height: int = 576):
    context = reader_context(browser, accepted=False, viewport={"width": width, "height": height})
    page = context.new_page()
    page.set_default_timeout(5000)
    page.goto(site.url + "/")
    page.locator(".first-run").wait_for()
    return context, page


@req(FR, "Уведомление при первом входе", scenario="Книги видны на первом экране")
def test_first_book_visible_on_1024(browser, site):
    context, page = open_first_visit(browser, site)
    page.wait_for_selector(".source")
    top = page.evaluate("document.querySelector('.source').getBoundingClientRect().top")
    assert top < 576, top  # первая карточка на первом экране, а не под сгибом
    notice = page.locator(".first-run")
    assert "Начните здесь" in page.locator(".library-start").inner_text()
    # Компактность: уведомление не занимает первый экран целиком.
    assert notice.evaluate("el => el.getBoundingClientRect().height") < 260
    # При этом обязательное видно без раскрытия: пример пометки и строка о провайдере.
    assert notice.locator(".notice-example").is_visible()
    assert "внешний провайдер" in notice.inner_text()
    context.close()


@req(FR, "Уведомление при первом входе", scenario="Подробности по раскрытию")
def test_details_collapsed_then_expand(browser, site):
    context, page = open_first_visit(browser, site)
    notice = page.locator(".first-run")
    details = notice.locator("details")
    assert details.count() == 1
    assert not details.locator(".notice-text").is_visible()
    assert "PhiloGraph — учебник" not in notice.inner_text()
    details.locator("summary").click()
    assert details.locator(".notice-text").is_visible()
    text = details.locator(".notice-text").inner_text()
    assert "PhiloGraph — учебник" in text and "внешний провайдер" in text
    context.close()


@req(FR, "Выбор прямо в уведомлении", scenario="Выключить генерацию сразу")
@req(FR, "Выбор прямо в уведомлении", scenario="Выбор виден в настройках")
def test_one_mode_control_saves_settings(browser, site):
    context, page = open_first_visit(browser, site)
    notice = page.locator(".first-run")
    assert notice.locator(".pg-seg").count() == 1  # один контрол режима
    assert notice.locator(".pg-switch").count() == 0  # двух дублирующих переключателей нет
    generation = notice.get_by_role("button", name="С генерацией без опоры")
    sources = notice.get_by_role("button", name="Только по источникам")
    assert generation.get_attribute("aria-pressed") == "true"
    sources.click()
    assert sources.get_attribute("aria-pressed") == "true"
    assert generation.get_attribute("aria-pressed") == "false"
    notice.get_by_role("button", name="Понятно").click()
    settings = page.evaluate(f"JSON.parse(localStorage['{KEY}']).settings")
    assert settings["generation"] is False and settings["sourcesOnly"] is True
    page.goto(site.url + "/settings")
    assert not page.get_by_label("Генерация без опоры на источники").is_checked()
    assert page.get_by_label("Только по источникам").is_checked()
    context.close()


@req(FR, "Выбор прямо в уведомлении", scenario="Контрол показывает текущее значение")
def test_control_shows_saved_mode(browser, site):
    context = reader_context(browser, accepted=False)
    page = context.new_page()
    page.goto(site.url + "/")
    page.locator(".first-run").wait_for()
    # Читатель уже выбрал «только по источникам» раньше: уведомление показывает этот режим.
    page.evaluate(
        f"""() => {{
            const state = JSON.parse(localStorage.getItem('{KEY}') || '{{}}');
            state.notice = '2020-01';
            state.settings = {{...state.settings, generation: false, sourcesOnly: true}};
            localStorage.setItem('{KEY}', JSON.stringify(state));
        }}"""
    )
    page.reload()
    notice = page.locator(".first-run")
    notice.wait_for()
    assert (
        notice.get_by_role("button", name="Только по источникам").get_attribute("aria-pressed")
        == "true"
    )
    context.close()


@req(FR, "Уведомление при первом входе", scenario="Версия уведомления изменилась")
def test_notice_version_and_shows_once(browser, site):
    context, page = open_first_visit(browser, site)
    page.get_by_role("region", name="О пометках и обработке вопросов").get_by_role(
        "button", name="Понятно"
    ).click()
    assert page.evaluate(f"JSON.parse(localStorage['{KEY}']).notice") == NOTICE_VERSION
    page.reload()
    page.wait_for_selector(".source")
    assert page.locator(".first-run").count() == 0
    page.evaluate(
        f"""() => {{
            const state = JSON.parse(localStorage.getItem('{KEY}'));
            state.notice = '2020-01';
            localStorage.setItem('{KEY}', JSON.stringify(state));
        }}"""
    )
    page.reload()
    page.locator(".first-run").wait_for()
    context.close()
