"""Открытие книги без главы в адресе (chapter-reading «Открытие книги без главы»).

Книга устроена как в жизни: название книги — заголовок верхнего уровня, главы — ниже. Тогда у
корневых пунктов оглавления `chapter_id: null`, и старый выбор «первый пункт верхнего уровня»
вёл на часть книги: 404 и ложное «Главы по этой ссылке нет».
"""

from __future__ import annotations

import io
import json
import zipfile

import pytest
from playwright.sync_api import expect

from ..helpers import reader_context

req = pytest.mark.req
CR = "chapter-reading"
NOTICE = "Главы по этой ссылке нет"


def epub_under_title(title: str, chapters: list[tuple[str, str]]) -> bytes:
    """EPUB, где весь текст лежит под заголовком книги: главы — заголовки следующего уровня."""
    body = "".join(f"<h2>{name}</h2><p>{text}</p>" for name, text in chapters)
    xhtml = (
        '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">'
        f"<body><h1>{title}</h1>{body}</body></html>"
    )
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as zf:
        zf.writestr("mimetype", "application/epub+zip")
        zf.writestr(
            "META-INF/container.xml",
            '<?xml version="1.0"?><container xmlns="urn:oasis:names:tc:opendocument:'
            'xmlns:container" version="1.0"><rootfiles><rootfile full-path="OEBPS/'
            'content.opf" media-type="application/oebps-package+xml"/></rootfiles>'
            "</container>",
        )
        zf.writestr(
            "OEBPS/content.opf",
            '<?xml version="1.0"?><package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
            '<manifest><item id="c0" href="c0.xhtml" media-type="application/xhtml+xml"/>'
            '</manifest><spine><itemref idref="c0"/></spine></package>',
        )
        zf.writestr("OEBPS/c0.xhtml", xhtml)
    return buffer.getvalue()


NESTED_CHAPTERS = [
    ("Глава 1. Начало", "Первый текст, с которого начинается книга."),
    ("Глава 2. Продолжение", "Второй текст, который идёт следом."),
]


def publish_nested(site) -> str:
    """Опубликовать книгу с названием-обёрткой и главами ниже; вернуть id источника."""
    data = epub_under_title("Курс философии", NESTED_CHAPTERS)
    site.pipeline.fetch = lambda spec: data
    license_ = site.registry.get(site.ids["primary"]).license
    source = site.registry.register(
        "operator",
        title="Курс философии",
        authors=["А. Автор"],
        year=1900,
        language="ru",
        kind="textbook",
        license=license_,
        scope="public",
        files=[{"name": "nested", "path": "nested.epub"}],
    )
    version = site.pipeline.start("operator", source)
    if site.registry.version(version)["state"] == "awaiting_quality":
        site.pipeline.decide_quality("operator", version, "accept")
    site.registry.publish("operator", version)
    return source


@pytest.fixture(scope="module")
def nested_source(site) -> str:
    return publish_nested(site)


@req(CR, "Открытие книги без главы", scenario="Корневые пункты без главы")
def test_book_with_root_parts_opens_first_nested_chapter(browser, site, nested_source):
    """Корневые `chapter_id: null`: открывается первая вложенная глава, без ложного уведомления."""
    source = nested_source
    toc = site.reading.toc(source)
    assert toc and toc[0]["chapter_id"] is None, "предусловие: название книги не глава"
    chapters = [item["chapter_id"] for item in toc[0]["children"] if item["chapter_id"]]
    assert chapters, "предусловие: главы лежат уровнями ниже"

    context = reader_context(browser, viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.set_default_timeout(8000)
    try:
        page.goto(f"{site.url}/read/{source}")
        page.wait_for_selector("article.chapter h1")
        expect(page.locator("article.chapter h1")).to_have_text(NESTED_CHAPTERS[0][0])
        assert page.url.endswith(f"/read/{source}/{chapters[0]}"), page.url
        assert page.get_by_role("alert").count() == 0
        assert NOTICE not in page.locator("article.chapter").inner_text()
    finally:
        context.close()


@req(CR, "Открытие книги без главы", scenario="Первый пункт с главой")
@req(CR, "Открытие книги без главы", scenario="Автовыбор без сообщения о переселении")
def test_auto_chosen_chapter_missing_is_silent(browser, site, nested_source):
    """Автовыбор главы, которой больше нет: ближайшее место без уведомления о переселении."""
    source = nested_source
    toc = site.reading.toc(source)
    chapters = [item["chapter_id"] for item in toc[0]["children"] if item["chapter_id"]]
    first, second = chapters[0], chapters[1]

    context = reader_context(browser, viewport={"width": 1280, "height": 900})
    page = context.new_page()
    page.set_default_timeout(8000)
    page.route(
        f"**/sources/{source}/chapters/{first}",
        lambda route: route.fulfill(
            status=404,
            content_type="application/json",
            body=json.dumps(
                {
                    "error": "chapter_not_found",
                    "kind": "chapter_not_found",
                    "first_chapter_id": second,
                }
            ),
        ),
    )
    try:
        page.goto(f"{site.url}/read/{source}")
        page.wait_for_selector("article.chapter h1")
        page.wait_for_url(f"**/read/{source}/{second}")
        assert NOTICE not in page.locator("article.chapter").inner_text()
        assert page.locator(".notice").filter(has_text="пересел").count() == 0
        expect(page.locator("article.chapter h1")).to_have_text(NESTED_CHAPTERS[1][0])
    finally:
        context.close()
