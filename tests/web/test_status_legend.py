"""Единая шкала и легенда пометок (unify-knowledge-status-legend, C01).

Справка `/help/marks` — единственная: шкала из четырёх отметок в порядке
``verified, sourced, generated, disputed``, правило «модель предлагает — код проверяет»
и смысл фильтра «Только проверенные». Тексты легенды карточки совпадают с текстами справки.
Серверного якоря у справки нет: это интерфейсный результат без клиентского журнала.
"""

from __future__ import annotations

import re
from urllib.parse import quote

import pytest
from playwright.sync_api import expect

from ..helpers import reader_context
from . import card_world as cw

req = pytest.mark.req
VD = "visual-design"
VD_REQ = "Единая шкала и легенда пометок"
EC = "entity-cards"
MARK = "Природа каждой строки"
SERVED = "knowledge.card.served"
CARD = re.compile(r"/api/knowledge/v1/entities/[^/]+/card")
CATALOG = "**/api/knowledge/v1/catalog*"

RU_LABELS = ["Проверено", "По источникам", "Сгенерировано", "Спорно"]
RU_HINTS = [
    "подтверждено человеком после проверки источников",
    "есть в источниках, человек не проверял",
    "достроено моделью, не проверено",
    "источники расходятся",
]
EN_LABELS = ["Verified", "From sources", "Generated", "Disputed"]
CYRILLIC = re.compile(r"[А-Яа-яЁё]")


def marks(page) -> list[str]:
    return page.locator("[data-status-legend] [data-mark]").evaluate_all(
        "els => els.map(e => e.dataset.mark)"
    )


def legend_texts(page) -> dict[str, tuple[str, str]]:
    """Отметка → (название, описание) из единственной легенды страницы."""
    found: dict[str, tuple[str, str]] = {}
    for item in page.locator("[data-status-legend] [data-mark]").all():
        mark = item.get_attribute("data-mark")
        label = item.locator(".pg-status-legend__label").inner_text()
        hint = item.locator(".pg-status-legend__hint").inner_text()
        found[mark] = (label, hint)
    return found


@req(VD, VD_REQ, scenario="Справка пометок")
def test_status_help_scale(page, site):
    errors: list[str] = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    knowledge_requests: list[str] = []
    page.on(
        "request", lambda r: knowledge_requests.append(r.url) if "/api/knowledge" in r.url else None
    )

    page.set_viewport_size({"width": 1024, "height": 576})
    page.goto(f"{site.url}/help/marks")

    expect(page.locator("[data-status-help]")).to_have_count(1)
    legend = page.locator("[data-status-legend]")
    expect(legend).to_have_count(1)
    expect(legend.locator("[data-mark]")).to_have_count(4)
    assert marks(page) == ["verified", "sourced", "generated", "disputed"]
    assert legend.locator(".pg-status-legend__label").all_inner_texts() == RU_LABELS
    assert legend.locator(".pg-status-legend__hint").all_inner_texts() == RU_HINTS

    expect(page.locator("[data-status-help-principle]")).to_contain_text(
        "Модель предлагает — код проверяет"
    )
    expect(page.locator("[data-status-help-only-verified]")).to_contain_text(
        "Скрывает только сгенерированное"
    )
    expect(page.locator("[data-status-help-only-verified]")).to_contain_text(
        "«по источникам» остаются"
    )
    # Одна справка: внутри неё нет ссылки на себя, второй легенды нет.
    expect(page.locator("[data-status-help-link]")).to_have_count(0)
    expect(page.locator("[data-status-legend]")).to_have_count(1)
    assert knowledge_requests == [], knowledge_requests
    assert errors == [], errors
    assert page.evaluate(
        "document.documentElement.scrollWidth <= document.documentElement.clientWidth"
    ), "горизонтальная прокрутка на 1024×576"


@req(VD, VD_REQ, scenario="Английский интерфейс")
def test_status_help_english(browser, site):
    context = reader_context(browser, locale="en-US")
    page = context.new_page()
    try:
        page.goto(f"{site.url}/help/marks")
        expect(page.locator("[data-status-help]")).to_have_count(1)
        assert marks(page) == ["verified", "sourced", "generated", "disputed"]
        labels = page.locator(".pg-status-legend__label").all_inner_texts()
        assert labels == EN_LABELS
        expect(page.locator("[data-status-help-only-verified]")).to_contain_text(
            "Hides generated links only"
        )
        help_text = page.locator("[data-status-help]").inner_text()
        assert not CYRILLIC.search(help_text), help_text
    finally:
        context.close()


@req(
    VD,
    VD_REQ,
    scenario="Один набор текстов",
    invariant="описания пометок совпадают в карточке и справке",
)
@req(EC, MARK, scenario="Одна легенда")
def test_card_legend_uses_help_texts(knowledge_context, knowledge_stack, events):
    cw.kant(knowledge_stack.world, knowledge_stack)
    page = knowledge_context(1920, 1080).new_page()
    page.set_default_timeout(8000)

    page.goto(f"{knowledge_stack.url}/help/marks")
    help_texts = legend_texts(page)
    assert set(help_texts) == {"verified", "sourced", "generated", "disputed"}

    with page.expect_response(CATALOG):
        page.goto(f"{knowledge_stack.url}/reference?q={quote('Иммануил Кант')}")
    page.locator('.reference__list[aria-busy="false"]').wait_for()
    item = page.locator(".reference-item:not(.reference-item--placeholder)").filter(
        has=page.locator(".reference-item__name", has_text=re.compile("^Иммануил Кант$"))
    )
    with page.expect_response(CARD) as response:
        item.locator(".reference-item__open").click()

    panel = page.locator("aside#side-panel")
    panel.locator("h3.pg-entity-head__name", has_text="Иммануил Кант").wait_for()
    legend = panel.locator("[data-card-legend]")
    expect(legend).to_have_count(1)
    card_marks = legend.locator("[data-legend]").evaluate_all(
        "els => els.map(e => e.dataset.legend)"
    )
    assert card_marks == ["verified", "sourced", "generated", "disputed"], card_marks
    for entry in legend.locator("[data-legend]").all():
        mark = entry.get_attribute("data-legend")
        label = entry.locator(".card-legend__label").inner_text()
        hint = entry.locator(".card-legend__hint").inner_text()
        # В карточке описание идёт после длинного тире; сравниваем сам текст.
        hint = re.sub(r"^\s*—\s*", "", hint).strip()
        assert (label, hint) == help_texts[mark], (mark, label, hint, help_texts[mark])

    body = panel.locator(".pg-panel__body").inner_text()
    assert "по источникам распространённое мнение" not in body.casefold()

    rid = response.value.headers.get("x-request-id")
    assert rid
    assert len(events.where(SERVED, request_id=rid)) == 1
