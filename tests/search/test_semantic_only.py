"""Semantic-only режим и fail-open lexical fallback.

Изменение ``enable-semantic-retrieval-rollout``: в режиме ``semantic_only`` выдачу ранжирует
только смысловой канал, онтология (``extra_terms``, ``priority``) не читается, а документы без
вектора остаются доступными через lexical fallback — в хвосте выдачи, не разбавляя абзацы,
покрытые векторами. Режим по умолчанию ``hybrid`` проверяют тесты ``test_searching.py``.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from philograph.library.registry import License
from philograph.search import schema as s
from philograph.search.app import build_app
from philograph.search.searching import Query

req = pytest.mark.req
PS = "paragraph-search"
SEMANTIC_ONLY = "Semantic-only режим поиска"
FAIL_OPEN = "Fail-open lexical fallback"
NO_ONTOLOGY = "Онтология выключена в этом rollout"

INDUCTION = "почему из прошлого нельзя вывести будущее"
UNCOVERED_TEXT = "Глава 1\n\nРассудок даёт правила, а разум — принципы познания.\n"


@pytest.fixture
def ready(rig):
    rig.publish("ru")
    rig.publish("en")
    return rig


def add_uncovered(rig) -> str:
    """Источник без внешней обработки: абзацы есть в полнотекстовом индексе, но без векторов."""
    rig.registry.add_license_kind(
        "no-external",
        "Без внешней обработки",
        None,
        {"display": True, "external_processing": False, "quoting": True},
    )
    lic = License("no-external", "public_domain", author_death_years=[1900])
    source_id = rig.registry.register(
        "operator",
        title="Без векторов",
        authors=["Н"],
        language="ru",
        kind="textbook",
        license=lic,
        scope="public",
        files=[{"name": "n", "path": "uncovered.txt"}],
    )
    rig.files["uncovered.txt"] = UNCOVERED_TEXT.encode()
    rig.ids["uncovered"] = source_id
    rig.publish("uncovered")
    return source_id


def semantic_ranking(rig, text: str) -> list[str]:
    """Эталон режима: абзацы в порядке косинусной близости выше порога, без всяких слов."""
    searcher = rig.searcher
    vector = searcher.embedder.embed([text], budget="site")[0]
    hits = searcher.vectors.search(
        searcher.collection(),
        vector,
        sources=None,
        languages=None,
        exclude=[],
        scopes=["public"],
        limit=searcher.settings.candidates,
    )
    scores: dict[str, float] = {}
    for hit in hits:
        if hit.score >= searcher.settings.min_semantic_score:
            scores[hit.paragraph_id] = max(scores.get(hit.paragraph_id, 0.0), hit.score)
    return sorted(scores, key=lambda pid: -scores[pid])


def ids(result):
    return [r["paragraph_id"] for r in result["results"]]


def provenance(result):
    return [(r["paragraph_id"], r["score"], tuple(r["found_by"])) for r in result["results"]]


def assert_no_query_text(events, text: str) -> None:
    """Текст вопроса не попадает в журнал — ни в событиях поиска, ни в причине деградации."""
    assert all(text not in str(e.fields) for e in events.items)


@req(PS, SEMANTIC_ONLY, scenario="Вариант semantic-only")
def test_semantic_only_ranks_by_meaning_alone(ready, events):
    result = ready.search(INDUCTION, mode="semantic_only", limit=3)
    assert result["semantic_used"] is True and result["results"]
    assert ids(result) == semantic_ranking(ready, INDUCTION)[:3]  # только смысловой ranking
    assert all(r["found_by"] == ["semantic"] for r in result["results"])
    assert all(r["score"] >= ready.searcher.settings.min_semantic_score for r in result["results"])
    event = events.one("search.query.completed")
    assert event["mode"] == "semantic_only" and event["semantic_used"] is True
    assert event["expanded"] == 0
    events.assert_none("search.semantic.unavailable")
    assert_no_query_text(events, INDUCTION)


@req(PS, "Гибридный поиск", invariant="без mode выдача совпадает с mode='hybrid'")
def test_default_mode_is_hybrid_and_unchanged(ready, events):
    assert Query(text="вопрос").mode == "hybrid"
    plain = ready.search(INDUCTION)
    explicit = ready.search(INDUCTION, mode="hybrid")
    assert plain == explicit and plain["semantic_used"] is True
    assert any("semantic" in r["found_by"] for r in plain["results"])
    assert events.of("search.query.completed")[-1]["mode"] == "hybrid"
    # В hybrid найденное по словам стоит рядом со смысловым; в semantic_only его там нет.
    assert any("lexical" in r["found_by"] for r in plain["results"])
    only = ready.search(INDUCTION, mode="semantic_only", limit=3)
    assert all(r["found_by"] == ["semantic"] for r in only["results"])


@req(
    PS,
    SEMANTIC_ONLY,
    invariant="фильтры sources/languages/exclude и per_chapter действуют как в lexical",
)
def test_semantic_only_keeps_filters_and_per_chapter(ready):
    only_ru = ready.search(INDUCTION, mode="semantic_only", sources=[ready.ids["ru"]], limit=2)
    assert only_ru["semantic_used"] is True and only_ru["results"]
    assert {r["source_id"] for r in only_ru["results"]} == {ready.ids["ru"]}

    english = ready.search("чистая доска", mode="semantic_only", languages=["en"], limit=1)
    assert "blank slate" in english["results"][0]["text"]
    assert english["results"][0]["found_by"] == ["semantic"]

    top = ready.paragraph("ru", "проблема индукции")
    excluded = ready.search(INDUCTION, mode="semantic_only", limit=2, exclude=[top])
    assert excluded["results"] and top not in ids(excluded)

    diverse = ready.search("рассудок разум", mode="semantic_only", limit=3, per_chapter=1)
    chapters = [r["chapter_id"] for r in diverse["results"]]
    assert diverse["results"] and max(chapters.count(c) for c in set(chapters)) <= 1


@req(PS, FAIL_OPEN, scenario="Вектора отсутствуют у части длинных документов")
def test_uncovered_document_available_via_lexical_fallback(ready, events):
    source = add_uncovered(ready)
    uncovered = ready.paragraph("uncovered", "принципы")
    coverage = ready.searcher.coverage()
    assert uncovered not in coverage  # фактическое покрытие: абзац без вектора — в coverage gap
    assert ready.paragraph("ru", "рассудке") in coverage
    assert ready.searcher.coverage() is coverage  # кэш по коллекции

    result = ready.search("рассудок разум принципы", mode="semantic_only", limit=3, per_chapter=1)
    assert result["semantic_used"] is True  # смысловой канал набрал страницу сам
    hits = {r["paragraph_id"]: r for r in result["results"]}
    assert uncovered in hits and hits[uncovered]["found_by"] == ["lexical"]
    assert hits[uncovered]["source_id"] == source
    semantic_ranks = [i for i, r in enumerate(result["results"]) if r["found_by"] == ["semantic"]]
    assert semantic_ranks and max(semantic_ranks) < ids(result).index(uncovered)  # хвост
    assert all(r["found_by"] in (["semantic"], ["lexical"]) for r in result["results"])
    assert events.of("search.query.completed")[-1]["mode"] == "semantic_only"


@req(
    PS,
    FAIL_OPEN,
    invariant="semantic недоступен (эмбеддер или векторная база) → semantic_used=false, "
    "found_by только lexical, событие search.semantic.unavailable",
)
@pytest.mark.parametrize("failure", ["embedder", "vector_store"])
def test_semantic_failure_falls_back_to_lexical(ready, events, monkeypatch, failure):
    if failure == "embedder":
        ready.provider.fail = True
    else:

        def broken(*args, **kwargs):
            raise RuntimeError("векторная база недоступна")

        monkeypatch.setattr(ready.searcher.vectors, "search", broken)
    result = ready.search("привычка ума", mode="semantic_only")
    assert result["semantic_used"] is False and result["results"]
    assert all(r["found_by"] == ["lexical"] for r in result["results"])
    assert events.one("search.semantic.unavailable")["reason"]
    assert events.of("search.query.completed")[-1]["semantic_used"] is False
    assert_no_query_text(events, "привычка ума")


@req(
    PS,
    FAIL_OPEN,
    invariant="semantic дал меньше limit кандидатов → fail-open: semantic_used=false, "
    "смысловые идут первыми, хвост добирается по словам",
)
def test_short_semantic_page_fails_open(ready, events):
    expected = semantic_ranking(ready, "Юм привычка")
    assert 0 < len(expected) < 10
    result = ready.search("Юм привычка", mode="semantic_only")  # limit=10
    assert result["semantic_used"] is False and result["results"]
    assert ids(result)[: len(expected)] == expected  # смысловой порядок сохранён в начале
    provenances = [r["found_by"] for r in result["results"]]
    assert ["lexical"] in provenances and ["expansion"] not in provenances
    events.assert_none("search.semantic.unavailable")  # канал доступен, деградации нет


@req(
    PS,
    "Пустой результат",
    invariant="тема, которой нет, не заполняется наименее плохими совпадениями",
)
def test_semantic_only_empty_when_nothing_relevant(ready):
    result = ready.search("добродетель и благо в этике стоиков", mode="semantic_only")
    assert result["results"] == [] and result["semantic_used"] is False


@req(PS, NO_ONTOLOGY, scenario="Включён semantic-only")
def test_ontology_fields_are_ignored_in_semantic_only(ready, events):
    plain = ready.search("рассудок разум", mode="semantic_only", limit=3)
    assert plain["semantic_used"] is True
    last = plain["results"][-1]["paragraph_id"]
    loaded = ready.search(
        "рассудок разум",
        mode="semantic_only",
        limit=3,
        extra_terms=["причинность"],
        priority=[last],
    )
    assert provenance(loaded) == provenance(plain)  # ни расширения, ни приоритета
    assert all("expansion" not in r["found_by"] for r in loaded["results"])
    assert events.of("search.query.completed")[-1]["expanded"] == 0
    # Стенд чувствителен: те же поля меняют гибридную выдачу.
    hybrid = ready.search("рассудок разум", extra_terms=["причинность"], priority=[last])
    assert any("expansion" in r["found_by"] for r in hybrid["results"])


@req(
    PS,
    SEMANTIC_ONLY,
    invariant="HTTP: mode в теле, по умолчанию hybrid, неизвестное значение — 422",
)
def test_http_mode_field(ready, events):
    client = TestClient(build_app(ready.searcher, ready.indexer))
    default = client.post("/v1/search", json={"query": INDUCTION, "limit": 3})
    assert default.status_code == 200 and default.json()["semantic_used"] is True
    assert events.of("search.query.completed")[-1]["mode"] == "hybrid"
    semantic = client.post(
        "/v1/search", json={"query": INDUCTION, "limit": 3, "mode": "semantic_only"}
    )
    assert semantic.status_code == 200
    assert all(r["found_by"] == ["semantic"] for r in semantic.json()["results"])
    assert events.of("search.query.completed")[-1]["mode"] == "semantic_only"
    assert client.post("/v1/search", json={"query": INDUCTION, "mode": "bogus"}).status_code == 422


@req(
    PS, FAIL_OPEN, invariant="coverage — абзацы активной коллекции; после invalidate кэш пересчитан"
)
def test_coverage_follows_collection(ready):
    coverage = ready.searcher.coverage()
    with ready.indexer.engine.begin() as conn:
        indexed = set(conn.scalars(select(s.docs.c.paragraph_id).where(s.docs.c.embedded)))
    assert coverage == indexed
    ready.searcher.invalidate_coverage()
    assert ready.searcher.coverage() == coverage and ready.searcher.coverage() is not coverage
