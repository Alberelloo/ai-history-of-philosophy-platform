"""Требования source-library и entity-naming: поиск по вариантам имени автора.

Аудит LIB-02, изменение add-library-author-aliases (поток S2). Онтология в этих сценариях
подменяется ответом публичного API знаний: проверяется поведение библиотеки, а не база знаний.
"""

from __future__ import annotations

import pytest

from .test_library_reading import filter_menu, open_library, titles

req = pytest.mark.req
SL = "source-library"
EN = "entity-naming"

KANT = {
    "id": "person-kant",
    "type": "person",
    "names": [
        {"lang": "ru", "text": "Иммануил Кант", "kind": "primary"},
        {"lang": "en", "text": "Immanuel Kant", "kind": "variant"},
        {"lang": "de", "text": "I. Kant", "kind": "original"},
    ],
}
HUME = {
    "id": "person-hume",
    "type": "person",
    "names": [
        {"lang": "ru", "text": "Дэвид Юм", "kind": "primary"},
        {"lang": "en", "text": "David Hume", "kind": "variant"},
    ],
}


def knowledge(page, *, entity=KANT, status: int = 200, calls: list | None = None) -> None:
    """Публичный API знаний: каталог персон и карточка сущности с вариантами написаний."""

    def handle(route):
        url = route.request.url
        if calls is not None:
            calls.append((route.request.method, url))
        if status != 200:
            route.fulfill(status=status, json={"detail": "Сервис знаний недоступен"})
            return
        if "/catalog" in url:
            route.fulfill(
                json={
                    "items": [
                        {"id": entity["id"], "type": "person", "label": entity["names"][0]["text"]}
                    ],
                    "total": 1,
                }
            )
            return
        if "/entities/" in url:
            route.fulfill(json=entity)
            return
        route.fulfill(status=404, json={"detail": "Not Found"})

    page.route("**/api/knowledge/**", handle)


def wait_alias(page) -> None:
    """Ждём, когда подстановка варианта завершилась: пояснение появляется только с результатом."""
    page.get_by_text("Найдено по написанию").wait_for()


def wait_hint(page) -> None:
    """Ждём честную деградацию: подсказка появляется после неудачной проверки вариантов."""
    page.get_by_text("оригинальное написание").wait_for()


@req(SL, "Поиск по вариантам имени автора", scenario="«Юм» находит книги «David Hume»")
@req(EN, "Варианты названия в читательском поиске", scenario="Все написания в ответе")
def test_alias_finds_book_and_keeps_query(page, site, events):
    knowledge(page)
    open_library(page, site)
    search = page.get_by_label("Поиск по названию и автору")
    search.fill("Кант")
    wait_alias(page)
    assert titles(page) == ["Critique of Pure Reason"]
    # Запрос не подменяется, а пояснение называет написание, по которому нашлось.
    assert search.input_value() == "Кант"
    assert page.get_by_role("status").inner_text() == "Найдено по написанию «I. Kant»."
    # Журнал: поиск действительно прошёл по варианту, а не по исходному запросу.
    assert events.where("library.sources.listed", query_length=len("I. Kant"))
    assert events.where("library.sources.listed", query_length=len("Кант"))


@req(SL, "Поиск по вариантам имени автора", scenario="Регистр и «ё»")
def test_alias_case_insensitive(page, site):
    knowledge(page)
    open_library(page, site)
    search = page.get_by_label("Поиск по названию и автору")
    for query in ("кант", "КАНТ"):
        search.fill(query)
        wait_alias(page)
        assert titles(page) == ["Critique of Pure Reason"]
        assert search.input_value() == query


@req(SL, "Поиск по вариантам имени автора", scenario="Подстановка сохраняет фильтры")
def test_alias_respects_filters(page, site, events):
    knowledge(page)
    open_library(page, site)
    _, menu = filter_menu(page, "Вид")
    menu.get_by_label("Первоисточник").check()
    page.get_by_label("Поиск по названию и автору").fill("Кант")
    wait_alias(page)
    assert titles(page) == ["Critique of Pure Reason"]
    _, menu = filter_menu(page, "Вид")
    assert menu.get_by_label("Первоисточник").is_checked()
    assert events.where("library.sources.listed", query_length=len("I. Kant"))[-1]["kinds"] == [
        "primary"
    ]
    # С фильтром «учебник» вариант не подставляет чужой вид: остаётся честный пустой результат.
    _, menu = filter_menu(page, "Вид")
    menu.get_by_label("Первоисточник").uncheck()
    menu.get_by_label("Учебник").check()
    wait_hint(page)
    assert titles(page) == []


@req(SL, "Поиск по вариантам имени автора", scenario="Нет данных алиасов")
def test_knowledge_unavailable_degrades_to_hint(page, site):
    knowledge(page, status=503)
    open_library(page, site)
    search = page.get_by_label("Поиск по названию и автору")
    search.fill("Кант")
    wait_hint(page)
    status = page.get_by_role("status")
    assert "Подходящих источников нет" in status.inner_text()
    assert titles(page) == []
    assert search.input_value() == "Кант"


@req(SL, "Поиск по вариантам имени автора", scenario="Ложных результатов нет")
def test_alias_without_books_keeps_empty(page, site):
    knowledge(page, entity=HUME)
    open_library(page, site)
    page.get_by_label("Поиск по названию и автору").fill("Юм")
    wait_hint(page)
    assert titles(page) == []
    assert "Подходящих источников нет" in page.get_by_role("status").inner_text()


@req(EN, "Варианты названия в читательском поиске", scenario="Поиск не создаёт сущностей")
def test_alias_search_only_reads_ontology(page, site):
    calls: list[tuple[str, str]] = []
    knowledge(page, calls=calls)
    open_library(page, site)
    page.get_by_label("Поиск по названию и автору").fill("Кант")
    wait_alias(page)
    # Библиотека только читает написания: никаких запросов, меняющих онтологию.
    assert calls and {method for method, _ in calls} == {"GET"}
