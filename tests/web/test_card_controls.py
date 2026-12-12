"""C13 refine-card-controls: действия по типу, фильтр строк и компактная заглушка портрета.

Сценарии браузера по дельте ``openspec/changes/refine-card-controls`` (MODIFIED
``entity-cards`` «Разделы карточки по типу», «Пустые разделы», «Карточка персоны»).
Стенд — ``knowledge_stack``; карточка открывается из справочника.
"""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect

from . import card_world as cw
from .test_card_content import card_requests, open_card, panel, served

req = pytest.mark.req
EC = "entity-cards"


def storage_script(*, textbook: str | None = None) -> str:
    """Настройки читателя до загрузки страницы: выбранный учебник, генерация включена."""
    current = (
        f's.currentSource = "{textbook}";'
        f' s.openSources = [{{ id: "{textbook}", openedAt: Date.now() }}];'
        if textbook
        else ""
    )
    return f"""
(() => {{
  const k = 'philograph:v4';
  let s = {{}};
  try {{ s = JSON.parse(localStorage.getItem(k) || '{{}}'); }} catch (e) {{}}
  s.version = 4;
  s.notice = '2026-12';
  s.settings = Object.assign({{}}, s.settings || {{}}, {{ generation: true }});
  {current}
  localStorage.setItem(k, JSON.stringify(s));
}})();
"""


def open_with_storage(
    make, stack, label: str, *, textbook: str | None = None, width=1440, height=900
):
    context = make(width, height)
    context.add_init_script(storage_script(textbook=textbook))
    page = context.new_page()
    page.set_default_timeout(8000)
    return open_card(make, stack, label, page=page)


# --- Действия по типу ----------------------------------------------------------------------


@req(EC, "Разделы карточки по типу", scenario="Действия места")
def test_place_actions_are_map_and_residents(knowledge_context, knowledge_stack, events):
    world = knowledge_stack.world
    amsterdam = cw.place(world, "Амстердам", 52.37, 4.90)
    locke = world.person("Джон Локк", "1632", "1704")
    spinoza = world.person("Бенедикт Спиноза", "1632", "1677")
    cw.lived(world, locke, amsterdam, "activity", status="verified")
    cw.lived(world, spinoza, amsterdam, "residence")
    event = world.thing("event", "Издание трактата")
    cw.add(world, event, "happened_in", obj=amsterdam, attributions=cw.src(), status="verified")

    page, response = open_with_storage(knowledge_context, knowledge_stack, "Амстердам")
    data = response.json()
    assert [a["code"] for a in data["actions"]] == ["map", "residents"]
    card = panel(page)
    expect(card.locator("[data-card-action]")).to_have_count(2)
    expect(card.locator("[data-card-action=map]")).to_contain_text("На карте")
    expect(card.locator("[data-card-action=residents]")).to_contain_text("Кто здесь жил")
    expect(card.locator("[data-card-action=polemic]")).to_have_count(0)
    expect(card.locator("[data-card-action=context]")).to_have_count(0)
    expect(card.locator("[data-section=residents]")).to_be_visible()

    # «Кто здесь жил» раскрывает раздел без нового запроса карточки.
    before = card_requests(knowledge_stack)
    card.locator("[data-card-action=residents]").click()
    expect(card.locator("[data-section=residents]")).to_be_visible()
    assert card_requests(knowledge_stack) == before
    served(events, response, type="place")


@req(EC, "Разделы карточки по типу", scenario="Действия идеи")
def test_idea_actions_open_graph_recipe(knowledge_context, knowledge_stack, events):
    world = knowledge_stack.world
    causality = world.thing("concept", "Причинность")
    cw.add(
        world, causality, "definition", value="Связь причины и следствия.", attributions=cw.src()
    )

    page, response = open_with_storage(knowledge_context, knowledge_stack, "Причинность")
    data = response.json()
    codes = [a["code"] for a in data["actions"]]
    assert codes == [r["code"] for r in data["recipes"]]
    card = panel(page)
    expect(card.locator("[data-card-action]")).to_have_count(len(codes))
    card.locator(f"[data-card-action={codes[0]}]").click()
    page.wait_for_url(re.compile(r"/graph/.*recipe="))
    assert f"recipe={codes[0]}" in page.url
    served(events, response, type="concept")


