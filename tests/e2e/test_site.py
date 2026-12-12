"""Сквозные сценарии: читатель проходит по живому сайту, тест проверяет экран и журналы."""

from __future__ import annotations

import json

import httpx
import pytest

from ..helpers import sidenav, via_sidebar
from .conftest import reader_context, wait_logs

req = pytest.mark.req
TEXTBOOK = "Теория познания: демонстрационный учебник"
pytestmark = pytest.mark.e2e


def open_textbook(page, stack):
    page.goto(stack.url + "/")
    page.locator(".source", has_text=TEXTBOOK).get_by_role("button", name="Читать").click()
    page.wait_for_selector("h1:text('Глава 1. Опыт и врождённые идеи')")


@req("source-library", "Поиск по названию и автору")
@req("source-library", "Фильтр по виду источника")
def test_library_search_filter_and_choose(page, stack):
    page.goto(stack.url + "/")
    page.wait_for_selector(".source")
    assert page.locator(".source").count() == 2
    page.get_by_label("Поиск по названию и автору").fill("демонстрац")
    page.wait_for_function("document.querySelectorAll('.source').length === 1")
    assert page.locator(".source h2").inner_text() == TEXTBOOK
    page.get_by_label("Поиск по названию и автору").fill("")
    page.get_by_role("main").get_by_role("button", name="Вид").click()
    page.get_by_label("Первоисточник").check()
    page.wait_for_selector(".source h2:text('Empiricism: a demonstration reader')")
    page.wait_for_function("document.querySelectorAll('.source').length === 1")
    page.get_by_label("Учебник").check()  # два вида через шлюз: оба источника
    page.wait_for_function("document.querySelectorAll('.source').length === 2")
    page.get_by_role("button", name="Сбросить поиск и фильтры").first.click()
    page.wait_for_function("document.querySelectorAll('.source').length === 2")
    textbook = page.locator(".source", has_text=TEXTBOOK)
    assert "По умолчанию" in textbook.inner_text() and "Проект PhiloGraph" in textbook.inner_text()


@req("chapter-reading", "Сноски")
@req("chapter-reading", "Страницы печатного издания")
@req("chapter-reading", "Оглавление")
@req("chapter-reading", "Переход между главами")
def test_reading_journey(page, stack):
    open_textbook(page, stack)
    assert page.locator(".field-page").all_inner_texts()[:2] == ["11", "12"]
    page.locator(".note-ref").first.hover()
    assert "белой бумаге" in page.locator(".field-note").first.inner_text()
    assert (
        page.locator(".field-note a").first.get_attribute("href")
        == "https://ru.wikipedia.org/wiki/Tabula_rasa"
    )
    page.get_by_role("navigation", name="Главы").get_by_role(
        "button", name="Следующая глава"
    ).click()
    page.wait_for_selector("h1:text('Глава 2. Юм и проблема индукции')")
    toc = page.get_by_role("navigation", name="Оглавление")
    assert toc.locator("[aria-current=page]").inner_text() == "Глава 2. Юм и проблема индукции"
    toc.get_by_role("link", name="Глава 3. Ответ Канта").click()
    page.wait_for_selector("h1:text('Глава 3. Ответ Канта')")
    toc.get_by_role("link", name="Привычка и ожидание").click()
    page.wait_for_selector("h2:text('Привычка и ожидание')")


@req("chapter-reading", "Ссылка на абзац")
def test_copy_and_follow_paragraph_link(page, stack):
    open_textbook(page, stack)
    paragraph = page.locator("p.block", has_text="мрамор с прожилками")
    paragraph.hover()
    paragraph.locator(".copy-link").click()
    link = page.evaluate("navigator.clipboard.readText()")
    assert link.startswith(stack.url + "/p/")
    page.goto(stack.url + "/")
    page.goto(link)
    highlighted = page.locator("p.block.highlight")
    highlighted.wait_for()
    assert "мрамор с прожилками" in highlighted.inner_text()


