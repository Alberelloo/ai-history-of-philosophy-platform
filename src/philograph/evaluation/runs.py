"""Прогоны оценки и метрики компонентов.

Прогон запоминает версию кода, настройки, версию набора, результат по каждому элементу и
итоговые метрики. Метрики считает код; то, что код посчитать не может (верность источникам,
качество ответа), считает оценщик на сильной модели, и рядом показывается его согласие с
человеком.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Iterable
from random import Random
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Engine,
    Float,
    Integer,
    String,
    Table,
    select,
)

from philograph.evaluation.datasets import Datasets, metadata, migrations
from philograph.platform import events
from philograph.platform.clock import Clock, SystemClock

runs = Table(
    "runs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("component", String(30), nullable=False),
    Column("code_version", String(40), nullable=False),
    Column("settings", JSON, nullable=False),
    Column("dataset_id", Integer, nullable=False),
    Column("dataset_version", Integer, nullable=False),
    Column("started_at", DateTime(timezone=True), nullable=False),
    Column("finished_at", DateTime(timezone=True)),
    Column("cost_usd", Float, nullable=False),
    Column("metrics", JSON),
    Column("unconfirmed", Integer, nullable=False),
    # Нарушение инварианта замера: прогон не цитируется как доказательство.
    Column("invalid", Boolean),
    Column("invalid_reasons", JSON),
    schema="evaluation",
)
run_items = Table(
    "run_items",
    metadata,
    Column("run_id", Integer, primary_key=True),
    Column("item_id", String(40), primary_key=True),
    Column("result", JSON, nullable=False),
    schema="evaluation",
)
migrations.add(2, "прогоны оценки")(migrations.create_tables("runs", "run_items"))


def _add_run_invalidity(conn) -> None:
    """Недействительность прогона: метрики нарушившего инвариант прогона не цитируются."""
    from sqlalchemy import inspect, text

    columns = {c["name"] for c in inspect(conn).get_columns("runs", schema="evaluation")}
    for name, kind in (("invalid", "BOOLEAN"), ("invalid_reasons", "JSON")):
        if name not in columns:
            conn.execute(text(f"ALTER TABLE evaluation.runs ADD COLUMN {name} {kind}"))


migrations.add(4, "недействительность прогона оценки")(_add_run_invalidity)

events.define(
    "evaluation.run.finished",
    "info",
    "Прогон оценки завершён",
    required=("run_id", "component", "items", "unconfirmed", "cost_usd"),
)
events.define(
    "evaluation.estimate",
    "info",
    "Оценка стоимости прогона",
    required=("component", "items", "estimate_usd"),
)
events.define(
    "evaluation.compare.version_mismatch",
    "warning",
    "Сравниваются прогоны на разных версиях набора",
    required=("run_a", "run_b"),
)
events.define(
    "evaluation.compare.ontology_mode_mismatch",
    "warning",
    "Сравниваются прогоны, отличающиеся не только режимом онтологии",
    required=("run_a", "run_b"),
)
events.define(
    "evaluation.invariant.violated",
    "warning",
    "Прогон нарушил инвариант замера и помечен недействительным",
    required=("invariant",),
)
events.define(
    "evaluation.judge.uncalibrated",
    "warning",
    "Метрики судьи ниже порога согласия с человеком",
    required=("agreement", "items"),
)
events.define(
    "assistant.attribution.mixed",
    "warning",
    "Ответ приписал утверждение не тому автору",
    required=("statement_id", "attributed_to", "correct_author"),
)
events.define(
    "assistant.disagreement.lost",
    "warning",
    "Ответ стёр оспаривающую позицию спорного утверждения",
    required=("statement_id", "stance"),
)


# --- метрики ------------------------------------------------------------------------


def search_metrics(rows: list[tuple[dict, dict]], ks: Iterable[int] = (1, 5, 10)) -> dict:
    """recall@k и MRR по вопросам с размеченными релевантными абзацами."""
    ks = list(ks)
    recall = {k: [] for k in ks}
    reciprocal = []
    per_item = {}
    for item, result in rows:
        relevant = set(item.get("relevant", []))
        if not relevant:
            continue
        found = result["found"]
        for k in ks:
            recall[k].append(len(relevant & set(found[:k])) / len(relevant))
        rank = next((i + 1 for i, pid in enumerate(found) if pid in relevant), None)
        reciprocal.append(1 / rank if rank else 0.0)
        per_item[item["item_id"]] = reciprocal[-1]
    mean = lambda xs: round(sum(xs) / len(xs), 4) if xs else None  # noqa: E731
    return {
        **{f"recall@{k}": mean(v) for k, v in recall.items()},
        "mrr": mean(reciprocal),
        "per_item": per_item,
    }


def router_metrics(rows: list[tuple[dict, dict]]) -> dict:
    confusion: dict[str, Counter] = defaultdict(Counter)
    correct = 0
    for item, result in rows:
        confusion[item["type"]][result["type"]] += 1
        correct += item["type"] == result["type"]
    return {
        "accuracy": round(correct / len(rows), 4) if rows else None,
        "confusion": {k: dict(v) for k, v in confusion.items()},
        "per_item": {i["item_id"]: float(i["type"] == r["type"]) for i, r in rows},
    }


def assistant_metrics(rows: list[tuple[dict, dict]]) -> dict:
    """Метрики ответов по результатам прогона и оценкам оценщика (если были)."""
    citations_ok = citations = 0
    marking_ok = marking = 0
    refusals_ok = refusals = 0
    used, available = 0, 0
    faithful, quality, correctness, first_ms, total_ms, cost = [], [], [], [], [], []
    precision, recall = [], []
    positions_offered = positions_fallback = positions_multi_author = 0
    per_item = {}
    for item, r in rows:
        for fragment in r.get("fragments", []):
            for c in fragment.get("citations", []):
                citations += 1
                citations_ok += c["paragraph_id"] in r.get("passed", [])
            if "should_be_grounded" in fragment:
                marking += 1
                marking_ok += fragment["grounded"] == fragment["should_be_grounded"]
        if (r.get("positions_offered") or 0) >= 2:
            positions_offered += 1
            if r.get("positions_covered") is False:
                positions_fallback += 1
                if len(_position_authors(r.get("positions", []))) >= 2:
                    positions_multi_author += 1
        if not item.get("has_answer", True):
            refusals += 1
            refusals_ok += r.get("refused", False)
        relevant_sources = set(item.get("relevant_sources", []))
        if relevant_sources:
            available += len(relevant_sources)
            cited = {c["source_id"] for f in r.get("fragments", []) for c in f["citations"]}
            used += len(relevant_sources & cited)
        gold = set(item.get("gold_citations", []))
        if gold:
            referred = set(r.get("passed", []))
            if referred:
                precision.append(len(gold & referred) / len(referred))
            recall.append(len(gold & referred) / len(gold))
        if "faithful" in r:
            faithful.append(float(r["faithful"]))
        if "quality" in r:
            quality.append(float(r["quality"]))
        if "correctness" in r:
            correctness.append(float(r["correctness"]))
        first_ms.append(r.get("first_fragment_ms", 0))
        total_ms.append(r.get("total_ms", 0))
        cost.append(r.get("cost_usd", 0.0))
        per_item[item["item_id"]] = float(r.get("faithful", r.get("refused", False)))
    share = lambda a, b: round(a / b, 4) if b else None  # noqa: E731
    mean = lambda xs: round(sum(xs) / len(xs), 4) if xs else None  # noqa: E731
    return {
        "citation_correctness": share(citations_ok, citations),
        # Citation precision/recall считаются против золотых абзацев и не подменяют
        # citation_correctness (ссылку на переданный абзац).
        "citation_precision": mean(precision),
        "citation_recall": mean(recall),
        "faithfulness": mean(faithful),
        "correctness": mean(correctness),
        "marking_precision": share(marking_ok, marking),
        "refusal_correctness": share(refusals_ok, refusals),
        "sources_used": share(used, available),
        "quality": mean(quality),
        "first_fragment_ms": mean(first_ms),
        "total_ms": mean(total_ms),
        "cost_per_question_usd": mean(cost),
        # Позиции онтологии: фича сработала (2+ позиции предложено модели), fallback-блок
        # (модель не покрыла 2+ сама) и блок с 2+ разными авторами/источниками.
        "positions_offered_share": share(positions_offered, len(rows)),
        "positions_fallback_share": share(positions_fallback, positions_offered),
        "positions_multi_author_share": share(positions_multi_author, positions_fallback),
        "per_item": per_item,
        **synthesis_metrics(rows),
    }


def _gold_positions(item: dict) -> list[dict]:
    """Золотые позиции синтеза: ``expected_positions`` либо ``gold_attributions``."""
    return item.get("expected_positions") or item.get("gold_attributions") or []


def _author(position: dict) -> str:
    return str(position.get("author") or position.get("source") or "")


def _disputed_position(gold: list[dict]) -> dict:
    return next((g for g in gold if g.get("stance") == "disputes"), gold[0]) if gold else {}


def _synthesis(rows: list[tuple[dict, dict]]) -> tuple[dict, list[dict]]:
    """Метрики синтеза и нарушения атрибуции/разногласия для журнала.

    Считаются по золотым позициям набора и по номерам позиций, которые оценщик отметил в ответе
    (``result["covered"]`` — покрыто с верной атрибуцией, ``result["wrongly_attributed"]`` —
    приписано не тому автору; ``result["disagreement_preserved"]``, ``result["genesis_correct"]``).
    Сопоставление — по номеру золотой позиции (индексу), а не по дословному совпадению текста,
    поэтому метрики работают и для пересказа.
    """
    coverage, attribution, disagreement, genesis = [], [], [], []
    findings: list[dict] = []
    for item, r in rows:
        gold = _gold_positions(item)
        if not gold:
            continue
        n = len(gold)
        covered = {i for i in (r.get("covered") or []) if isinstance(i, int) and 1 <= i <= n}
        wrong = {
            i for i in (r.get("wrongly_attributed") or []) if isinstance(i, int) and 1 <= i <= n
        }
        coverage.append(len(covered) / n)
        attributed = len(covered | wrong)
        attribution.append(len(covered) / attributed if attributed else None)
        for i in sorted(wrong):
            g = gold[i - 1]
            findings.append(
                {
                    "name": "assistant.attribution.mixed",
                    "statement_id": str(g.get("statement_id") or ""),
                    "attributed_to": str(g.get("attributed_to") or ""),
                    "correct_author": _author(g),
                }
            )
        if item.get("disagreement"):
            preserved = bool(r.get("disagreement_preserved"))
            disagreement.append(1.0 if preserved else 0.0)
            if not preserved:
                disputed = _disputed_position(gold)
                findings.append(
                    {
                        "name": "assistant.disagreement.lost",
                        "statement_id": str(disputed.get("statement_id") or ""),
                        "stance": str(disputed.get("stance") or "disputes"),
                    }
                )
        if item.get("genesis_path"):
            genesis.append(1.0 if bool(r.get("genesis_correct")) else 0.0)

    def mean(xs: list[float | None]) -> float | None:
        values = [x for x in xs if x is not None]
        return round(sum(values) / len(values), 4) if values else None

    return {
        "multi_source_coverage": mean(coverage),
        "attribution_precision": mean(attribution),
        "preservation_of_disagreement": mean(disagreement),
        "genesis_correctness": mean(genesis),
    }, findings


def synthesis_metrics(rows: list[tuple[dict, dict]]) -> dict:
    """Метрики синтеза идей по золотым позициям (см. ``impact-evaluation``)."""
    return _synthesis(rows)[0]


def synthesis_findings(rows: list[tuple[dict, dict]]) -> list[dict]:
    """Нарушения атрибуции и разногласия, которые стенд записывает в журнал."""
    return _synthesis(rows)[1]


def violated_invariants(rows: list[tuple[dict, dict]]) -> list[str]:
    """Инварианты замера (I-1…I-12), нарушенные в результатах прогона.

    Обнаружимые по данным прогона: I-1 (ссылка на непереданный абзац) и I-7 (ответ без опоры
    там, где в источниках ответа нет). Остальные инварианты проверяются нормативными тестами.
    """
    violated = []
    if any(r.get("removed_citations", 0) > 0 for _, r in rows):
        violated.append("I-1")
    if any(not item.get("has_answer", True) and not r.get("refused", False) for item, r in rows):
        violated.append("I-7")
    return violated


def blinded(items: Iterable[str], seed: Any) -> list[str]:
    """Детерминированное перемешивание для слепого судьи: тот же вход — тот же порядок."""
    ordered = sorted(items)
    Random(seed).shuffle(ordered)
    return ordered


def _positions_text(position_events: list[dict]) -> str:
    """Детерминированный fallback-блок позиций из потока — текст, который видит читатель.

    Судья оценивает ответ так, как его видел читатель: фрагменты модели + fallback-блок из
    онтологии (если модель не показала 2+ позиции сама).
    """
    blocks = []
    for event in position_events:
        positions = event.get("positions") or []
        if not positions:
            continue
        lines = ["Позиции из онтологии (показаны детерминированно):"]
        for i, p in enumerate(positions, 1):
            who = ", ".join(p.get("authors") or []) or "не указано"
            against = ""
            if p.get("disputed_by"):
                against = f"; оспаривают: {', '.join(p['disputed_by'])}"
            lines.append(f"{i}. {p.get('claim', '')} — так считает: {who}{against}")
        blocks.append("\n".join(lines))
    return "\n\n".join(blocks)


def _position_authors(position_events: list[dict]) -> set[str]:
    """Различные авторы/оспаривающие, названные в fallback-блоках позиций."""
    authors: set[str] = set()
    for event in position_events:
        for p in event.get("positions") or []:
            authors.update(a for a in p.get("authors") or [] if a)
            authors.update(a for a in p.get("disputed_by") or [] if a)
    return authors


def _positions_evidence_block(result: dict, paragraph_text=None) -> str:
    """Подтверждающие абзацы позиций онтологии — в переданные источники для судьи faithfulness.

    Позиции (add-explicit-positions) опираются на абзацы онтологии; судья должен видеть их текст
    так же, как абзацы, на которые ссылается модель, иначе трактовки выглядят выдуманными.
    """
    seen: set[str] = set()
    lines: list[str] = []
    number = 1
    for event in result.get("positions", []):
        for p in event.get("positions", []):
            for e in p.get("evidence", []):
                pid = e.get("paragraph_id") or ""
                if not pid or pid in seen:
                    continue
                seen.add(pid)
                text = paragraph_text(pid) if paragraph_text and pid else None
                heading = e.get("source_title") or e.get("title") or pid
                lines.append(f"[{number}] {heading}\n{text or ''}")
                number += 1
    return "\n\n".join(lines)


def _passages_block(result: dict, paragraph_text=None) -> str:
    """Пронумерованные абзацы/утверждения, на которые опёрся ответ, с полным текстом — для судьи.

    Для абзаца текст берётся через ``paragraph_text(paragraph_id)``; если резолвер недоступен —
    остаётся ``paragraph_start`` (начало абзаца). Утверждение онтологии (kind=statement) уже несёт
    полный текст в заголовке ссылки.
    """
    seen: set[str] = set()
    lines: list[str] = []
    number = 1
    for fragment in result.get("fragments", []):
        for citation in fragment.get("citations", []):
            key = citation.get("statement_id") or citation.get("paragraph_id") or ""
            if not key or key in seen:
                continue
            seen.add(key)
            title = citation.get("title") or ""
            if citation.get("kind") == "statement":
                text = title
            else:
                paragraph_id = citation.get("paragraph_id") or ""
                text = paragraph_text(paragraph_id) if paragraph_text and paragraph_id else None
                if text is None:
                    text = citation.get("paragraph_start") or ""
            heading = citation.get("source_title") or citation.get("chapter_title") or title or ""
            lines.append(f"[{number}] {heading}\n{text}")
            number += 1
    return "\n\n".join(lines)


def ocr_metrics(per_page: dict[Any, dict[str, float]]) -> dict:
    count = len(per_page) or 1
    return {
        "cer": round(sum(r["cer"] for r in per_page.values()) / count, 4),
        "wer": round(sum(r["wer"] for r in per_page.values()) / count, 4),
        "per_item": {str(k): v["wer"] for k, v in per_page.items()},
    }


def ontology_metrics(statements: list[dict], control: list[tuple[dict, bool]]) -> dict:
    """Выборка утверждений с решениями человека и контрольные вопросы онтологии."""
    by_type: dict[str, list[bool]] = defaultdict(list)
    for s in statements:
        by_type[s["type"]].append(bool(s["correct"]))
    share = lambda xs: round(sum(xs) / len(xs), 4) if xs else None  # noqa: E731
    return {
        "accuracy_by_type": {t: share(v) for t, v in sorted(by_type.items())},
        "quote_supported": share([bool(s.get("quote_supported")) for s in statements]),
        "duplicate_share": share([bool(s.get("duplicate")) for s in statements]),
        "integrity_violation_share": share([bool(s.get("violation")) for s in statements]),
        "control_coverage": share([ok for _, ok in control]),
        "control_failed": [q["item_id"] for q, ok in control if not ok],
    }


# --- прогоны ------------------------------------------------------------------------


class Evaluator:
    def __init__(
        self, engine: Engine, datasets: Datasets, *, code_version: str, clock: Clock | None = None
    ) -> None:
        self.engine = engine
        self.datasets = datasets
        self.code_version = code_version
        self.clock = clock or SystemClock()

    def estimate(self, component: str, dataset_id: int, cost_per_item: float) -> dict:
        count = len(self.datasets.snapshot(dataset_id))
        estimate = round(count * cost_per_item, 6)
        events.emit("evaluation.estimate", component=component, items=count, estimate_usd=estimate)
        return {"items": count, "estimate_usd": estimate}

    def run(
        self,
        component: str,
        dataset_id: int,
        settings: dict[str, Any],
        evaluate: Callable[[dict], dict],
        metric: Callable[[list[tuple[dict, dict]]], dict],
    ) -> int:
        """Прогоняет компонент по подтверждённым элементам; черновики в метрики не идут."""
        version = self.datasets.version(dataset_id)
        elements = self.datasets.snapshot(dataset_id, version)
        unconfirmed = self.datasets.counts(dataset_id, version)["draft"]
        started = self.clock.now()
        rows = []
        cost = 0.0
        for item in elements:
            result = evaluate(item)
            cost += float(result.get("cost_usd", 0.0))
            rows.append((item, result))
        metrics = metric(rows)
        violations = violated_invariants(rows)
        with self.engine.begin() as conn:
            run_id = conn.execute(
                runs.insert().values(
                    component=component,
                    code_version=self.code_version,
                    settings=settings,
                    dataset_id=dataset_id,
                    dataset_version=version,
                    started_at=started,
                    finished_at=self.clock.now(),
                    cost_usd=round(cost, 6),
                    metrics=metrics,
                    unconfirmed=unconfirmed,
                    invalid=bool(violations),
                    invalid_reasons=violations or None,
                )
            ).inserted_primary_key[0]
            if rows:
                conn.execute(
                    run_items.insert(),
                    [{"run_id": run_id, "item_id": i["item_id"], "result": r} for i, r in rows],
                )
        for invariant in violations:
            events.emit("evaluation.invariant.violated", invariant=invariant, run_id=run_id)
        events.emit(
            "evaluation.run.finished",
            run_id=run_id,
            component=component,
            items=len(rows),
            unconfirmed=unconfirmed,
            cost_usd=round(cost, 6),
        )
        return run_id

    def get(self, run_id: int) -> dict[str, Any]:
        with self.engine.begin() as conn:
            return dict(conn.execute(select(runs).where(runs.c.id == run_id)).mappings().one())

    def compare(self, run_a: int, run_b: int) -> dict[str, Any]:
        a, b = self.get(run_a), self.get(run_b)
        warnings: list[str] = []
        if (a["dataset_id"], a["dataset_version"]) != (b["dataset_id"], b["dataset_version"]):
            warnings.append("прогоны сделаны на разных версиях набора")
            events.emit("evaluation.compare.version_mismatch", run_a=run_a, run_b=run_b)
        if a["component"] == "assistant" and b["component"] == "assistant":
            self._check_ontology_isolation(a, b, run_a, run_b, warnings)
        for label, run in (("A", a), ("B", b)):
            if run.get("invalid"):
                reasons = ", ".join(run.get("invalid_reasons") or [])
                warnings.append(f"прогон {label} недействителен: {reasons}")
        diff = {}
        for key, value in (b["metrics"] or {}).items():
            if isinstance(value, int | float) and isinstance(
                (a["metrics"] or {}).get(key), int | float
            ):
                diff[key] = round(value - a["metrics"][key], 4)
        pa, pb = (a["metrics"] or {}).get("per_item", {}), (b["metrics"] or {}).get("per_item", {})
        better = sorted(i for i in pb if i in pa and pb[i] > pa[i])
        worse = sorted(i for i in pb if i in pa and pb[i] < pa[i])
        return {
            "diff": diff,
            "better": better,
            "worse": worse,
            "warning": "; ".join(warnings) if warnings else None,
            "valid": not warnings,
        }

    @staticmethod
    def _check_ontology_isolation(a, b, run_a: int, run_b: int, warnings: list[str]) -> None:
        """Вклад онтологии допустим только при изоляции единственной переменной.

        Одинаковые код и набор, разный ``ontology_mode`` из ``{none, all}`` — иначе разница
        метрик не подаётся как вклад онтологии.
        """
        mode_a = a["settings"].get("ontology_mode")
        mode_b = b["settings"].get("ontology_mode")
        other_a = {k: v for k, v in a["settings"].items() if k != "ontology_mode"}
        other_b = {k: v for k, v in b["settings"].items() if k != "ontology_mode"}
        isolated = (
            a["code_version"] == b["code_version"]
            and (a["dataset_id"], a["dataset_version"]) == (b["dataset_id"], b["dataset_version"])
            and mode_a != mode_b
            and {mode_a, mode_b} <= {"none", "all"}
            and other_a == other_b
        )
        if not isolated:
            warnings.append("прогоны отличаются не только режимом онтологии")
            events.emit("evaluation.compare.ontology_mode_mismatch", run_a=run_a, run_b=run_b)

    def _items(self, run_id: int) -> list[tuple[dict, dict]]:
        """Элементы прогона с их результатами: payload берётся из набора нужной версии."""
        run = self.get(run_id)
        snapshot = {
            i["item_id"]: i
            for i in self.datasets.snapshot(run["dataset_id"], run["dataset_version"])
        }
        with self.engine.begin() as conn:
            stored = (
                conn.execute(select(run_items).where(run_items.c.run_id == run_id)).mappings().all()
            )
        return [(snapshot[s["item_id"]], s["result"]) for s in stored if s["item_id"] in snapshot]

    @staticmethod
    def _judge_item(item: dict, result: dict, judge, paragraph_text=None) -> None:
        """Оценивает один ответ судьёй; вердикты кладутся в ``result``.

        ``paragraph_text`` — необязательная функция ``paragraph_id -> str | None``: полный текст
        абзаца для судьи faithfulness (иначе — только заголовок ссылки).

        Ответ для судьи — то, что видит читатель: фрагменты модели и, если модель не показала
        позиции сама, детерминированный fallback-блок из онтологии. Faithfulness считается по
        полному ответу (фрагменты + блок позиций), а переданные источники включают подтверждающие
        абзацы позиций: иначе трактовки и их атрибуции выглядят выдуманными сверх источников.
        """
        model_answer = " ".join(f.get("text", "") for f in result.get("fragments", []))
        fallback = _positions_text(result.get("positions", []))
        full_answer = f"{model_answer}\n\n{fallback}" if fallback else model_answer
        if not full_answer:
            return
        passages = _passages_block(result, paragraph_text)
        evidence = _positions_evidence_block(result, paragraph_text)
        if evidence:
            passages = f"{passages}\n\n{evidence}" if passages else evidence
        if model_answer and "faithful" not in result:
            verdict = judge.faithful(item["question"], full_answer, passages)
            result["faithful"] = verdict["verdict"]
            result["faithful_reason"] = verdict["reason"]
        if "quality" not in result:
            result["quality"] = judge.quality(item["question"], full_answer)["verdict"]
        if item.get("reference"):
            verdict = judge.correctness(item["question"], full_answer, item["reference"])
            result["correctness"] = verdict["verdict"]
            result["correctness_reason"] = verdict["reason"]
            result["correctness_fragment"] = verdict.get("fragment")
        if _gold_positions(item):
            verdict = judge.synthesis(item["question"], full_answer, _gold_positions(item))
            result["covered"] = verdict.get("covered", [])
            result["wrongly_attributed"] = verdict.get("wrongly_attributed", [])
            result["disagreement_preserved"] = verdict.get("disagreement_preserved", True)
            result["genesis_correct"] = verdict.get("genesis_correct", True)
            result["synthesis_reason"] = verdict.get("reason")

    @staticmethod
    def _set_calibration(metrics: dict, faithful: dict, quality: dict) -> None:
        metrics["judge_agreement"] = faithful["agreement"]
        metrics["judge_items"] = faithful["items"]
        metrics["judge_kappa"] = faithful["kappa"]
        metrics["judge_quality_agreement"] = quality["agreement"]
        metrics["judge_quality_items"] = quality["items"]
        metrics["judge_quality_kappa"] = quality["kappa"]
        metrics["judge_calibrated"] = faithful["ok"] and quality["ok"]

    def _apply_calibration(
        self,
        metrics: dict,
        faithful_verdicts: dict[str, bool],
        quality_verdicts: dict[str, bool],
        *,
        human: dict[str, bool] | None,
        human_quality: dict[str, bool] | None,
        min_items: int,
        min_agreement: float,
        run_id: int,
    ) -> None:
        if human is None and human_quality is None:
            return
        faithful = _calibration(
            faithful_verdicts, human, min_items=min_items, min_agreement=min_agreement
        )
        quality = _calibration(
            quality_verdicts, human_quality, min_items=min_items, min_agreement=min_agreement
        )
        self._set_calibration(metrics, faithful, quality)
        if not (faithful["ok"] and quality["ok"]):
            primary = faithful if human is not None else quality
            events.emit(
                "evaluation.judge.uncalibrated",
                agreement=primary["agreement"],
                items=primary["items"],
                run_id=run_id,
            )

    def _persist_judged(self, run_id: int, rows: list[tuple[dict, dict]], metrics: dict) -> None:
        with self.engine.begin() as conn:
            for item, result in rows:
                conn.execute(
                    run_items.update()
                    .where(run_items.c.run_id == run_id, run_items.c.item_id == item["item_id"])
                    .values(result=result)
                )
            conn.execute(runs.update().where(runs.c.id == run_id).values(metrics=metrics))

    def _emit_synthesis(self, run_id: int, rows: list[tuple[dict, dict]]) -> None:
        # Эмиссия явная, а не через ``finding["name"]``: каждое событие каталога обязано
        # встречаться в источнике литеральной строкой, иначе статический тест
        # ``test_every_catalog_event_is_emitted_somewhere`` его не увидит, а неизвестное
        # имя здесь означало бы нарушение каталога.
        for finding in synthesis_findings(rows):
            fields = {k: v for k, v in finding.items() if k != "name"}
            if finding["name"] == "assistant.attribution.mixed":
                events.emit("assistant.attribution.mixed", **fields, run_id=run_id)
            elif finding["name"] == "assistant.disagreement.lost":
                events.emit("assistant.disagreement.lost", **fields, run_id=run_id)
            else:  # pragma: no cover - защита от расширения findings без эмиссии
                raise ValueError(f"неизвестное событие синтеза: {finding['name']}")

    def judge(
        self,
        run_id: int,
        judge,
        *,
        paragraph_text=None,
        human: dict[str, bool] | None = None,
        human_quality: dict[str, bool] | None = None,
        seed: Any = "blind",
        min_items: int = 30,
        min_agreement: float = 0.8,
    ) -> dict[str, Any]:
        """Слепой судья и калибровка одного прогона.

        Ответы оцениваются перемешанными и без метки режима; порядок детерминирован для прогона.
        При наличии человеческой разметки считается доля согласия (и κ) по faithful и quality, и
        проверяется порог: ниже — событие ``evaluation.judge.uncalibrated``.
        """
        rows = self._items(run_id)
        order = blinded([i["item_id"] for i, _ in rows], seed=f"{run_id}:{seed}")
        by_id = {i["item_id"]: (i, r) for i, r in rows}
        faithful_verdicts: dict[str, bool] = {}
        quality_verdicts: dict[str, bool] = {}
        for item_id in order:
            item, result = by_id[item_id]
            self._judge_item(item, result, judge, paragraph_text)
            faithful_verdicts[item_id] = bool(result.get("faithful", False))
            quality_verdicts[item_id] = bool(result.get("quality", False))
        metrics = assistant_metrics(rows)
        self._apply_calibration(
            metrics,
            faithful_verdicts,
            quality_verdicts,
            human=human,
            human_quality=human_quality,
            min_items=min_items,
            min_agreement=min_agreement,
            run_id=run_id,
        )
        self._persist_judged(run_id, rows, metrics)
        self._emit_synthesis(run_id, rows)
        return {
            "run_id": run_id,
            "metrics": {k: v for k, v in metrics.items() if k != "per_item"},
        }

    def judge_pair(
        self,
        run_a: int,
        run_b: int,
        judge,
        *,
        paragraph_text=None,
        human: dict[str, bool] | None = None,
        human_quality: dict[str, bool] | None = None,
        seed: Any = "blind",
        min_items: int = 30,
        min_agreement: float = 0.8,
    ) -> dict[str, Any]:
        """Парный слепой судья: ответы обоих режимов перемешаны, обезличены и оценены разом.

        Судья не получает метку режима; метрики и калибровка считаются раздельно по прогонам.
        Порядок перемешивания детерминирован (затравка ``pair:<a>:<b>:<seed>``) и возвращается в
        ``order`` как список ключей ``run_id:item_id``.
        """
        rows_a = self._items(run_a)
        rows_b = self._items(run_b)
        cases = [(run_a, item, result) for item, result in rows_a] + [
            (run_b, item, result) for item, result in rows_b
        ]
        keys = [f"{rid}:{item['item_id']}" for rid, item, _ in cases]
        order = blinded(keys, seed=f"pair:{run_a}:{run_b}:{seed}")
        by_key = {f"{rid}:{item['item_id']}": (rid, item, result) for rid, item, result in cases}
        verdicts: dict[int, dict[str, bool]] = {run_a: {}, run_b: {}}
        quality: dict[int, dict[str, bool]] = {run_a: {}, run_b: {}}
        for key in order:
            rid, item, result = by_key[key]
            self._judge_item(item, result, judge, paragraph_text)
            verdicts[rid][item["item_id"]] = bool(result.get("faithful", False))
            quality[rid][item["item_id"]] = bool(result.get("quality", False))
        rows = {run_a: rows_a, run_b: rows_b}
        metrics = {run_a: assistant_metrics(rows_a), run_b: assistant_metrics(rows_b)}
        for rid in (run_a, run_b):
            self._apply_calibration(
                metrics[rid],
                verdicts[rid],
                quality[rid],
                human=human,
                human_quality=human_quality,
                min_items=min_items,
                min_agreement=min_agreement,
                run_id=rid,
            )
        for rid in (run_a, run_b):
            self._persist_judged(rid, rows[rid], metrics[rid])
            self._emit_synthesis(rid, rows[rid])
        return {
            "run_a": run_a,
            "run_b": run_b,
            "order": order,
            "metrics": {
                run_a: {k: v for k, v in metrics[run_a].items() if k != "per_item"},
                run_b: {k: v for k, v in metrics[run_b].items() if k != "per_item"},
            },
        }


# --- оценщик и согласие с человеком -------------------------------------------------

JUDGE_SCHEMA = {
    "type": "object",
    "required": ["verdict", "reason"],
    "properties": {
        "verdict": {"type": "boolean"},
        "reason": {"type": ["string", "null"]},
        "fragment": {"type": ["string", "null"]},
    },
}

# Оценка синтеза: оценщик отмечает номера золотых позиций, которые ответ покрыл с верной
# атрибуцией (``covered``) или приписал не тому автору (``wrongly_attributed``), и помечает,
# сохранилось ли разногласие и верен ли порядок генезиса. Метрики считает код по золоту.
SYNTHESIS_SCHEMA = {
    "type": "object",
    "required": ["verdict", "reason", "covered"],
    "properties": {
        "verdict": {"type": "boolean"},
        "reason": {"type": ["string", "null"]},
        "covered": {"type": "array", "items": {"type": "integer"}},
        "wrongly_attributed": {"type": "array", "items": {"type": "integer"}},
        "disagreement_preserved": {"type": ["boolean", "null"]},
        "genesis_correct": {"type": ["boolean", "null"]},
        "genesis_reason": {"type": ["string", "null"]},
    },
}


def agreement(judge: dict[str, bool], human: dict[str, bool]) -> dict[str, Any]:
    common = sorted(set(judge) & set(human))
    agree = [i for i in common if judge[i] == human[i]]
    return {
        "items": len(common),
        "agreement": round(len(agree) / len(common), 4) if common else None,
        "disagreements": [i for i in common if judge[i] != human[i]],
    }


def kappa(judge: dict[str, bool], human: dict[str, bool]) -> float | None:
    """Cohen's κ по общим элементам; ``None``, если случайного согласия не определить."""
    common = sorted(set(judge) & set(human))
    if not common:
        return None
    judge_true_human_true = judge_true_human_false = 0
    judge_false_human_true = both_false = 0
    for i in common:
        j, h = bool(judge[i]), bool(human[i])
        if j and h:
            judge_true_human_true += 1
        elif j:
            judge_true_human_false += 1
        elif h:
            judge_false_human_true += 1
        else:
            both_false += 1
    n = len(common)
    p_o = (judge_true_human_true + both_false) / n
    p_e = (
        (judge_true_human_true + judge_true_human_false)
        * (judge_true_human_true + judge_false_human_true)
        + (judge_false_human_true + both_false) * (judge_true_human_false + both_false)
    ) / (n * n)
    if p_e == 1.0:
        return None
    return round((p_o - p_e) / (1 - p_e), 4)


def _calibration(
    judge: dict[str, bool],
    human: dict[str, bool] | None,
    *,
    min_items: int,
    min_agreement: float,
) -> dict[str, Any]:
    """Согласие судьи с человеком по одной метрике и достижение порога."""
    if human is None:
        return {"agreement": None, "items": None, "kappa": None, "ok": True}
    agree = agreement(judge, human)
    ok = (agree["items"] or 0) >= min_items and (agree["agreement"] or 0.0) >= min_agreement
    return {
        "agreement": agree["agreement"],
        "items": agree["items"],
        "kappa": kappa(judge, human),
        "ok": ok,
    }