# --- Фильтр строк --------------------------------------------------------------------------


def definitions(world, stack, *, n: int, r: int) -> str:
    concept = world.thing("concept", "Причинность")
    for i in range(n):
        cw.add(
            world,
            concept,
            "definition",
            value=f"Определение {i + 1} из выбранного учебника.",
            attributions=cw.src(stack.textbooks["N"]),
            status="verified",
        )
    for i in range(r):
        cw.add(
            world,
            concept,
            "definition",
            value=f"Определение {i + 1} из другого источника.",
            attributions=cw.src("s_other"),
            status="verified",
        )
    return concept


@req(EC, "Пустые разделы", scenario="Фильтр скрыл все строки")
def test_filter_shows_only_missing_rows(knowledge_context, knowledge_stack, events):
    world = knowledge_stack.world
    definitions(world, knowledge_stack, n=1, r=1)
    page, response = open_with_storage(
        knowledge_context, knowledge_stack, "Причинность", textbook=knowledge_stack.textbooks["N"]
    )
    card = panel(page)
    expect(card.locator("[data-card-filter-hint]")).to_contain_text("Фильтр строк")
    expect(card.locator(".card-row", has_text="Определение 1 из другого источника")).to_be_visible()

    card.get_by_text("Показывать только то, чего нет в учебнике").click()
    expect(card.locator(".card-row", has_text="Определение 1 из другого источника")).to_be_visible()
    expect(
        card.locator(".card-row", has_text="Определение 1 из выбранного учебника")
    ).to_have_count(0)
    expect(card.locator("[data-card-filtered-empty]")).to_have_count(0)
    served(events, response, type="concept")


@req(EC, "Пустые разделы", scenario="Фильтр скрыл все строки")
def test_filter_hiding_everything_is_honest(knowledge_context, knowledge_stack, events):
    world = knowledge_stack.world
    definitions(world, knowledge_stack, n=2, r=0)
    page, response = open_with_storage(
        knowledge_context, knowledge_stack, "Причинность", textbook=knowledge_stack.textbooks["N"]
    )
    card = panel(page)
    before = card_requests(knowledge_stack)
    card.get_by_text("Показывать только то, чего нет в учебнике").click()
    empty = card.locator("[data-card-filtered-empty]")
    expect(empty).to_be_visible()
    expect(empty).to_contain_text("есть все строки")
    expect(card.locator("[data-section=definitions]")).to_have_count(0)
    # Тело карточки не пустое и новых запросов нет.
    assert card.locator(".pg-panel__body").inner_text().strip()
    assert card_requests(knowledge_stack) == before
    served(events, response, type="concept")


# --- Компактная заглушка портрета ----------------------------------------------------------


@req(EC, "Карточка персоны", scenario="Компактная заглушка портрета")
def test_compact_portrait_placeholder(knowledge_context, knowledge_stack, events):
    world = knowledge_stack.world
    locke = world.person("Джон Локк", "1632", "1704")
    cw.add(
        world, locke, "person_role", value="philosopher", attributions=cw.src(), status="verified"
    )

    page, response = open_with_storage(knowledge_context, knowledge_stack, "Джон Локк")
    card = panel(page)
    placeholder = card.locator("[data-card-portrait=empty]")
    expect(placeholder).to_be_visible()
    expect(placeholder).to_contain_text("Изображений нет")
    height = placeholder.evaluate("el => el.getBoundingClientRect().height")
    assert height <= 48, height
    expect(card.locator(".pg-portrait-gallery")).to_have_count(0)
    served(events, response, type="person")