@req("assistant-dialog", "Вопрос о выделенном фрагменте")
@req("answer-grounding", "Ссылки на абзацы")
@req("answer-grounding", "Пофрагментная пометка")
@req("observability", "Сквозной идентификатор запроса")
def test_assistant_on_selection_through_all_services(page, stack):
    open_textbook(page, stack)
    page.get_by_role("link", name="Глава 2. Юм и проблема индукции").click()
    page.wait_for_selector("h1:text('Глава 2. Юм и проблема индукции')")
    page.evaluate("""() => {
        const p = [...document.querySelectorAll('p.block')]
            .find(e => e.innerText.includes('проблема индукции'));
        const range = document.createRange(); range.selectNodeContents(p);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(range);
        p.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
    }""")
    page.get_by_role("button", name="Спросить ассистента").click()
    panel = page.get_by_role("complementary", name="Ассистент")
    panel.get_by_label("Вопрос ассистенту").fill("что здесь значит проблема индукции?")
    panel.get_by_role("button", name="Спросить").click()
    grounded = panel.locator(".fragment:not(.ungrounded)").first
    grounded.wait_for()
    # Фрагменты приходят потоком: ждём и второй, без опоры на источники.
    panel.locator(".fragment.ungrounded .ungrounded-mark").wait_for()
    assert panel.locator(".fragment.ungrounded").count() == 1
    grounded.locator(".citation").first.click()
    page.locator("p.block.highlight").wait_for()

    # Один и тот же идентификатор запроса у шлюза, ассистента, поиска и сервиса LLM.
    done = wait_logs(stack, "assistant", lambda e: e["event"] == "assistant.answer.completed")
    assert done and done[-1]["grounded"] >= 1
    request_id = done[-1]["request_id"]
    for service, event in (
        ("gateway", "http.request.completed"),
        ("search", "search.query.completed"),
        ("llm", "llm.call.completed"),
    ):
        assert wait_logs(
            stack,
            service,
            lambda e, ev=event: e["event"] == ev and e.get("request_id") == request_id,
        ), (service, event)


@req("service-runtime", "Взаимодействие только через интерфейсы сервисов")
def test_internal_interfaces_hidden_behind_gateway(stack):
    response = httpx.get(stack.url + "/api/v1/internal/published")
    assert response.status_code == 404
    assert wait_logs(stack, "gateway", lambda e: e["event"] == "gateway.internal.blocked")


@req("source-library", "Учебник по умолчанию")
@req("source-library", "Запоминание выбранного источника")
def test_first_visit_and_remembered_source(browser, stack):
    context = reader_context(browser)
    page = context.new_page()
    page.goto(stack.url + "/read")
    page.wait_for_selector("h1:text('Глава 1. Опыт и врождённые идеи')")
    page.goto(stack.url + "/")
    page.locator(".source", has_text="Empiricism").get_by_role("button", name="Читать").click()
    page.wait_for_selector("p.block:has-text('blank slate')")
    page.goto(stack.url + "/read")
    page.wait_for_selector("p.block:has-text('blank slate')")
    context.close()


EMPIRICISM = "Empiricism: a demonstration reader"


def stored(page) -> dict:
    return json.loads(page.evaluate("localStorage.getItem('philograph:v4')") or "{}")


def read_from_library(page, stack, title: str, heading: str) -> None:
    page.goto(stack.url + "/")
    page.locator(".source", has_text=title).get_by_role("button", name="Читать").click()
    page.locator(".chapter h1", has_text=heading).wait_for()


