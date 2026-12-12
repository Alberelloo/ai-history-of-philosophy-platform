"""Список источников под ответом ассистента (assistant-dialog «Список источников под ответом»).

Проверяется клиент: склейка ссылок на один абзац, нумерация, книга/глава/фрагмент/ссылка,
обрезка фрагмента с «…» и счётчик «найдено / использовано».
"""

from __future__ import annotations

import pytest
from playwright.sync_api import expect

from ..assistant.browser import (
    DONE,
    AskStub,
    answer,
    ask,
    cite,
    fragment,
    ndjson,
    open_assistant,
    panel,
)

req = pytest.mark.req
AD = "assistant-dialog"

BOOK = "История теории познания"
CHAPTER = "Глава 1. Опыт"


def open_reading(page, site) -> None:
    page.goto(f"{site.url}/read/{site.ids['textbook']}")
    page.wait_for_selector("article.chapter p.block")


@req(AD, "Список источников под ответом", scenario="Список под ответом")
@req(AD, "Список источников под ответом", scenario="Один абзац — одна строка")
def test_sources_list_merges_paragraphs_and_numbers_citations(page, site):
    source = site.ids["textbook"]
    paragraphs = site.paragraphs("textbook")
    chapter_id, first_paragraph, first_text = paragraphs[0]
    _, second_paragraph, second_text = paragraphs[1]
    long_text = (second_text + " ") * 12

    stub = AskStub(page).reply(
        answer(
            fragment(
                "Первый фрагмент.",
                cite(
                    source,
                    chapter_id,
                    first_paragraph,
                    source_title=BOOK,
                    chapter_title=CHAPTER,
                    paragraph_start=first_text,
                ),
            ),
            fragment(
                "Второй фрагмент.",
                cite(
                    source,
                    chapter_id,
                    second_paragraph,
                    source_title=BOOK,
                    chapter_title=CHAPTER,
                    paragraph_start=long_text,
                ),
                cite(
                    source,
                    chapter_id,
                    first_paragraph,
                    source_title=BOOK,
                    chapter_title=CHAPTER,
                    paragraph_start=first_text,
                ),
            ),
        )
    )
    open_reading(page, site)
    open_assistant(page)
    ask(panel(page), "Что такое опыт?")

    box = panel(page).locator(".answer-sources")
    box.wait_for()
    rows = box.locator(".answer-sources__item")
    assert rows.count() == 2  # один абзац — одна строка, хотя ссылок три
    expect(box.locator(".answer-sources__count")).to_have_text("Найдено 2, использовано 2")

    # Нумерация ссылок в тексте — та же, что у строк списка.
    numbers = [node.inner_text() for node in panel(page).locator(".turn .answer .citation").all()]
    assert numbers == ["1", "2", "1"], numbers

    first = rows.nth(0)
    text = first.inner_text()
    assert BOOK in text and CHAPTER in text
    expect(first.locator(".answer-sources__num")).to_have_text("1")
    href = first.locator("a").get_attribute("href")
    assert href == f"/read/{source}/{chapter_id}#p-{first_paragraph}", href
    assert stub.requests, "запрос ушёл"

    # Фрагмент обрезан по границе слова и заканчивается «…»; полный — в подсказке ссылки.
    snippet = rows.nth(1).locator(".answer-sources__snippet")
    snippet_text = snippet.inner_text()
    assert snippet_text.endswith("…"), snippet_text[-40:]
    assert len(snippet_text) <= 161, len(snippet_text)
    title = rows.nth(1).locator("a").get_attribute("title")
    assert title and BOOK in title and CHAPTER in title, title


@req(AD, "Список источников под ответом", scenario="Счётчик найденного и использованного")
def test_sources_counter_shows_found_and_used(page, site):
    source = site.ids["textbook"]
    chapter_id, paragraph, text = site.paragraphs("textbook")[0]
    stub = AskStub(page).reply(
        ndjson(
            {"type": "stage", "name": "searching"},
            {"type": "stage", "name": "composing", "found": 15},
            fragment(
                "Ответ по одному абзацу.",
                cite(
                    source,
                    chapter_id,
                    paragraph,
                    source_title=BOOK,
                    chapter_title=CHAPTER,
                    paragraph_start=text,
                ),
            ),
            DONE,
        )
    )
    open_reading(page, site)
    open_assistant(page)
    ask(panel(page), "Что такое опыт?")

    box = panel(page).locator(".answer-sources")
    box.wait_for()
    expect(box.locator(".answer-sources__count")).to_have_text("Найдено 15, использовано 1")
    count = box.locator(".answer-sources__count")
    assert count.get_attribute("data-found") == "15"
    assert count.get_attribute("data-used") == "1"
    # Строка итога больше не выдаёт найденное за использованное.
    summary = panel(page).locator(".assistant__summary").inner_text()
    assert "абзацев из библиотеки" not in summary
    assert stub.requests


@req(AD, "Список источников под ответом")
def test_no_sources_block_without_citations(page, site):
    AskStub(page).reply(answer(fragment("Ответ без опоры на источники.", grounded=False)))
    open_reading(page, site)
    open_assistant(page)
    ask(panel(page), "Что такое опыт?")
    panel(page).locator(".fragment").first.wait_for()
    assert panel(page).locator(".answer-sources").count() == 0
