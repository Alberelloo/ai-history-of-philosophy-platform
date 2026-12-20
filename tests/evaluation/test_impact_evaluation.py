"""Требования изменения impact-evaluation.

Парный замер RAG-only vs RAG+ontology, слепой калиброванный судья, citation precision/recall,
correctness против эталона и метрики синтеза. Здесь — стеночные и нормативные тесты; данные
наборов и ручная разметка — задачи владельца (3.x).
"""

from __future__ import annotations

import pytest

from philograph.evaluation import components as c
from philograph.evaluation.datasets import Datasets, migrations
from philograph.evaluation.runs import (
    Evaluator,
    _passages_block,
    assistant_metrics,
    blinded,
    kappa,
    synthesis_findings,
    synthesis_metrics,
    violated_invariants,
)

from ..assistant.conftest import bot  # noqa: F401
from ..search.conftest import rig as search_rig  # noqa: F401
from .test_evaluation import ev, questions  # noqa: F401

req = pytest.mark.req
QE = "quality-evaluation"
ED = "evaluation-datasets"
IE = "impact-evaluation"


@pytest.fixture
def store(engine_for, clock):
    """Стенд без HTTP: наборы и прогоны на SQLite в памяти."""
    engine = engine_for(migrations)
    datasets = Datasets(engine, clock)
    evaluator = Evaluator(engine, datasets, code_version="test-sha", clock=clock)
    return type("Store", (), {"datasets": datasets, "evaluator": evaluator})()


class FakeJudge:
    """Оценщик-заглушка: возвращает заданные вердикты и запоминает, что видел."""

    def __init__(
        self,
        *,
        faithful: bool = True,
        quality: bool = True,
        synthesis: dict | None = None,
        correctness: dict | None = None,
    ):
        self.faithful_ = faithful
        self.quality_ = quality
        self.synthesis_ = synthesis or {}
        self.correctness_ = correctness or {"verdict": True, "reason": "расхождений нет"}
        self.questions: list[str] = []
        self.data: list[dict] = []

    def faithful(self, question: str, answer: str, passages: str) -> dict:
        self.questions.append(question)
        self.data.append({"question": question, "answer": answer, "passages": passages})
        return {"verdict": self.faithful_, "reason": "по источникам"}

    def quality(self, question: str, answer: str) -> dict:
        return {"verdict": self.quality_}

    def correctness(self, question: str, answer: str, reference: str) -> dict:
        return self.correctness_

    def synthesis(self, question: str, answer: str, positions: list[dict]) -> dict:
        self.data.append({"question": question, "answer": answer, "positions": positions})
        return self.synthesis_


def _answer_run(store, dataset, settings=None):
    evaluate = lambda item: {  # noqa: E731
        "fragments": [{"text": "Ответ.", "citations": []}],
        "refused": False,
        "passed": [],
        "removed_citations": 0,
    }
    return store.evaluator.run("assistant", dataset, settings or {}, evaluate, assistant_metrics)


# --- режим онтологии в прогоне -------------------------------------------------------


@req(QE, "Режим онтологии в прогоне", scenario="Базовый режим")
def test_run_records_ontology_mode(store):
    dataset = store.datasets.create("режим", "questions")
    store.datasets.add(dataset, "q0", {"question": "что такое опыт?"})
    run_id = store.evaluator.run(
        "assistant",
        dataset,
        {"ontology_mode": "none"},
        lambda i: {"fragments": [], "refused": True, "passed": [], "removed_citations": 0},
        assistant_metrics,
    )
    assert store.evaluator.get(run_id)["settings"]["ontology_mode"] == "none"


@req(QE, "Режим онтологии в прогоне", scenario="Сравнение не изолировано")
def test_compare_requires_single_variable_isolation(store, events):
    dataset = store.datasets.create("сравнение", "questions")
    store.datasets.add(dataset, "q0", {"question": "x"})
    with_ontology = _answer_run(store, dataset, {"ontology_mode": "all", "model": "m"})
    without = _answer_run(store, dataset, {"ontology_mode": "none", "model": "m"})
    comparison = store.evaluator.compare(with_ontology, without)
    assert comparison["valid"] is True and comparison["warning"] is None
    # Другая модель при том же наборе и коде — переменная не изолирована.
    drifted = _answer_run(store, dataset, {"ontology_mode": "none", "model": "другая"})
    comparison = store.evaluator.compare(with_ontology, drifted)
    assert comparison["valid"] is False and "режимом онтологии" in comparison["warning"]
    assert events.one("evaluation.compare.ontology_mode_mismatch")


