"""Требования source-library: стартовый блок, счётчик, порядок и подсказка лицензии.

Аудит LIB-03 и LIB-05, изменение add-library-start-block (поток S2).
"""

from __future__ import annotations

import pytest

from .test_library_reading import filter_menu, open_library, titles

req = pytest.mark.req
SL = "source-library"


def found(page) -> str:
    return page.locator("[data-testid=library-found]").inner_text()


def lesson(page):
    return page.locator(".library-start")


def sorted_ru(page, values: list[str]) -> bool:
    """Порядок по правилам русской сортировки браузера — тест не повторяет ICU в Python."""
    return page.evaluate(
        """values => {
            const compare = new Intl.Collator('ru').compare;
            return values.every((value, i) => i === 0 || compare(values[i - 1], value) <= 0);
        }""",
        values,
    )


def field_values(page, selector: str) -> list:
    return page.evaluate(
        """selector => [...document.querySelectorAll(selector)].map(el => {
            const year = el.querySelector('dd.num');
            return year ? year.textContent.trim() : '';
        })""",
        selector,
    )


def authors(page) -> list[str]:
    return page.evaluate(
        """() => [...document.querySelectorAll('.source')]
            .map(el => el.querySelector('dd')?.textContent.trim() ?? '')"""
    )


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Первый экран без фильтров")
def test_start_block_counter_and_feed(page, site, events):
    open_library(page, site)
    block = lesson(page)
    assert block.is_visible()
    text = block.inner_text()
    assert "Начните здесь" in text
    assert "История теории познания" in text and "учебник по умолчанию" in text
    assert found(page) == "Найдено: 3"
    assert len(titles(page)) == 3
    assert events.of("library.sources.listed")[-1]["count"] == 3


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Второй книгой — первоисточник")
def test_start_block_offers_textbook_and_primary(page, site):
    open_library(page, site)
    text = lesson(page).inner_text()
    assert "История теории познания" in text and "Critique of Pure Reason" in text
    assert "первоисточник — аргумент в оригинале" in text
    # Больше двух книг в подсказке нет.
    assert lesson(page).get_by_role("button").count() == 2


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Поиск скрывает стартовый блок")
def test_start_block_hidden_by_search_and_filter(page, site):
    open_library(page, site)
    page.get_by_label("Поиск по названию и автору").fill("kant")
    page.wait_for_function("document.querySelectorAll('.source').length === 1")
    assert lesson(page).count() == 0
    assert found(page) == "Найдено: 1"
    page.get_by_label("Поиск по названию и автору").fill("")
    page.wait_for_function("document.querySelectorAll('.source').length === 3")
    assert lesson(page).is_visible()
    _, menu = filter_menu(page, "Вид")
    menu.get_by_label("Учебник").check()
    page.wait_for_function("document.querySelectorAll('.source').length === 1")
    assert lesson(page).count() == 0


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Счётчик после фильтра")
def test_counter_after_filter(page, site, events):
    open_library(page, site)
    _, menu = filter_menu(page, "Вид")
    menu.get_by_label("Первоисточник").check()
    page.wait_for_function("document.querySelectorAll('.source').length === 1")
    assert titles(page) == ["Critique of Pure Reason"]
    assert found(page) == "Найдено: 1"
    # Счётчик отражает доставленный список, а не число карточек до фильтра.
    assert events.of("library.sources.listed")[-1]["count"] == 1


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Порядок по году")
def test_sort_by_year(page, site):
    open_library(page, site)
    page.get_by_role("group", name="Сортировка").get_by_role("button", name="по году").click()
    assert titles(page) == [
        "Critique of Pure Reason",
        "История теории познания",
        "Философский словарь",
    ]
    years = field_values(page, ".source")
    assert years[:2] == ["1781", "1950"]
    assert years[2] == "не указано"  # без года — в конце


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Порядок по автору")
def test_sort_by_author(page, site):
    open_library(page, site)
    page.get_by_role("group", name="Сортировка").get_by_role("button", name="по автору").click()
    order = authors(page)
    assert sorted_ru(page, order), order
    assert "Коллектив авторов" in order
    # Сортировка по названию возвращает прежний порядок.
    page.get_by_role("group", name="Сортировка").get_by_role("button", name="по названию").click()
    assert sorted_ru(page, titles(page)), titles(page)


@req(SL, "Стартовый блок, счётчик и порядок", scenario="Порядок не сбрасывает выборку")
def test_sort_keeps_search_and_filters(page, site):
    open_library(page, site)
    _, menu = filter_menu(page, "Вид")
    menu.get_by_label("Первоисточник").check()
    page.get_by_label("Поиск по названию и автору").fill("kant")
    page.wait_for_function("document.querySelectorAll('.source').length === 1")
    page.get_by_role("group", name="Сортировка").get_by_role("button", name="по году").click()
    assert page.get_by_label("Поиск по названию и автору").input_value() == "kant"
    assert titles(page) == ["Critique of Pure Reason"]
    _, menu = filter_menu(page, "Вид")
    assert menu.get_by_label("Первоисточник").is_checked()


@req(SL, "Подсказка лицензии", scenario="Лицензия в подсказке")
def test_license_tooltip_and_details(page, site):
    open_library(page, site)
    card = page.locator(".source", has_text="Философский словарь")
    button = card.get_by_role("button", name="Общественное достояние")
    assert (
        button.get_attribute("title")
        == "Общественное достояние — https://example.org/public-domain"
    )
    button.click()
    link = card.get_by_role("link", name="текст лицензии")
    assert link.get_attribute("href") == "https://example.org/public-domain"


@req(SL, "Подсказка лицензии", scenario="Язык и вид одной строкой")
def test_language_and_kind_in_one_field(page, site):
    open_library(page, site)
    card = page.locator(".source", has_text="Философский словарь")
    assert card.locator("dt").all_inner_texts() == ["Автор", "Год", "Язык и вид", "Лицензия"]
    field = card.locator("dd").nth(2).inner_text()
    assert "русский" in field and "Справочное издание" in field