@req("source-library", "Открытые книги")
def test_open_books_in_sidebar(browser, stack):
    """Открыть две книги, закрыть одну: её место чтения сохраняется."""
    context = reader_context(browser)
    page = context.new_page()
    page.set_default_timeout(15000)
    read_from_library(page, stack, TEXTBOOK, "Глава 1. Опыт и врождённые идеи")
    page.get_by_role("navigation", name="Оглавление").get_by_role(
        "link", name="Глава 2. Юм и проблема индукции"
    ).click()
    page.wait_for_selector("h1:text('Глава 2. Юм и проблема индукции')")
    read_from_library(page, stack, EMPIRICISM, "")
    empiricism = page.url.split("/read/")[1].split("/")[0]

    # Свёрнутая панель: число открытых книг, ссылка ведёт к последней открытой.
    page.mouse.move(1390, 890)  # указатель вне панели: она свёрнута
    header = page.locator(".sidebar").get_by_role("link", name="Открытые книги")
    assert page.locator(".sidebar__count").inner_text() == "2"
    assert header.get_attribute("href") == f"/read/{empiricism}"

    nav = sidenav(page)
    books = nav.get_by_role("list", name="Открытые книги").get_by_role("listitem")
    assert books.count() == 2
    texts = books.all_inner_texts()
    assert EMPIRICISM in texts[0] and TEXTBOOK in texts[1]  # новая книга — первой
    assert "Проект PhiloGraph" in texts[1]  # автор
    current = nav.locator(".sidebar__books [aria-current=page]")
    assert EMPIRICISM in current.inner_text()  # текущая отмечена

    nav.get_by_role("button", name=f"Закрыть книгу «{TEXTBOOK}»").click()
    assert books.count() == 1 and EMPIRICISM in books.first.inner_text()
    data = stored(page)
    textbook = next(k for k in data["positions"] if k != empiricism)
    assert [o["id"] for o in data["openSources"]] == [empiricism]
    assert data["positions"][textbook]["chapterId"]  # место чтения осталось
    page.mouse.move(1390, 890)  # указатель вне панели: она свёрнута
    assert page.locator(".sidebar__count").inner_text() == "1"

    # Снова открыть закрытую книгу: она на прежнем месте и снова в списке.
    read_from_library(page, stack, TEXTBOOK, "Глава 2. Юм и проблема индукции")
    assert [o["id"] for o in stored(page)["openSources"]] == [textbook, empiricism]
    # Переход из списка открытых книг: книга открывается на своём месте.
    via_sidebar(page, EMPIRICISM)
    page.wait_for_url(f"**/read/{empiricism}/**")
    page.wait_for_selector("p.block:has-text('blank slate')")
    assert stored(page)["currentSource"] == empiricism
    context.close()


@req("ontology-statements", "Реакция на изменения библиотеки")
def test_knowledge_service_receives_library_events(stack):
    received = wait_logs(
        stack,
        "knowledge",
        lambda e: e["event"] == "knowledge.library.event" and e["kind"] == "source.published",
        60,
    )
    assert len({e["event_id"] for e in received}) >= 2  # оба демо-источника


@req("entity-mentions", "Показ при чтении")
@req("entity-cards", "Карточка рядом с текстом")
@req("entity-cards", "Природа каждой строки")
@req("entity-cards", "Скорость карточки")
def test_mention_opens_card_and_navigates(page, stack):
    open_textbook(page, stack)
    page.get_by_role("link", name="Глава 3. Ответ Канта").click()
    page.wait_for_selector("h1:text('Глава 3. Ответ Канта')")
    awakening = page.locator("p.block", has_text="догматического сна")
    mention = awakening.locator(".mention", has_text="Юм")
    mention.wait_for()
    assert awakening.locator(".mention").all_inner_texts() == ["Кант", "Юм"]
    page.evaluate("window.scrollTo(0, 120)")
    scroll = page.evaluate("window.scrollY")
    mention.click()
    card = page.get_by_role("dialog", name="Карточка")
    card.locator("h3:text('Юм')").wait_for()
    assert page.evaluate("window.scrollY") == scroll  # глава не сдвигается
    assert card.locator(".card-dates").inner_text() == "1711–1776"  # тире без пробелов
    # Компактное окно: не больше двух утверждений, без переключателей источников.
    assert card.locator(".card-popup__facts .card-row").count() <= 2
    assert card.get_by_label("Только выбранный учебник").count() == 0
    # Описание дописывается потоком и помечено как сгенерированное.
    card.locator(".card-description.ungrounded").get_by_role("img", name="Сгенерировано").wait_for()
    description = card.locator(".card-description").inner_text().strip()
    assert description and "config/" not in description  # описание, а не служебный текст
    # Полная карточка — в правой панели.
    card.get_by_role("button", name="Открыть карточку").click()
    panel = page.get_by_role("complementary", name="Карточка")
    # Полная карточка персоны (redesign-entity-cards): сводка с годами, влияния двумя
    # разделами, статус строки — меткой без слов; «так считает» — только после нажатия.
    panel.locator("[data-card-summary]").wait_for()
    assert "1711–1776" in panel.locator("[data-card-summary]").inner_text()
    assert panel.locator("[data-section=influence]").count() == 0
    influence = panel.locator("[data-section=influenced_by], [data-section=influenced]").first
    influence.wait_for()
    row = influence.locator(".card-row").first
    assert "так считает" not in row.inner_text()
    mark = row.locator("button.card-mark")
    assert mark.count() == 1 and mark.get_attribute("aria-label")
    mark.click()
    assert "так считает" in row.locator(".card-row__details").inner_text()

    indexed = wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.mentions.indexed")
    assert any(e["mentions"] > 0 for e in indexed)
    served = wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.card.served")
    assert "person" in {e["type"] for e in served}
    described = wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.card.description")
    assert "generated" in {e["result"] for e in described}