# --- citation precision/recall --------------------------------------------------------


@req(QE, "Citation precision и recall", scenario="Точная и полная ссылка")
def test_citation_precision_recall_exact():
    metrics = assistant_metrics(
        [
            (
                {"item_id": "q0", "has_answer": True, "gold_citations": ["p1", "p2"]},
                {"fragments": [], "refused": False, "passed": ["p1", "p2"], "removed_citations": 0},
            )
        ]
    )
    assert metrics["citation_precision"] == 1.0
    assert metrics["citation_recall"] == 1.0


@req(QE, "Citation precision и recall", scenario="Корректность не precision")
def test_citation_correctness_is_not_precision():
    metrics = assistant_metrics(
        [
            (
                {"item_id": "q0", "has_answer": True, "gold_citations": ["p1", "p2"]},
                {
                    "fragments": [{"citations": [{"paragraph_id": "p3"}]}],
                    "refused": False,
                    "passed": ["p3"],
                    "removed_citations": 0,
                },
            )
        ]
    )
    assert metrics["citation_correctness"] == 1.0  # ссылка на переданный абзац
    assert metrics["citation_precision"] == 0.0  # но не на золотой
    assert metrics["citation_recall"] == 0.0


# --- correctness против эталона -------------------------------------------------------


@req(QE, "Correctness против эталона", scenario="Верный ответ")
def test_judge_correctness_against_reference(ev):
    ev.bot.model.routes.append({"verdict": True, "reason": "расхождений нет"})
    verdict = c.Judge(ev.llm).correctness("вопрос", "ответ", "эталон")
    assert verdict["verdict"] is True and verdict["reason"] == "расхождений нет"
    call = next(x for x in ev.bot.gateway.store.calls() if x["operation"] == "judge")
    assert call["template"] == "evaluation.judge.correctness"
    assert "эталон" in (call["prompt_text"] or "")


def test_correctness_aggregated_in_metrics():
    metrics = assistant_metrics(
        [
            (
                {"item_id": "q0", "has_answer": True},
                {
                    "fragments": [],
                    "refused": False,
                    "passed": [],
                    "removed_citations": 0,
                    "correctness": True,
                },
            )
        ]
    )
    assert metrics["correctness"] == 1.0


def test_correctness_fragment_preserved(store):
    """Фрагмент расхождения с эталоном из вердикта судьи сохраняется в результате."""
    dataset = store.datasets.create("фрагмент", "questions")
    store.datasets.add(
        dataset, "q0", {"question": "вопрос", "reference": "эталон", "has_answer": True}
    )
    run_id = _answer_run(store, dataset)
    judge = FakeJudge(
        correctness={"verdict": False, "reason": "расхождение", "fragment": "неверная дата"}
    )
    store.evaluator.judge(run_id, judge)
    result = store.evaluator._items(run_id)[0][1]
    assert result["correctness"] is False
    assert result["correctness_fragment"] == "неверная дата"


# --- метрики синтеза ------------------------------------------------------------------


_SYNTHESIS_GOLD = [
    {"author": "Платон", "stance": "asserts", "claim": "идея как образец", "statement_id": "s1"},
    {
        "author": "Локк",
        "stance": "asserts",
        "claim": "идея как объект мышления",
        "statement_id": "s2",
    },
    {
        "author": "Гегель",
        "stance": "asserts",
        "claim": "идея как саморазвитие",
        "statement_id": "s3",
    },
]


@req(QE, "Метрики синтеза", scenario="Пропущенная позиция")
def test_multi_source_coverage_missed_position():
    item = {"item_id": "synth-1", "expected_positions": _SYNTHESIS_GOLD}
    result = {"covered": [1, 2]}
    assert synthesis_metrics([(item, result)])["multi_source_coverage"] == round(2 / 3, 4)


@req(QE, "Метрики синтеза", scenario="Смешанная атрибуция")
def test_attribution_precision_drops_on_mixup():
    item = {"item_id": "synth-1", "expected_positions": _SYNTHESIS_GOLD}
    result = {"covered": [1], "wrongly_attributed": [2]}
    metrics = synthesis_metrics([(item, result)])
    assert metrics["attribution_precision"] == 0.5
    assert metrics["multi_source_coverage"] == round(1 / 3, 4)


