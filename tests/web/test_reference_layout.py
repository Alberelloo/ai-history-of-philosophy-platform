"""entity-catalog / visual-design: раскладка строк и фильтров справочника.

Тесты по дельте ``openspec/changes/improve-reference-filters``. Стенд — ``knowledge_stack``;
размеры 1024×576 и 1920×1080.
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from .test_reference import item, loaded, open_page

req = pytest.mark.req
EC = "entity-catalog"
VD = "visual-design"
PAGE = "Страница справочника"
FILTERS = "Фильтры справочника"


@req(EC, FILTERS, scenario="Группа названа по составу")
def test_group_named_by_composition(knowledge_context, knowledge_stack):
    knowledge_stack.world.base()
    page = open_page(knowledge_context, knowledge_stack)
    loaded(page)
    ideas = page.locator(".reference__type[data-group='ideas']")
    expect(ideas).to_contain_text("Понятия, учения, позиции")
    assert "Понятие" in (ideas.get_attribute("title") or "")
    term = page.locator(".reference__type[data-group='term']")
    assert "Термин" in (term.get_attribute("title") or "")


@req(VD, "Раскладка без наложений", scenario="Группы справочника на 1024")
def test_groups_wrap_at_1024(knowledge_context, knowledge_stack):
    knowledge_stack.world.base()
    page = open_page(knowledge_context, knowledge_stack, width=1024, height=576)
    loaded(page)
    row = page.locator(".reference__types-row")
    # Все группы видны, ряд переносится; прокрутки и обрезки нет.
    expect(row.locator(".reference__type")).to_have_count(9)
    assert page.locator(".reference__scroll").count() == 0
    assert row.evaluate("el => el.scrollWidth <= el.clientWidth + 1")
    heights = row.evaluate(
        """el => Array.from(el.querySelectorAll('.reference__type'))
            .map(b => Math.round(b.getBoundingClientRect().top))"""
    )
    assert len(set(heights)) > 1, "ряд групп должен переноситься на несколько строк"
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")


@req(EC, PAGE, scenario="Узкое окно — группы и подпись карты")
def test_map_action_labelled_at_1024(knowledge_context, knowledge_stack):
    knowledge_stack.world.base()
    page = open_page(knowledge_context, knowledge_stack, width=1024, height=576)
    loaded(page)
    kant_item = item(page, "Иммануил Кант")
    map_text = kant_item.locator(".reference-item__map-text")
    expect(map_text).to_be_visible()
    expect(map_text).to_have_text("На карте")


@req(EC, PAGE, scenario="Строка записи")
def test_row_has_one_epoch_and_no_duplicate(knowledge_context, knowledge_stack):
    knowledge_stack.world.base()
    page = open_page(knowledge_context, knowledge_stack)
    loaded(page)
    kant_item = item(page, "Иммануил Кант")
    # Эпоха — одна ссылка справа; в мета-строке её нет.
    expect(kant_item.locator(".reference-item__epochs a")).to_have_count(1)
    assert "Просвещение" not in kant_item.locator(".reference-item__meta").inner_text()
    expect(kant_item.locator(".reference-item__epochs a")).to_contain_text("Просвещение")


@req(EC, PAGE, scenario="Строка записи")
def test_summary_is_one_line(knowledge_context, knowledge_stack):
    w = knowledge_stack.world.base()
    knowledge_stack.world.describe(
        w["kant"],
        "Очень длинное описание персоны, которое не должно растягивать строку списка на "
        "несколько строк, потому что читателю нужен ровный список без скачущей высоты.",
    )
    page = open_page(knowledge_context, knowledge_stack)
    loaded(page)
    text = item(page, "Иммануил Кант").locator(".reference-item__text")
    assert text.evaluate("el => getComputedStyle(el).webkitLineClamp") == "1"
    assert text.evaluate("el => el.scrollHeight") > text.evaluate("el => el.clientHeight")
