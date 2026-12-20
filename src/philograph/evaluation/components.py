"""Подключение компонентов к оценке: всё через HTTP-интерфейсы сервисов, как у соседей."""

from __future__ import annotations

import json

from philograph.evaluation.datasets import Datasets
from philograph.evaluation.runs import JUDGE_SCHEMA, SYNTHESIS_SCHEMA
from philograph.platform.client import ServiceClient, ServiceUnavailable


def search_evaluator(
    search: ServiceClient,
    limit: int = 10,
    *,
    extra_terms: list[str] | None = None,
    priority: list[str] | None = None,
):
    """``extra_terms``/``priority`` — онтологическое расширение, вклад которого меряют."""

    def evaluate(item: dict) -> dict:
        body: dict = {
            "query": item["question"],
            "limit": limit,
            "per_chapter": limit,
            # Регион набора: замер повторяет условия читателя этой страны.
            "region": item.get("region"),
        }
        if extra_terms:
            body["extra_terms"] = list(extra_terms)
        if priority:
            body["priority"] = list(priority)
        found = search.post("search", json=body).json()["results"]
        return {"found": [r["paragraph_id"] for r in found]}

    return evaluate


def router_evaluator(assistant: ServiceClient):
    def evaluate(item: dict) -> dict:
        return assistant.post(
            "internal/route",
            json={"question": item["question"], "selection": item.get("selection")},
        ).json()

    return evaluate


class ParagraphTexts:
    """Полный текст абзаца по ``paragraph_id`` из сервиса библиотеки — для судьи faithfulness.

    Кэш на процесс: одни и те же абзацы встречаются в разных ответах. Недоступная библиотека
    или отсутствующий абзац возвращают ``None`` — судья видит только начало абзаца из ссылки.
    """

    def __init__(self, library: ServiceClient | None) -> None:
        self.library = library
        self._cache: dict[str, str | None] = {}

    def __call__(self, paragraph_id: str) -> str | None:
        if paragraph_id in self._cache:
            return self._cache[paragraph_id]
        text = None
        if self.library is not None and paragraph_id:
            try:
                response = self.library.get(f"internal/paragraphs/{paragraph_id}")
                if response.status_code == 200:
                    found = response.json()
                    text = found.get("text") if isinstance(found, dict) else None
            except (ServiceUnavailable, ValueError):
                text = None
        self._cache[paragraph_id] = text
        return text


class Judge:
    """Оценщик на роли «сильная»: решение с обоснованием, расход — бюджет «наполнение»."""

    def __init__(self, llm: ServiceClient) -> None:
        self.llm = llm

    def _ask(self, template: str, data: dict[str, str], schema: dict = JUDGE_SCHEMA) -> dict:
        response = self.llm.post(
            "structured",
            json={
                "role": "strong",
                "template": template,
                "caller": "evaluation",
                "operation": "judge",
                "budget": "filling",
                "data": data,
                "json_schema": schema,
            },
        )
        response.raise_for_status()
        return response.json()["value"]

    def faithful(self, question: str, answer: str, passages: str) -> dict:
        return self._ask(
            "evaluation.judge.faithfulness",
            {"question": question, "answer": answer, "passages": passages},
        )

    def quality(self, question: str, answer: str) -> dict:
        return self._ask("evaluation.judge.quality", {"question": question, "answer": answer})

    def correctness(self, question: str, answer: str, reference: str) -> dict:
        return self._ask(
            "evaluation.judge.correctness",
            {"question": question, "answer": answer, "reference": reference},
        )

    def synthesis(self, question: str, answer: str, positions: list[dict]) -> dict:
        return self._ask(
            "evaluation.judge.synthesis",
            {
                "question": question,
                "answer": answer,
                "positions": _positions_block(positions),
            },
            SYNTHESIS_SCHEMA,
        )


def _positions_block(positions: list[dict]) -> str:
    lines = []
    for i, position in enumerate(positions, 1):
        author = position.get("author") or position.get("source") or "—"
        lines.append(
            f"{i}. {author} — {position.get('claim', '')} (stance: {position.get('stance', '')})"
        )
    return "\n".join(lines)


def _visitor_headers(item: dict) -> dict[str, str]:
    """Уникальный адрес на каждый элемент: иначе лимит посетителя (20/час) обрывает прогон.

    Ассистент считает читателя по ``X-Forwarded-For`` + User-Agent; одинаковый адрес у всех
    элементов набора упёрся бы в лимит ``visitor_per_hour``. Уникальный адрес на вопрос делает
    каждый элемент отдельным читателем — это условие замера, а не продукта.
    """
    return {"X-Forwarded-For": f"pilot-{item['item_id']}"}


def assistant_evaluator(assistant: ServiceClient, sources_only: bool = False):
    def evaluate(item: dict) -> dict:
        body = {
            "question": item["question"],
            "selection": item.get("selection"),
            "sources_only": sources_only or not item.get("has_answer", True),
            # Регион набора: ассистент отвечает так, как ответил бы читателю этой страны.
            "region": item.get("region"),
        }
        with assistant.stream("POST", "ask", json=body, headers=_visitor_headers(item)) as response:
            events = [json.loads(line) for line in response.iter_lines() if line.strip()]
        fragments = [e for e in events if e["type"] == "fragment"]
        done = next((e for e in events if e["type"] == "done"), {})
        stats = done.get("stats", {})
        kept = sum(len(f["citations"]) for f in fragments)
        return {
            "fragments": fragments,
            "refused": any(e["type"] in ("no_answer", "refused") for e in events),
            "passed": [c["paragraph_id"] for f in fragments for c in f["citations"]],
            "removed_citations": stats.get("removed_citations", 0),
            "citations_kept": kept,
            "first_fragment_ms": done.get("first_fragment_ms", 0),
            "total_ms": done.get("total_ms", 0),
            # Позиции онтологии: сколько предложено модели и покрыла ли их модель (fallback).
            # ``positions`` — детерминированный fallback-блок из потока (если модель не покрыла 2+).
            "positions_offered": done.get("positions_offered", 0),
            "positions_covered": done.get("positions_covered"),
            "positions": [e for e in events if e["type"] == "positions"],
        }

    return evaluate


def draft_questions(
    datasets: Datasets,
    dataset_id: int,
    llm: ServiceClient,
    search: ServiceClient,
    questions: list[str],
) -> int:
    """Черновая разметка моделью: кандидаты в абзацы и эталон — со статусом «черновик»."""
    added = 0
    for i, question in enumerate(questions):
        found = search.post(
            "search",
            json={"query": question, "limit": 8, "region": datasets.region(dataset_id)},
        ).json()["results"]
        passages = "\n\n".join(f"[{n + 1}] {r['text']}" for n, r in enumerate(found))
        response = llm.post(
            "structured",
            json={
                "role": "strong",
                "template": "evaluation.draft.question",
                "caller": "evaluation",
                "operation": "draft",
                "budget": "filling",
                "data": {"question": question, "passages": passages},
                "json_schema": {
                    "type": "object",
                    "required": ["type", "relevant", "answer"],
                    "properties": {
                        "type": {"type": "string"},
                        "relevant": {"type": "array", "items": {"type": "integer"}},
                        "answer": {"type": "string"},
                    },
                },
            },
        )
        response.raise_for_status()
        value = response.json()["value"]
        relevant = [found[n - 1]["paragraph_id"] for n in value["relevant"] if 0 < n <= len(found)]
        datasets.add(
            dataset_id,
            f"draft-{i}",
            {
                "question": question,
                "type": value["type"],
                "relevant": relevant,
                "reference": value["answer"],
            },
            status="draft",
        )
        added += 1
    return added