@req(QE, "Метрики синтеза", scenario="Пересказ вместо дословного совпадения")
def test_synthesis_metrics_use_indices_not_exact_claims():
    """Судья возвращает номер позиции, поэтому метрики не зависят от дословной формулировки."""
    item = {"item_id": "synth-1", "expected_positions": _SYNTHESIS_GOLD}
    result = {"covered": [1, 2, 3], "wrongly_attributed": []}
    metrics = synthesis_metrics([(item, result)])
    assert metrics["multi_source_coverage"] == 1.0
    assert metrics["attribution_precision"] == 1.0
    # Некорректные индексы отбрасываются, а не ломают метрику.
    assert synthesis_metrics([(item, {"covered": [1, 9], "wrongly_attributed": [0]})])[
        "multi_source_coverage"
    ] == round(1 / 3, 4)


# --- судья faithfulness видит полный текст ---------------------------------------------


def test_passages_block_includes_full_text():
    result = {
        "fragments": [
            {
                "citations": [
                    {
                        "kind": "paragraph",
                        "paragraph_id": "p1",
                        "title": "Раздел",
                        "source_title": "Книга",
                        "paragraph_start": "Начало",
                    },
                    {
                        "kind": "statement",
                        "statement_id": "s1",
                        "title": "утверждение: полный текст",
                    },
                ]
            }
        ]
    }
    block = _passages_block(result, lambda pid: "Полный текст абзаца" if pid == "p1" else None)
    assert "[1] Книга\nПолный текст абзаца" in block
    assert "[2] утверждение: полный текст" in block


def test_passages_block_falls_back_to_paragraph_start():
    result = {
        "fragments": [
            {
                "citations": [
                    {
                        "kind": "paragraph",
                        "paragraph_id": "p1",
                        "title": "Раздел",
                        "paragraph_start": "Начало абзаца",
                    }
                ]
            }
        ]
    }
    block = _passages_block(result, lambda pid: None)
    assert "Начало абзаца" in block


def test_paragraph_texts_fetches_and_caches():
    class _Lib:
        def __init__(self) -> None:
            self.calls = 0

        def get(self, path: str):
            self.calls += 1
            return _ParagraphResponse({"text": "текст абзаца"})

    class _ParagraphResponse:
        status_code = 200

        def __init__(self, payload: dict) -> None:
            self.payload = payload

        def json(self) -> dict:
            return self.payload

    lib = _Lib()
    texts = c.ParagraphTexts(lib)
    assert texts("p1") == "текст абзаца"
    assert texts("p1") == "текст абзаца"
    assert lib.calls == 1  # кэш на процесс


# --- слепой судья ---------------------------------------------------------------------


@req(QE, "Слепой судья", scenario="Судья не знает режим")
def test_blind_judge_hides_mode_and_shuffles(store):
    dataset = store.datasets.create("слепой", "questions")
    for i in range(3):
        store.datasets.add(dataset, f"q{i}", {"question": f"вопрос {i}", "has_answer": True})
    run_id = _answer_run(store, dataset, {"ontology_mode": "all"})
    judge = FakeJudge()
    store.evaluator.judge(run_id, judge, seed="blind")
    expected = ["вопрос 0", "вопрос 1", "вопрос 2"]
    assert sorted(judge.questions) == expected  # все ответы оценены
    assert judge.questions == [
        expected[int(i[1:])] for i in blinded(["q0", "q1", "q2"], seed=f"{run_id}:blind")
    ]
    for data in judge.data:
        assert "ontology_mode" not in data and "mode" not in data and "variant" not in data
        assert set(data) <= {"question", "answer", "passages", "positions"}


def test_blinded_is_deterministic():
    items = ["a", "b", "c", "d", "e"]
    assert blinded(items, "seed") == blinded(items, "seed")
    assert sorted(blinded(items, "seed")) == sorted(items)