@req("entity-cards", "Разделы карточки по типу")
@req("entity-mentions", "Где читать")
def test_concept_card_with_definition_and_where_to_read(page, stack):
    open_textbook(page, stack)
    page.get_by_role("link", name="Глава 2. Юм и проблема индукции").click()
    page.wait_for_selector("h1:text('Глава 2. Юм и проблема индукции')")
    page.locator("p.block", has_text="привычка ума").locator(
        ".mention", has_text="причинность"
    ).click()
    card = page.get_by_role("dialog", name="Карточка")
    card.locator("h3:text('Причинность')").wait_for()
    card.get_by_role("button", name="Открыть карточку").click()
    panel = page.get_by_role("complementary", name="Карточка")
    definitions = panel.locator("[data-section=definitions]")
    definitions.wait_for()
    assert "априорная категория рассудка" in definitions.inner_text()
    assert "так считает" not in definitions.inner_text()  # статус — меткой, слова — по нажатию
    definitions.locator("button.card-mark").first.click()
    assert "так считает: Кант" in definitions.locator(".card-row__details").first.inner_text()
    where = panel.locator("[data-section=where]")
    # По одному упоминанию в каждой главе, поэтому порядок между ними не задан.
    assert sorted(where.get_by_role("button").all_inner_texts()) == [
        "Глава 2. Юм и проблема индукции",
        "Глава 3. Ответ Канта",
    ]
    assert TEXTBOOK in where.inner_text()
    where.get_by_role("button", name="Глава 3. Ответ Канта").click()
    page.wait_for_selector("h1:text('Глава 3. Ответ Канта')")
    panel.get_by_role("button", name="Закрыть карточку").click()
    assert page.get_by_role("complementary", name="Карточка").count() == 0


@req("entity-mentions", "Показ при чтении")
def test_chapter_without_knowledge_service(browser, stack):
    context = reader_context(browser)
    page = context.new_page()
    page.route("**/api/knowledge/**", lambda route: route.abort())
    open_textbook(page, stack)
    page.get_by_role("link", name="Глава 3. Ответ Канта").click()
    page.locator("p.block", has_text="догматического сна").wait_for()
    assert page.locator(".mention").count() == 0
    assert page.get_by_role("alert").count() == 0
    context.close()


def entity_id(stack, name: str) -> str:
    found = httpx.get(stack.url + "/api/knowledge/v1/entities", params={"name": name}).json()
    return found[0]["id"]


def open_graph(page, stack, name: str, recipe: str | None = None) -> str:
    """Карта с выбранной сущностью; выбранный учебник — для переключателя источников."""
    open_textbook(page, stack)
    entity = entity_id(stack, name)
    page.goto(f"{stack.url}/graph/{entity}{f'?recipe={recipe}' if recipe else ''}")
    page.locator(".map-canvas").wait_for()
    return entity


def life(page, entity: str) -> dict:
    return page.locator(f".map-person[data-person='{entity}'] .map-person__life").bounding_box()


def pick_link(page, name: str) -> None:
    """Линия влияния на карте: фокус на цели нажатия и Enter (как с клавиатуры)."""
    page.get_by_role("button", name=name, exact=True).focus()
    page.keyboard.press("Enter")


def build_links(page) -> None:
    page.locator(".map-selected").get_by_role("button", name="Достроить связи").click()


