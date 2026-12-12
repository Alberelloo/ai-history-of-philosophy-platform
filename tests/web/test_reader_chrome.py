"""Хром экрана чтения: слой оглавления, действия у абзаца, навигация и полоска на 1024.

Проверяются исправления аудита 2026-12-12: READ-01 (подписи навигации и закрепление),
READ-02/READ-06 (слой оглавления), READ-03 (ширина правой панели), READ-04/READ-05/READ-07
(действия у абзаца и панель над выделением).
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from ..helpers import reader_context

req = pytest.mark.req
CR = "chapter-reading"
AD = "assistant-dialog"
VD = "visual-design"

# Параграф, на котором проверяются действия и панель выделения: он достаточно низко, чтобы над
# выделением было место.
PARAGRAPH = 2


def reader(browser, width: int = 1024, height: int = 800, **options):
    context = reader_context(
        browser,
        viewport={"width": width, "height": height},
        permissions=["clipboard-read", "clipboard-write"],
        **options,
    )
    page = context.new_page()
    page.set_default_timeout(8000)
    return context, page


def open_chapter(page, site) -> None:
    page.goto(f"{site.url}/read/{site.ids['textbook']}")
    page.wait_for_selector("article.chapter p.block")


def toc_layer(page):
    return page.locator("#reader-toc-layer")


def open_toc(page):
    trigger = page.locator('.rail button[aria-controls="reader-toc-layer"]')
    trigger.click()
    layer = toc_layer(page)
    layer.wait_for()
    return trigger, layer


# --- C03: слой оглавления ----------------------------------------------------------------


@req(CR, "Оглавление", scenario="Закрытие слоя")
@req(CR, "Оглавление", scenario="Повторное нажатие")
def test_toc_layer_closes_on_escape_outside_and_repeat(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        trigger, layer = open_toc(page)
        expect(layer).to_be_visible()
        # Esc закрывает слой и возвращает фокус на кнопку.
        page.keyboard.press("Escape")
        layer.wait_for(state="detached")
        page.wait_for_function(
            "() => document.activeElement?.getAttribute('aria-controls') === 'reader-toc-layer'"
        )
        assert trigger.get_attribute("aria-expanded") == "false"

        # Щелчок вне слоя закрывает его.
        trigger.click()
        layer.wait_for()
        page.mouse.click(760, 560)
        layer.wait_for(state="detached")

        # Повторное нажатие на кнопку тоже закрывает слой.
        trigger.click()
        layer.wait_for()
        expect(layer).to_be_visible()
        trigger.click()
        layer.wait_for(state="detached")
    finally:
        context.close()


@req(CR, "Оглавление", scenario="Закрытие слоя")
@req(VD, "Раскладка без наложений", scenario="Слой оглавления")
def test_toc_layer_close_button_style_and_no_overlap(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        trigger, layer = open_toc(page)
        # Кнопка закрытия есть и закрывает слой, фокус возвращается на триггер.
        close = layer.get_by_role("button", name="Закрыть оглавление")
        expect(close).to_be_visible()
        close.click()
        layer.wait_for(state="detached")
        page.wait_for_function(
            "() => document.activeElement?.getAttribute('aria-controls') === 'reader-toc-layer'"
        )

        # Слой не перекрывает кнопку, которая его открыла.
        trigger, layer = open_toc(page)
        trigger_box = trigger.bounding_box()
        layer_box = layer.bounding_box()
        assert trigger_box and layer_box
        assert layer_box["y"] >= trigger_box["y"] + trigger_box["height"] - 1, (
            trigger_box,
            layer_box,
        )
        style = layer.evaluate(
            "el => { const s = getComputedStyle(el); const ul = el.querySelector('ul');"
            " const a = el.querySelector('a');"
            " return [s.backgroundColor, s.borderStyle, s.boxShadow,"
            " getComputedStyle(ul).listStyleType, getComputedStyle(a).textDecorationLine,"
            " getComputedStyle(a).color]; }"
        )
        assert style[0] not in ("rgba(0, 0, 0, 0)", "transparent"), style
        assert style[1] == "solid" and style[2] != "none", style
        assert style[3] == "none", style  # без маркеров списка
        assert style[4] == "none", style  # без подчёркивания у ссылок
    finally:
        context.close()


# --- C05: действия у абзаца и панель над выделением --------------------------------------


@req(CR, "Ссылка на абзац", scenario="Действия у абзаца видны")
def test_paragraph_actions_are_always_visible(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        block = page.locator("article.chapter p.block").first
        copy = block.locator(".copy-link")
        ask = block.locator(".ask-paragraph")
        expect(copy).to_be_visible()
        expect(ask).to_be_visible()
        assert float(copy.evaluate("el => getComputedStyle(el).opacity")) > 0.1
        assert float(ask.evaluate("el => getComputedStyle(el).opacity")) > 0.1
        assert copy.get_attribute("title") == "Скопировать ссылку на абзац"
        assert ask.get_attribute("title") == "Спросить об абзаце"
        assert copy.get_attribute("aria-label") == "Скопировать ссылку на абзац"
        assert ask.get_attribute("aria-label") == "Спросить об абзаце"
        # Действия стоят в левом промежутке, а не поверх текста абзаца.
        block_box = block.bounding_box()
        copy_box = copy.bounding_box()
        assert block_box and copy_box
        assert copy_box["x"] + copy_box["width"] <= block_box["x"] + 1
    finally:
        context.close()


@req(CR, "Ссылка на абзац", scenario="Подтверждение копирования")
def test_copy_link_is_announced(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        paragraph = page.locator("article.chapter p.block").first
        paragraph.locator(".copy-link").click()
        live = page.locator('.reader > p[role="status"][aria-live="polite"]')
        expect(live).to_have_text("Скопировано")
        link = page.evaluate("() => navigator.clipboard.readText()")
        assert link.startswith(f"{site.url}/p/"), link
        # Отметка снимается: живая область не висит до конца чтения.
        page.wait_for_timeout(1800)
        expect(live).to_have_text("")
    finally:
        context.close()


@req(AD, "Панель действий над выделением", scenario="Панель не перекрывает следующий абзац")
def test_selection_toolbar_sits_above_selection(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        paragraph = page.locator("article.chapter p.block").nth(PARAGRAPH)
        paragraph.evaluate("el => el.scrollIntoView({ block: 'center' })")
        page.evaluate(
            "(i) => {"
            "  const p = document.querySelectorAll('article.chapter p.block')[i];"
            "  const range = document.createRange();"
            "  range.selectNodeContents(p);"
            "  const sel = window.getSelection();"
            "  sel.removeAllRanges();"
            "  sel.addRange(range);"
            "  document.dispatchEvent(new MouseEvent('mouseup', { bubbles: true }));"
            "}",
            PARAGRAPH,
        )
        toolbar = page.locator(".selection-toolbar")
        toolbar.wait_for()
        toolbar_box = toolbar.bounding_box()
        block_box = paragraph.bounding_box()
        next_box = page.locator("article.chapter p.block").nth(PARAGRAPH + 1).bounding_box()
        assert toolbar_box and block_box and next_box
        # Панель над первой строкой выделения, а не поверх следующего абзаца.
        assert toolbar_box["y"] + toolbar_box["height"] <= block_box["y"] + 1, (
            toolbar_box,
            block_box,
        )
        assert toolbar_box["y"] + toolbar_box["height"] <= next_box["y"], (toolbar_box, next_box)
        assert toolbar_box["y"] >= 0, toolbar_box
    finally:
        context.close()


# --- C08: подписи навигации и закрепление на 1024 -----------------------------------------


@req(VD, "Боковая панель навигации", scenario="Подписи с 1024")
def test_sidebar_items_have_labels_at_1024(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        sidebar = page.locator(".sidebar")
        expect(sidebar).to_have_attribute("data-state", "collapsed")
        items = page.locator(".sidebar__item")
        assert items.count() > 3
        for i in range(items.count()):
            item = items.nth(i)
            title = item.get_attribute("title")
            text = item.inner_text().strip()
            assert title, f"у пункта нет постоянной подсказки: {text}"
            assert item.get_attribute("aria-label") or text, "у пункта нет доступного имени"
        # Раскрытие по наведению показывает подписи, они не обрезаны.
        sidebar.hover()
        page.wait_for_function("document.querySelector('.sidebar').dataset.state === 'expanded'")
        expect(page.locator(".sidebar__label").filter(has_text="Библиотека").first).to_be_visible()
        assert page.locator(".sidebar__pin").is_enabled()
    finally:
        context.close()


@req(VD, "Боковая панель навигации", scenario="Закрепление на 1024")
def test_pin_is_available_at_1024(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        content_left = page.locator(".app-content").evaluate(
            "el => el.getBoundingClientRect().left"
        )
        assert content_left <= 57  # свёрнутая панель
        sidebar = page.locator(".sidebar")
        sidebar.hover()
        page.wait_for_function("document.querySelector('.sidebar').dataset.state === 'expanded'")
        pin = page.locator(".sidebar__pin")
        assert pin.is_enabled()
        expect(pin).to_have_attribute("aria-pressed", "false")
        pin.click()
        expect(sidebar).to_have_attribute("data-state", "pinned")
        page.wait_for_function(
            "() => document.querySelector('.sidebar').getBoundingClientRect().width >= 279"
        )
        assert abs(sidebar.bounding_box()["width"] - 280) <= 1
        # Содержимое не сдвигается: на этой ширине панель раскрыта поверх.
        assert page.locator(".app-content").evaluate("el => el.getBoundingClientRect().left") <= 57
        page.reload()
        page.wait_for_selector("article.chapter p.block")
        expect(sidebar).to_have_attribute("data-state", "pinned")
        expect(page.locator(".sidebar__label").filter(has_text="Библиотека").first).to_be_visible()
    finally:
        context.close()


@req(VD, "Подписи полосы оглавления", scenario="Полоса подписана")
def test_reader_rail_is_signed(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        rail = page.locator(".rail")
        expect(rail).to_be_visible()
        assert rail.bounding_box()["width"] <= 56 + 1
        labels = rail.locator(".rail__label")
        assert [labels.nth(0).inner_text(), labels.nth(1).inner_text()] == [
            "Оглавление",
            "Ассистент",
        ]
        for i in range(2):
            button = rail.get_by_role("button").nth(i)
            expect(button).to_have_attribute("title", ["Оглавление", "Ассистент"][i])
            assert button.bounding_box()["height"] >= 40
            # Подпись не обрезана: весь текст помещается по высоте/ширине элемента.
            clipped = labels.nth(i).evaluate(
                "el => el.scrollWidth > el.clientWidth + 1 || el.scrollHeight > el.clientHeight + 1"
            )
            assert not clipped, labels.nth(i).inner_text()
    finally:
        context.close()


# --- C04: ширина правой панели на 1024 ----------------------------------------------------


@req(VD, "Раскладка экрана чтения", scenario="Полоска справа")
@req(VD, "Раскладка экрана чтения", scenario="Закрытие полоски")
def test_side_panel_fits_1024_and_closes(browser, site):
    context, page = reader(browser)
    try:
        open_chapter(page, site)
        page.locator('.rail button[aria-label="Ассистент"]').click()
        panel = page.locator('#side-panel[data-mode="strip"]')
        panel.wait_for()
        box = panel.bounding_box()
        assert box and box["width"] <= 440 + 1, box
        # Колонка текста остаётся в мере 62–68ch и не сдвигается.
        ch = page.evaluate(
            "() => { const el = document.createElement('span');"
            " el.style.cssText = 'position:absolute;visibility:hidden;width:1ch;"
            "font:var(--type-read-body)';"
            " document.body.appendChild(el); const w = el.getBoundingClientRect().width;"
            " el.remove(); return w; }"
        )
        text_width = page.locator("article.chapter").evaluate(
            "el => el.getBoundingClientRect().width"
        )
        assert 62 * ch - 1 <= text_width <= 68 * ch + 1, text_width / ch
        assert page.evaluate("document.documentElement.scrollWidth") <= 1024
        panel.locator(".side-panel__collapse").click()
        page.wait_for_selector(".side-panel__strip")
    finally:
        context.close()