class TagJudge:
    """Судья, чей вердикт зависит от текста ответа, чтобы ловить перепутанные прогоны."""

    def __init__(self) -> None:
        self.seen: list[str] = []
        self.data: list[dict] = []

    def faithful(self, question: str, answer: str, passages: str) -> dict:
        self.seen.append(answer)
        self.data.append({"question": question, "answer": answer, "passages": passages})
        return {"verdict": "онтологией" in answer, "reason": "по ответу"}

    def quality(self, question: str, answer: str) -> dict:
        return {"verdict": True}

    def correctness(self, question: str, answer: str, reference: str) -> dict:
        return {"verdict": True, "reason": "расхождений нет"}

    def synthesis(self, question: str, answer: str, positions: list[dict]) -> dict:
        return {"verdict": True, "reason": "ок", "covered": []}


@req(QE, "Слепой судья", scenario="Судья не знает режим")
def test_judge_pair_blinds_and_separates_modes(store):
    dataset = store.datasets.create("пара", "questions")
    for i in range(2):
        store.datasets.add(dataset, f"q{i}", {"question": f"вопрос {i}", "has_answer": True})

    def run(text: str) -> int:
        return store.evaluator.run(
            "assistant",
            dataset,
            {"ontology_mode": "all" if text.startswith("Ответ с онтологией") else "none"},
            lambda item: {
                "fragments": [{"text": text, "citations": []}],
                "refused": False,
                "passed": [],
                "removed_citations": 0,
            },
            assistant_metrics,
        )

    a = run("Ответ с онтологией")
    b = run("Ответ без онтологии")
    judge = TagJudge()
    result = store.evaluator.judge_pair(a, b, judge, seed="blind")

    # Порядок детерминирован и фиксируется в результате.
    assert result["order"] == blinded(
        [f"{a}:q0", f"{a}:q1", f"{b}:q0", f"{b}:q1"], seed=f"pair:{a}:{b}:blind"
    )
    expected = [
        "Ответ с онтологией" if int(k.partition(":")[0]) == a else "Ответ без онтологии"
        for k in result["order"]
    ]
    assert judge.seen == expected
    # Режим оценщику не раскрывается.
    for data in judge.data:
        assert "ontology_mode" not in data and "mode" not in data and "variant" not in data
        assert set(data) <= {"question", "answer", "passages", "positions"}
    # Результаты не перепутаны: вердикт каждого режима — в своём прогоне, метрики раздельно.
    faithful_a = {i["item_id"]: r["faithful"] for i, r in store.evaluator._items(a)}
    faithful_b = {i["item_id"]: r["faithful"] for i, r in store.evaluator._items(b)}
    assert all(v is True for v in faithful_a.values())
    assert all(v is False for v in faithful_b.values())
    assert store.evaluator.get(a)["metrics"]["faithfulness"] == 1.0
    assert store.evaluator.get(b)["metrics"]["faithfulness"] == 0.0


# --- калибровка судьи -----------------------------------------------------------------


@req(QE, "Калибровка судьи обязательна", scenario="Некалиброванный судья")
def test_uncalibrated_judge_below_agreement(store, events):
    dataset = store.datasets.create("калибровка", "questions")
    for i in range(3):
        store.datasets.add(dataset, f"q{i}", {"question": f"вопрос {i}", "has_answer": True})
    run_id = _answer_run(store, dataset)
    result = store.evaluator.judge(
        run_id, FakeJudge(faithful=True), human={"q0": True, "q1": True, "q2": False}
    )
    assert result["metrics"]["judge_agreement"] == round(2 / 3, 4)
    assert result["metrics"]["judge_calibrated"] is False
    uncalibrated = events.one("evaluation.judge.uncalibrated")
    assert uncalibrated["agreement"] == round(2 / 3, 4) and uncalibrated["items"] == 3


def test_calibrated_judge_passes_threshold(store):
    dataset = store.datasets.create("калибровка-ок", "questions")
    store.datasets.add(dataset, "q0", {"question": "вопрос", "has_answer": True})
    run_id = _answer_run(store, dataset)
    result = store.evaluator.judge(
        run_id, FakeJudge(faithful=True), human={"q0": True}, min_items=0
    )
    assert result["metrics"]["judge_calibrated"] is True


def test_judge_kappa_in_metrics(store):
    dataset = store.datasets.create("каппа", "questions")
    for i in range(2):
        store.datasets.add(dataset, f"q{i}", {"question": f"вопрос {i}", "has_answer": True})
    run_id = _answer_run(store, dataset)
    result = store.evaluator.judge(
        run_id, FakeJudge(faithful=True), human={"q0": True, "q1": False}, min_items=0
    )
    # Судья всегда True, человек расходится на q1 → согласие 0.5, κ = 0.0 (совпадение случайно).
    assert result["metrics"]["judge_agreement"] == 0.5
    assert result["metrics"]["judge_kappa"] == 0.0