@req("knowledge-graph", "Запрос графа")
@req("knowledge-graph", "Достройка")
@req("knowledge-graph", "Пометка достроенного")
@req("knowledge-graph", "Отложенное сохранение")
@req("knowledge-graph", "Показ графа")
@req("knowledge-graph", "Подробности связи")
@req("knowledge-graph", "Выбор на карте")
def test_genesis_graph_from_card(page, stack, tmp_path):
    open_textbook(page, stack)
    page.get_by_role("link", name="Глава 3. Ответ Канта").click()
    page.locator("p.block", has_text="догматического сна").locator(
        ".mention", has_text="Кант"
    ).click()
    card = page.get_by_role("dialog", name="Карточка")
    card.get_by_role("button", name="Генезис").click()
    # Карта раздела с выбранным Кантом: адрес — его, Юм выделен цветом учителя.
    kant, hume, locke = (entity_id(stack, n) for n in ("Кант", "Юм", "Локк"))
    page.wait_for_url(f"**/graph/{kant}*")
    page.locator(f".map-person.map-role-self[data-person='{kant}']").wait_for()
    assert page.locator("h1").inner_text() == "Кант"
    assert "map-role-teacher" in page.locator(f".map-person[data-person='{hume}']").get_attribute(
        "class"
    )
    assert (
        page.locator(f".map-person[data-person='{kant}']").get_attribute("aria-label")
        == "Кант, 1724–1804"
    )
    x = {n: life(page, e)["x"] for n, e in (("Локк", locke), ("Юм", hume), ("Кант", kant))}
    assert x["Локк"] < x["Юм"] < x["Кант"]  # по времени
    # Сохранённая связь видна сразу; подробности — атрибуции и цитата с абзацем.
    pick_link(page, "Кант испытал влияние: Юм")
    details = page.get_by_role("region", name="Связь")
    details.wait_for()
    assert f"так считает: {TEXTBOOK}" in details.inner_text()
    assert "Юм пробудил его от догматического сна" in details.inner_text()
    page.keyboard.press("Escape")  # закрывает подробности, выбор Канта остаётся
    # Достройка: новые связи между людьми карты — пунктиром.
    build_links(page)
    page.locator(".map-selected", has_text="Добавлено на карту").wait_for()
    page.locator(".map-thread[data-generated='true']").first.wait_for()
    pick_link(page, "Кант испытал влияние: Лейбниц (достроено моделью, не проверено)")
    assert "достроена моделью и не подтверждена" in details.inner_text()
    with page.expect_download() as download:
        page.get_by_role("button", name="Сохранить изображение").click()
    image = tmp_path / "map.svg"
    download.value.save_as(image)
    assert 'stroke-dasharray="4 3"' in image.read_text(encoding="utf-8")

    extended = wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.graph.extended")
    assert extended[-1]["proposed"] == 2 and extended[-1]["dropped"] == 1  # «жил в» вне рецепта
    assert wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.graph.saved")

    # Повторное открытие: достроенное сохранено и приходит с картой, модель не вызывается.
    page.reload()
    page.locator(".map-thread[data-generated='true']").first.wait_for()
    build_links(page)
    built = wait_logs(
        stack,
        "knowledge",
        lambda e: e["event"] == "knowledge.graph.built" and e.get("extension") == "done_before",
    )
    assert built
    assert (
        len(wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.graph.extended")) == 1
    )
    # Пометка не теряется при смене фильтра (окно времени).
    window = page.locator(".map-facet", has=page.locator("summary", has_text="Время"))
    window.locator("summary").click()
    start = window.locator(".map-year").first
    start.fill("1640")
    start.press("Enter")
    page.wait_for_url("**from=1640*")
    assert page.locator(".map-thread[data-generated='true']").count() >= 1


@req("source-scope", "Переключатель источников")
@req("source-scope", "Фильтр по атрибуции")
@req("source-scope", "Достройка в режиме учебника")
def test_textbook_scope_shared_by_graph_card_and_assistant(page, stack):
    kant = open_graph(page, stack, "Кант", "genesis")
    page.get_by_label("Только выбранный учебник").check()
    page.wait_for_function(
        "() => document.querySelectorAll('.map-thread-hit').length === 1"
        " && !document.querySelector('.map-page .loading')"
    )
    assert page.locator(".map-thread-hit").get_attribute("aria-label") == "Кант испытал влияние: Юм"
    page.locator(f".map-person.map-role-self[data-person='{kant}']").wait_for()
    build_links(page)
    notice = page.get_by_role("status").filter(has_text="только выбранный учебник")
    notice.wait_for()
    built = wait_logs(
        stack,
        "knowledge",
        lambda e: e["event"] == "knowledge.graph.built" and e.get("extension") == "scope",
    )
    assert built
    # Переключатель источников переехал в полную карточку в панели (этап 3); здесь проверяется
    # то же значение в ассистенте.
    via_sidebar(page, TEXTBOOK)
    page.wait_for_selector("h1:text('Глава 1. Опыт и врождённые идеи')")
    page.evaluate("""() => {
        const p = document.querySelector('p.block');
        const range = document.createRange(); range.selectNodeContents(p);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(range);
        p.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
    }""")
    page.get_by_role("button", name="Спросить ассистента").click()
    panel = page.get_by_role("complementary", name="Ассистент")
    assert panel.get_by_label("Только выбранный учебник").is_checked()
    panel.get_by_label("Вопрос ассистенту").fill("о чём этот абзац?")
    panel.get_by_role("button", name="Спросить").click()
    searched = wait_logs(
        stack, "assistant", lambda e: e["event"] == "assistant.searched" and e["scope"] == "current"
    )
    assert searched
    # Снятие флажка в ассистенте возвращает «все источники» и карте.
    panel.get_by_label("Только выбранный учебник").uncheck()
    page.goto(f"{stack.url}/graph/{kant}")
    page.locator(".map-canvas").wait_for()
    assert not page.get_by_label("Только выбранный учебник").is_checked()


@req("knowledge-graph", "Пустой граф")
@req("knowledge-graph", "Без достройки при выключенной генерации")
@req("knowledge-graph", "Запрос графа")
def test_empty_graph_and_unsuitable_recipe(page, stack):
    open_graph(page, stack, "Кант", "answers")
    build_links(page)
    alert = page.get_by_role("alert")
    assert "не подходит" in alert.inner_text()
    alert.get_by_role("button", name="Генезис").click()
    wait_logs(
        stack,
        "knowledge",
        lambda e: e["event"] == "knowledge.graph.built" and e.get("recipe") == "genesis",
    )
    # У Фихте на карте связей нет: «Выбрано» говорит об этом и предлагает генерацию.
    fichte = entity_id(stack, "Фихте")
    page.goto(f"{stack.url}/graph/{fichte}")
    page.locator(f".map-person.map-role-self[data-person='{fichte}']").wait_for()
    page.get_by_label("Достраивать моделью").uncheck()
    selected = page.locator(".map-selected")
    selected.get_by_text("Связей пока нет.").wait_for()
    selected.get_by_role("button", name="Включить достройку моделью").wait_for()
    build_links(page)
    assert "выключена" in selected.get_by_role("status").inner_text()
    built = wait_logs(
        stack,
        "knowledge",
        lambda e: e["event"] == "knowledge.graph.built" and e.get("extension") == "disabled",
    )
    assert built[-1]["edges"] == 0
    selected.get_by_role("button", name="Включить достройку моделью").click()
    assert page.get_by_label("Достраивать моделью").is_checked()


@req("ontology-retrieval", "Сущности вопроса")
@req("ontology-retrieval", "Утверждения в контексте")
def test_assistant_answer_uses_ontology(page, stack):
    open_textbook(page, stack)
    page.get_by_role("button", name="Ассистент").click()
    panel = page.get_by_role("complementary", name="Ассистент")
    panel.get_by_label("Вопрос ассистенту").fill("что Кант взял у Юма?")
    panel.get_by_role("button", name="Спросить").click()
    panel.locator(".fragment").first.wait_for()
    used = wait_logs(stack, "assistant", lambda e: e["event"] == "assistant.ontology.used")
    assert {"Кант", "Юм"} <= set(used[-1]["entities"]) and used[-1]["statements"] >= 1
    request_id = used[-1]["request_id"]
    assert wait_logs(
        stack,
        "knowledge",
        lambda e: e["event"] == "knowledge.assistant.context" and e.get("request_id") == request_id,
    )


@req("question-routing", "Цепочка «карта»")
@req("assistant-dialog", "Карта по запросу")
@req("knowledge-graph", "Вид от ассистента")
def test_assistant_builds_map_view(page, stack):
    """Демо-модели: «покажи на карте эмпиристов XVIII века» → кнопка → карта с видом."""
    open_textbook(page, stack)
    page.get_by_role("button", name="Ассистент").click()
    panel = page.get_by_role("complementary", name="Ассистент")
    panel.get_by_label("Вопрос ассистенту").fill("покажи на карте эмпиристов XVIII века")
    panel.get_by_role("button", name="Спросить").click()
    button = panel.get_by_role("link", name="Открыть на карте")
    button.wait_for(timeout=20000)
    assert panel.locator(".turn__map-caption").inner_text() == "Эмпиристы XVIII века"
    drafted = wait_logs(stack, "assistant", lambda e: e["event"] == "assistant.map_view.drafted")
    request_id = drafted[-1]["request_id"]
    assert drafted[-1]["fields"] == ["from", "groups", "to"]
    normalized = wait_logs(
        stack,
        "knowledge",
        lambda e: (
            e["event"] == "knowledge.map_view.normalized" and e.get("request_id") == request_id
        ),
    )
    assert normalized and normalized[-1]["shown"]["people"] >= 1
    completed = wait_logs(
        stack,
        "assistant",
        lambda e: e["event"] == "assistant.answer.completed" and e.get("request_id") == request_id,
    )
    assert completed[-1]["type"] == "map" and completed[-1]["llm_calls"] <= 3
    # Карты не из чего: ответ по библиотеке с пометкой и без кнопки. Прошлый вопрос об
    # эмпиристах в истории диалога кандидатов не добавляет.
    panel.get_by_label("Вопрос ассистенту").fill("покажи на карте философию Древнего Китая")
    panel.get_by_role("button", name="Спросить").click()
    second = panel.locator(".turn").nth(1)
    second.locator(".copy-answer").wait_for(timeout=20000)
    assert "Собрать карту не из чего" in second.inner_text()
    assert second.get_by_role("link", name="Открыть на карте").count() == 0
    failed = wait_logs(stack, "assistant", lambda e: e["event"] == "assistant.map_view.failed")
    assert failed[-1]["reason"] == "no_candidates"
    button.click()
    page.wait_for_url("**/graph?from=1700&to=1800&groups=*&via=assistant")
    notice = page.locator(".map-via")
    notice.wait_for()
    assert notice.locator(".map-via__parts").inner_text() == (
        "направления и школы: Эмпиризм; годы: 1700–1800"
    )
    assert page.locator(".map-person", has_text="Беркли").count() == 1
    notice.get_by_role("button", name="Сбросить вид").click()
    page.wait_for_url(stack.url + "/graph")
    assert page.locator(".map-via").count() == 0


@req("abuse-protection", "Защита от автоматических запросов")
def test_direct_paid_call_without_page_rejected(stack):
    response = httpx.post(stack.url + "/api/assistant/v1/ask", json={"question": "что такое опыт?"})
    assert response.status_code == 403 and response.json()["kind"] == "page_token_required"
    assert wait_logs(
        stack,
        "gateway",
        lambda e: e["event"] == "gateway.limit.triggered" and e["kind"] == "page_token",
    )


@req("ontology-review", "Доступ")
@req("ontology-review", "Очередь проверки")
@req("ontology-review", "Решения")
def test_operator_reviews_ontology_in_browser(page, stack):
    assert httpx.get(stack.url + "/api/knowledge/v1/review/queue").status_code == 404
    page.goto(stack.url + "/internal/review")
    page.get_by_label("Пароль оператора").fill("не тот пароль")
    page.get_by_role("button", name="Войти").click()
    assert "Неверный пароль" in page.get_by_role("alert").inner_text()
    page.get_by_label("Пароль оператора").fill("demo-operator")
    page.get_by_role("button", name="Войти").click()
    warned = page.locator(".review-item", has_text="influence_against_time")
    warned.get_by_role("button").click()
    context = page.get_by_role("region", name="Утверждение")
    assert "Локк — испытал влияние — Новые опыты" in context.inner_text()
    context.get_by_role("button", name="Отклонить").click()
    page.wait_for_function("!document.body.innerText.includes('influence_against_time')")
    decided = wait_logs(stack, "knowledge", lambda e: e["event"] == "knowledge.review.decided")
    assert decided and decided[-1]["decision"] == "reject"