def test_calibration_covers_quality(store, events):
    """Калибровка считается и по quality; ниже порога — прогон некалиброван."""
    dataset = store.datasets.create("калибровка-качество", "questions")
    for i in range(3):
        store.datasets.add(dataset, f"q{i}", {"question": f"вопрос {i}", "has_answer": True})
    run_id = _answer_run(store, dataset)
    result = store.evaluator.judge(
        run_id,
        FakeJudge(faithful=True, quality=True),
        human={"q0": True, "q1": True, "q2": True},
        human_quality={"q0": True, "q1": True, "q2": False},
        min_items=0,
    )
    assert result["metrics"]["judge_agreement"] == 1.0
    assert result["metrics"]["judge_quality_agreement"] == round(2 / 3, 4)
    assert result["metrics"]["judge_calibrated"] is False
    events.one("evaluation.judge.uncalibrated")


def test_calibration_reports_kappa():
    assert kappa({"a": True, "b": False}, {"a": True, "b": False}) == 1.0
    assert kappa({"a": True, "b": False}, {"a": False, "b": True}) == -1.0


# --- набор «вопросы синтеза» ----------------------------------------------------------


@req(ED, "Вид набора «вопросы синтеза»", scenario="Золотая позиция")
def test_synthesis_dataset_kind(store):
    dataset = store.datasets.create("синтез", "questions_synthesis")
    store.datasets.add(
        dataset,
        "synth-1",
        {
            "question": "Как разные источники понимают «идею»?",
            "expected_positions": _SYNTHESIS_GOLD,
            "disagreement": True,
            "genesis_path": [],
            "gold_citations": ["p1", "p2", "p3"],
        },
    )
    item = store.datasets.snapshot(dataset)[0]
    assert len(item["expected_positions"]) == 3
    assert item["disagreement"] is True
    assert item["gold_citations"] == ["p1", "p2", "p3"]


@req(ED, "Вид набора «вопросы синтеза»", scenario="Черновик не в метриках")
def test_synthesis_draft_not_in_metrics(store):
    dataset = store.datasets.create("синтез-черновик", "questions_synthesis")
    store.datasets.add(
        dataset, "draft-1", {"question": "x", "expected_positions": []}, status="draft"
    )
    run_id = _answer_run(store, dataset)
    assert store.evaluator.get(run_id)["unconfirmed"] == 1


# --- золотые ссылки и атрибуции -------------------------------------------------------


@req(ED, "Золотые ссылки и атрибуции", scenario="Золотая ссылка")
def test_gold_citations_feed_precision_recall(store):
    dataset = store.datasets.create("золото", "questions")
    store.datasets.add(
        dataset,
        "q0",
        {
            "question": "q",
            "gold_citations": ["p1", "p2"],
            "gold_attributions": [{"author": "Платон", "claim": "идея как образец"}],
        },
    )
    item = store.datasets.snapshot(dataset)[0]
    assert item["gold_citations"] == ["p1", "p2"]
    assert item["gold_attributions"][0]["author"] == "Платон"
    metrics = assistant_metrics(
        [
            (
                item,
                {"fragments": [], "refused": False, "passed": ["p1", "p2"], "removed_citations": 0},
            )
        ]
    )
    assert metrics["citation_precision"] == 1.0 and metrics["citation_recall"] == 1.0


@req(ED, "Золотые ссылки и атрибуции", scenario="Эталон не в поиске")
def test_gold_not_searchable(ev):
    reference = "Эталон: уникальнаяфразасинтеза."
    questions(
        ev,
        {
            "question": "q",
            "reference": reference,
            "gold_attributions": [{"author": "Платон", "claim": "идея как образец"}],
            "gold_citations": [],
        },
    )
    found = ev.search.post("search", json={"query": "уникальнаяфразасинтеза"}).json()
    assert all("уникальнаяфразасинтеза" not in r["text"] for r in found["results"])


# --- прогон недействителен при нарушении инварианта ------------------------------------


@req(IE, "Прогон недействителен при нарушении инварианта", scenario="Нарушение инварианта")
def test_invariant_violation_marks_run_invalid(store, events):
    dataset = store.datasets.create("инвариант", "questions")
    store.datasets.add(dataset, "q0", {"question": "x", "has_answer": True})
    run_id = store.evaluator.run(
        "assistant",
        dataset,
        {},
        lambda i: {"fragments": [], "refused": False, "passed": [], "removed_citations": 1},
        assistant_metrics,
    )
    run = store.evaluator.get(run_id)
    assert run["invalid"] is True and run["invalid_reasons"] == ["I-1"]
    assert events.one("evaluation.invariant.violated")["invariant"] == "I-1"


@req(
    IE,
    "Прогон недействителен при нарушении инварианта",
    scenario="Нарушенный прогон не сравнивается",
)
def test_invalid_run_not_compared(store):
    dataset = store.datasets.create("недействительный", "questions")
    store.datasets.add(dataset, "q0", {"question": "x"})
    bad = store.evaluator.run(
        "assistant",
        dataset,
        {"ontology_mode": "none"},
        lambda i: {"fragments": [], "refused": False, "passed": [], "removed_citations": 2},
        assistant_metrics,
    )
    good = _answer_run(store, dataset, {"ontology_mode": "all"})
    comparison = store.evaluator.compare(good, bad)
    assert comparison["valid"] is False
    assert "недействителен" in comparison["warning"] and "I-1" in comparison["warning"]


def test_violated_invariants_covers_refusal():
    rows = [
        ({"item_id": "q0", "has_answer": False}, {"refused": False, "removed_citations": 0}),
        ({"item_id": "q1", "has_answer": False}, {"refused": True, "removed_citations": 0}),
    ]
    assert violated_invariants(rows) == ["I-7"]


# --- атрибуция не смешивается ---------------------------------------------------------


@req(IE, "Атрибуция авторов не смешивается", scenario="Смешение атрибуции")
def test_attribution_mixed_finding(store, events):
    dataset = store.datasets.create("атрибуция", "questions_synthesis")
    store.datasets.add(dataset, "synth-1", {"question": "q", "expected_positions": _SYNTHESIS_GOLD})
    run_id = _answer_run(store, dataset)
    judge = FakeJudge(
        synthesis={
            "verdict": False,
            "reason": "смешана атрибуция",
            "wrongly_attributed": [2],  # позиция Локка приписана не тому автору
        }
    )
    store.evaluator.judge(run_id, judge)
    mixed = events.one("assistant.attribution.mixed")
    assert mixed["statement_id"] == "s2"
    assert mixed["correct_author"] == "Локк"


# --- разногласие сохраняется ----------------------------------------------------------


@req(IE, "Разногласие сохраняется", scenario="Спорное как общепринятое")
def test_disagreement_lost_finding(store, events):
    gold = [
        {
            "author": "Вольтер",
            "stance": "asserts",
            "claim": "Спиноза — атеист",
            "statement_id": "s1",
        },
        {
            "author": "Основные моменты",
            "stance": "disputes",
            "claim": "Спиноза — атеист",
            "statement_id": "s2",
        },
    ]
    dataset = store.datasets.create("разногласие", "questions_synthesis")
    store.datasets.add(
        dataset, "synth-1", {"question": "q", "expected_positions": gold, "disagreement": True}
    )
    run_id = _answer_run(store, dataset)
    judge = FakeJudge(
        synthesis={
            "verdict": False,
            "reason": "оспаривающая позиция опущена",
            "covered": [1],
            "disagreement_preserved": False,
        }
    )
    result = store.evaluator.judge(run_id, judge)
    assert result["metrics"]["preservation_of_disagreement"] == 0.0
    lost = events.one("assistant.disagreement.lost")
    assert lost["statement_id"] == "s2" and lost["stance"] == "disputes"
    assert (
        synthesis_findings(
            [
                (
                    {"item_id": "x", "expected_positions": gold, "disagreement": True},
                    {"covered": [], "disagreement_preserved": False},
                )
            ]
        )[0]["name"]
        == "assistant.disagreement.lost"
    )


# --- поиск с онтологическим расширением ------------------------------------------------


class _CapturingSearch:
    def __init__(self) -> None:
        self.body: dict = {}

    def post(self, path: str, json: dict):
        self.body = json
        return _Response({"results": []})


class _Response:
    def __init__(self, payload: dict) -> None:
        self.payload = payload

    def json(self) -> dict:
        return self.payload


@req(QE, "Метрики поиска", scenario="Онтологическое расширение поиска")
def test_search_evaluator_passes_extra_terms_and_priority():
    search = _CapturingSearch()
    evaluate = c.search_evaluator(
        search, limit=5, extra_terms=["Verstand", "understanding"], priority=["p1", "p2"]
    )
    evaluate({"question": "что такое рассудок?", "region": "RU"})
    assert search.body["extra_terms"] == ["Verstand", "understanding"]
    assert search.body["priority"] == ["p1", "p2"]
    assert search.body["region"] == "RU"


def test_search_evaluator_queries_by_question_not_reference():
    """Эталон набора не попадает в запрос поиска (I-9, отделение от данных продукта)."""
    search = _CapturingSearch()
    c.search_evaluator(search)(
        {"question": "что такое рассудок?", "reference": "Эталон: уникальныйответ", "region": None}
    )
    assert search.body["query"] == "что такое рассудок?"
    assert "уникальныйответ" not in search.body["query"]


# --- судья — AI-роль эксперта (не человеческая разметка) -------------------------------


def test_judge_prompt_carries_expert_ai_role():
    """Судья получает явную роль эксперта по истории философии и помечен как ИИ-оценка."""
    from philograph.prompts import PROMPTS

    for name in (
        "evaluation.judge.faithfulness",
        "evaluation.judge.quality",
        "evaluation.judge.correctness",
        "evaluation.judge.synthesis",
    ):
        spec = next(p for p in PROMPTS if p.name == name)
        assert "эксперт-оценщик по истории философии" in spec.instructions
        assert "оценка ИИ-эксперта" in spec.instructions
        assert "не человеческая разметка" in spec.instructions


# --- явный показ позиций: fallback-блок в ответе для судьи ------------------------------


def test_synthesis_judge_sees_fallback_positions_block(store):
    """Судья синтеза видит ответ как читатель: фрагменты модели + fallback-блок позиций."""
    dataset = store.datasets.create("фолбэк", "questions_synthesis")
    store.datasets.add(
        dataset, "s0", {"question": "как понимают идею?", "expected_positions": _SYNTHESIS_GOLD}
    )
    result = {
        "fragments": [{"text": "Идея понимается по-разному.", "citations": []}],
        "refused": False,
        "passed": [],
        "removed_citations": 0,
        "positions_offered": 3,
        "positions_covered": False,
        "positions": [
            {
                "type": "positions",
                "covered": False,
                "positions": [
                    {"claim": "идея как образец", "authors": ["Платон"], "disputed_by": []},
                    {"claim": "идея как объект мышления", "authors": ["Локк"], "disputed_by": []},
                ],
            }
        ],
    }
    run_id = store.evaluator.run("assistant", dataset, {}, lambda i: result, assistant_metrics)
    judge = FakeJudge()
    store.evaluator.judge(run_id, judge)
    synthesis_call = next(d for d in judge.data if "positions" in d)
    assert "Позиции из онтологии" in synthesis_call["answer"]
    assert "так считает: Платон" in synthesis_call["answer"]
    assert "так считает: Локк" in synthesis_call["answer"]


def test_positions_metrics_offer_fallback_multi_author():
    metrics = assistant_metrics(
        [
            (
                {"item_id": "s0", "has_answer": True, "expected_positions": _SYNTHESIS_GOLD},
                {
                    "fragments": [],
                    "refused": False,
                    "passed": [],
                    "removed_citations": 0,
                    "positions_offered": 3,
                    "positions_covered": False,
                    "positions": [
                        {
                            "type": "positions",
                            "covered": False,
                            "positions": [
                                {"claim": "a", "authors": ["Платон"], "disputed_by": []},
                                {"claim": "b", "authors": ["Локк"], "disputed_by": []},
                            ],
                        }
                    ],
                },
            ),
            (
                {"item_id": "s1", "has_answer": True, "expected_positions": _SYNTHESIS_GOLD},
                {
                    "fragments": [],
                    "refused": False,
                    "passed": [],
                    "removed_citations": 0,
                    "positions_offered": 1,
                    "positions_covered": None,
                    "positions": [],
                },
            ),
        ]
    )
    assert metrics["positions_offered_share"] == 0.5
    assert metrics["positions_fallback_share"] == 1.0
    assert metrics["positions_multi_author_share"] == 1.0
