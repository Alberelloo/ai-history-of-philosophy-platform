"""Ассистент: маршрутизация → заданная цепочка поисков → ответ потоком с проверкой опоры.

Это не агент с циклами: число вызовов модели на вопрос ограничено заранее, а шаги каждого
типа вопроса описаны данными (``CHAINS``). Онтология (``ontology``) добавляет к поиску и
контексту то, что знает о сущностях вопроса; без неё цепочки работают только по поиску.
"""

from __future__ import annotations

import re
import time
from collections import defaultdict, deque
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from philograph.assistant.clients import LlmUnavailable
from philograph.assistant.grounding import FragmentStream, Passage
from philograph.assistant.ontology import Ontology, OntologyContext
from philograph.platform import events
from philograph.platform.client import ServiceUnavailable
from philograph.platform.clock import Clock, SystemClock
from philograph.platform.metrics import metrics

TYPES = ("local", "knowledge", "other_authors", "genesis", "map", "off_topic")

# Цепочки как данные: какие поиски, с какими фильтрами, каким шаблоном отвечать.
CHAINS: dict[str, dict[str, Any]] = {
    "local": {
        "template": "assistant.answer.local",
        "searches": [
            {"scope": "current", "limit": 6, "neighbors": 1},
            {"scope": "all", "limit": 6, "if_fewer_than": 3},
        ],
    },
    "knowledge": {
        "template": "assistant.answer.knowledge",
        "searches": [{"scope": "toggle", "limit": 8}],
    },
    "other_authors": {
        "template": "assistant.answer.other_authors",
        "searches": [{"scope": "others", "limit": 8, "per_chapter": 2}],
    },
    "genesis": {
        "template": "assistant.answer.genesis",
        "recipe": "genesis",  # линия графа, если онтология подключена
        "searches": [
            {"scope": "toggle", "limit": 8, "extra_terms": ["истоки", "предшественники", "впервые"]}
        ],
    },
    # Вид карты под просьбу читателя (assistant-map-view): подбор вида — отдельный вызов
    # быстрой модели; без вида цепочка отвечает как «база знаний».
    "map": {
        "template": "assistant.answer.map",
        "map_view": True,
        "fallback": "knowledge",
        "searches": [{"scope": "toggle", "limit": 8}],
    },
    "off_topic": {"refuse": True},
}

STRATA = ("events", "eras", "people", "works")
CANDIDATE_KINDS = {
    "person": "персона",
    "group": "направление или школа",
    "work": "труд",
    "concept": "понятие",
    "position": "позиция",
    "argument": "аргумент",
    "event": "событие",
    "era": "эпоха",
}
DROP_REASONS = {
    "not_on_map": "нет на карте",
    "unknown_code": "нет такого фильтра",
    "out_of_range": "вне раздела",
    "empty_result": "карта вышла бы пустой",
    "all_strata": "все страты свернуть нельзя",
}
MAP_NOTICES = {
    "no_candidates": "Собрать карту не из чего: в базе нет подходящих философов, школ, трудов "
    "или событий. Ответ — по библиотеке.",
    "unavailable": "Карту сейчас собрать не удалось. Ответ — по библиотеке.",
}

ROUTER_SCHEMA = {
    "type": "object",
    "required": ["type", "confidence", "names"],
    "properties": {
        "type": {"enum": list(TYPES)},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        "names": {"type": "array", "items": {"type": "string"}},
    },
}

events.define(
    "assistant.question.received",
    "info",
    "Ассистент получил вопрос",
    required=("question_length", "has_selection", "sources_only"),
)
events.define(
    "assistant.routed",
    "info",
    "Вопрос отнесён к типу",
    required=("type", "confidence", "fallback", "duration_ms"),
)
events.define(
    "assistant.searched", "info", "Шаг поиска цепочки выполнен", required=("scope", "results")
)
events.define(
    "assistant.refused",
    "info",
    "Ассистент отказал без вызова основной модели",
    required=("reason",),
)
events.define(
    "assistant.citation.invented",
    "warning",
    "Модель сослалась на непереданный абзац",
    required=("count",),
)
events.define(
    "assistant.answer.completed",
    "info",
    "Ответ ассистента завершён",
    required=(
        "type",
        "passages",
        "fragments",
        "grounded",
        "ungrounded",
        "hidden",
        "removed_citations",
        "removed_quotes",
        "llm_calls",
        "first_fragment_ms",
        "total_ms",
    ),
)
events.define(
    "assistant.answer.interrupted",
    "error",
    "Ответ ассистента оборвался",
    required=("type", "fragments"),
)
events.define(
    "assistant.map_view.drafted",
    "info",
    "Ассистент подобрал вид карты",
    required=("candidates", "fields", "dropped", "shown", "duration_ms"),
)
events.define(
    "assistant.map_view.failed",
    "warning",
    "Вид карты не подобран: ответ без карты",
    required=("reason",),
    optional=("error",),
)
events.define("assistant.stopped", "info", "Читатель остановил ответ", required=("fragments",))
events.define(
    "assistant.handoff", "info", "Граница книги: вопрос шире источника", required=("reason",)
)
events.define(
    "assistant.positions.offered",
    "info",
    "Ассистент передал модели позиции онтологии",
    required=("positions",),
)
events.define(
    "assistant.positions.covered",
    "info",
    "Ответ модели сам показал две или более позиции",
    required=("positions", "cited"),
)
events.define(
    "assistant.positions.fallback",
    "warning",
    "Ответ модели не показал позиции: добавлен блок из онтологии",
    required=("positions", "cited"),
)

STATUS_TITLES = {"verified": "проверено", "sourced": "по источникам", "generated": "сгенерировано"}


@dataclass
class AskRequest:
    question: str
    visitor: str
    selection: str | None = None
    selection_paragraphs: list[str] = field(default_factory=list)  # абзацы выделения
    source_id: str | None = None
    history: list[dict[str, str]] = field(default_factory=list)  # [{"question", "answer"}]
    sources_only: bool = False
    generation: bool = True  # генерация без опоры на источники (по умолчанию включена)
    scope: str = "all"  # переключатель источников: all | current
    context: str = "library"  # N12: "book" | "library" (по умолчанию library — старые клиенты)
    handoff_declined: bool = False  # читатель выбрал «Продолжить в рамках этого источника»
    handoff_reason: str | None = None  # broader | outside_book — для журнала
    region: str | None = None  # регион читателя; нет значения — неизвестный регион


@dataclass
class AssistantSettings:
    max_question_chars: int = 2000
    max_selection_chars: int = 4000
    router_threshold: float = 0.5
    max_llm_calls: int = 3
    history_turns: int = 3
    visitor_per_hour: int = 20


def answer_language(text: str) -> str:
    letters = re.findall(r"[^\W\d_]", text)
    cyr = sum(1 for c in letters if "Ѐ" <= c <= "ӿ")
    return (
        "русский"
        if letters and cyr / len(letters) >= 0.5
        else "английский"
        if letters
        else "русский"
    )


class VisitorLimit:
    def __init__(self, per_hour: int, clock: Clock) -> None:
        self.per_hour = per_hour
        self.clock = clock
        self.seen: dict[str, deque[float]] = defaultdict(deque)

    def check(self, visitor: str) -> int | None:
        """``None`` — можно; иначе через сколько секунд."""
        now = self.clock.now().timestamp()
        window = self.seen[visitor]
        while window and now - window[0] >= 3600:
            window.popleft()
        if len(window) >= self.per_hour:
            return int(3600 - (now - window[0])) + 1
        window.append(now)
        return None


class Assistant:
    def __init__(
        self,
        search,
        llm,
        *,
        settings: AssistantSettings | None = None,
        clock: Clock | None = None,
        ontology: Ontology | None = None,
        library=None,
    ) -> None:
        self.search = search
        self.llm = llm
        # Библиотека — для названий глав в ссылках (N4); без неё название главы не приходит.
        self.library = library
        self.settings = settings or AssistantSettings()
        self.clock = clock or SystemClock()
        self.ontology = ontology
        self.limits = VisitorLimit(self.settings.visitor_per_hour, self.clock)

    # --- маршрутизация ---

    def route(self, request: AskRequest) -> tuple[str, list[str]]:
        started = time.perf_counter()
        fallback = "local" if request.selection else "knowledge"
        try:
            value = self.llm.structured(
                "fast",
                "assistant.route",
                {
                    "question": request.question,
                    "selection": request.selection or "",
                    "history": self._history_summary(request),
                },
                ROUTER_SCHEMA,
                "route",
            )
            kind, confidence = value["type"], float(value["confidence"])
            names = value.get("names", [])
            used_fallback = confidence < self.settings.router_threshold
        except LlmUnavailable as exc:
            if exc.kind in ("budget_exhausted",):
                raise
            kind, confidence, names, used_fallback = fallback, 0.0, [], True
        except ServiceUnavailable:
            kind, confidence, names, used_fallback = fallback, 0.0, [], True
        if used_fallback and kind != "off_topic":
            kind = fallback
        duration = round((time.perf_counter() - started) * 1000, 2)
        events.emit(
            "assistant.routed",
            type=kind,
            confidence=confidence,
            fallback=used_fallback,
            duration_ms=duration,
        )
        return kind, names

    def _chapter_title(self, result: dict[str, Any]) -> str | None:
        """Название главы абзаца для подсказки ссылки (N4): от поиска, иначе из оглавления."""
        if result.get("chapter_title"):
            return result["chapter_title"]
        chapter = result.get("chapter_id")
        if not chapter or self.library is None:
            return None
        return self.library.chapter_titles(result["source_id"]).get(chapter) or None

    @staticmethod
    def _found_title(result: dict[str, Any]) -> str:
        """Подпись ссылки на найденный, но не пересказываемый абзац: источник и раздел."""
        parts = [result.get("source_title"), result.get("section_title")]
        return " — ".join(p for p in parts if p) or result.get("paragraph_id", "")

    def _history_summary(self, request: AskRequest) -> str:
        earlier = (
            request.history[: -self.settings.history_turns]
            if len(request.history) > self.settings.history_turns
            else []
        )
        recent = request.history[-self.settings.history_turns :]
        lines = []
        if earlier:
            lines.append("Раньше читатель спрашивал: " + "; ".join(h["question"] for h in earlier))
        for h in recent:
            lines.append(f"Вопрос: {h['question']}\nОтвет: {h.get('answer', '')[:1500]}")
        return "\n\n".join(lines)

    # --- поиск ---

    def _gather(
        self, kind: str, request: AskRequest, names: list[str], ctx: OntologyContext | None
    ) -> list[dict]:
        chain = CHAINS[kind]
        query_text = request.question
        if request.selection:
            query_text = f"{request.question}\n{request.selection}"
        found: list[dict] = []
        seen: set[str] = set()
        for step in chain["searches"]:
            if "if_fewer_than" in step and len(found) >= step["if_fewer_than"]:
                continue
            scope = step["scope"]
            if scope == "toggle":
                scope = "current" if request.scope == "current" and request.source_id else "all"
            query: dict[str, Any] = {
                "query": query_text[:2000],
                "limit": step["limit"],
                "region": request.region,
                "neighbors": step.get("neighbors", 0),
                "per_chapter": step.get("per_chapter", 3),
                "extra_terms": list(step.get("extra_terms", []))
                + names
                + (ctx.terms if ctx else []),
                # Приоритет: абзацы выделения и абзацы, где упомянуты сущности вопроса.
                "priority": list(
                    dict.fromkeys(
                        list(request.selection_paragraphs) + (ctx.priority if ctx else [])
                    )
                ),
            }
            if scope == "current" and request.source_id:
                query["sources"] = [request.source_id]
            if scope == "others" and request.source_id:
                query["exclude_sources"] = [request.source_id]
            results = self.search.search(**query)["results"]
            events.emit("assistant.searched", scope=scope, results=len(results))
            for r in results:
                if r["paragraph_id"] not in seen:
                    seen.add(r["paragraph_id"])
                    found.append(r)
        # Подтверждающие абзацы линии графа: модель видит их рядом с утверждениями.
        for p in ctx.paragraphs if ctx else []:
            if p["paragraph_id"] not in seen:
                seen.add(p["paragraph_id"])
                found.append({**p, "chapter_id": None, "section_title": "", "source_title": None})
        return found

    def _ontology(self, kind: str, request: AskRequest, names: list[str]) -> OntologyContext | None:
        if self.ontology is None:
            events.emit("assistant.ontology.skipped", reason="not_configured")
            return None
        text = (
            request.question
            if not request.selection
            else f"{request.question}\n{request.selection}"
        )
        return self.ontology.prepare(
            text=text,
            names=names,
            paragraphs=list(request.selection_paragraphs),
            recipe=CHAINS[kind].get("recipe"),
            textbook=request.source_id if request.scope == "current" else None,
            region=request.region,
        )

    # --- вид карты ---

    def _map_view(
        self, request: AskRequest, ctx: OntologyContext | None, calls: int
    ) -> tuple[dict[str, Any] | None, str | None, int]:
        """Вид карты под вопрос: кандидаты с карты → черновик модели → проверка сервером.
        Возвращает (вид, причина неудачи, число вызовов модели после подбора)."""
        if ctx is None or self.ontology is None:
            events.emit("assistant.map_view.failed", reason="ontology_unavailable")
            return None, "unavailable", calls
        textbook = request.source_id if request.scope == "current" else None
        only = textbook is not None
        try:
            options = self.ontology.map_options([e["id"] for e in ctx.entities], textbook, only)
        except ServiceUnavailable as exc:
            events.emit(
                "assistant.map_view.failed", reason="knowledge_unavailable", error=exc.reason
            )
            return None, "unavailable", calls
        candidates = options["candidates"]
        if not candidates:
            events.emit("assistant.map_view.failed", reason="no_candidates")
            return None, "no_candidates", calls
        # Ответ ещё нужен: подбор вида не должен съесть последний разрешённый вызов модели.
        if calls + 2 > self.settings.max_llm_calls:
            events.emit("assistant.map_view.failed", reason="call_limit")
            return None, "unavailable", calls
        keys = {f"c{i + 1}": c for i, c in enumerate(candidates)}
        groups = [k for k, c in keys.items() if c["kind"] == "group"]
        codes = options["codes"]

        def enum(values: list[str]) -> dict[str, Any]:
            return (
                {"type": "array", "items": {"enum": values}}
                if values
                else {
                    "type": "array",
                    "maxItems": 0,
                }
            )

        schema = {
            "type": "object",
            "required": ["sel", "groups", "from", "to", "caption"],
            "properties": {
                "sel": {"enum": [*keys, None]},
                "groups": enum(groups),
                "from": {"type": ["integer", "null"]},
                "to": {"type": ["integer", "null"]},
                "roles": enum(codes["roles"]),
                "kinds": enum(codes["kinds"]),
                "ekinds": enum(codes["ekinds"]),
                "verified": {"type": "boolean"},
                "lens": enum(list(STRATA)),
                "caption": {"type": "string", "maxLength": 120},
            },
        }

        def year(y: int) -> str:
            # Годы до н. э. — отрицательные числа (384 до н. э. = −383): модель видит оба вида.
            return f"{y} ({1 - y} до н. э.)" if y <= 0 else str(y)

        def years(c: dict[str, Any]) -> str:
            if c.get("from") is None:
                return "без дат"
            return year(c["from"]) if c["from"] == c["to"] else f"{year(c['from'])}–{year(c['to'])}"

        rng = options["range"]
        data = {
            "question": request.question,
            "candidates": "\n".join(
                f"{k} — {CANDIDATE_KINDS.get(c['kind'], c['kind'])} «{c['label']}», {years(c)}"
                for k, c in keys.items()
            ),
            "codes": "\n".join(f"{name}: {', '.join(v) or '—'}" for name, v in codes.items()),
            "range": f"{year(rng[0])}–{year(rng[1])}" if rng else "—",
            "answer_language": answer_language(request.question),
        }
        started = time.perf_counter()
        calls += 1
        try:
            draft = self.llm.structured("fast", "assistant.map.view", data, schema, "map_view")
        except (LlmUnavailable, ServiceUnavailable) as exc:
            events.emit(
                "assistant.map_view.failed",
                reason="draft_failed",
                error=getattr(exc, "kind", None) or getattr(exc, "reason", ""),
            )
            return None, "unavailable", calls
        caption = " ".join(str(draft.get("caption") or "").split())[:120]
        view = {
            "sel": keys[draft["sel"]]["id"] if draft.get("sel") in keys else None,
            "groups": [keys[g]["id"] for g in draft.get("groups", []) if g in keys],
            "from": draft.get("from"),
            "to": draft.get("to"),
            **{k: list(draft.get(k) or []) for k in ("roles", "kinds", "ekinds", "lens")},
            "verified": draft.get("verified") is True,
        }
        try:
            checked = self.ontology.map_view(view, textbook, only)
        except ServiceUnavailable as exc:
            events.emit(
                "assistant.map_view.failed", reason="knowledge_unavailable", error=exc.reason
            )
            return None, "unavailable", calls
        shown = checked["shown"]
        if shown["people"] + shown["works"] == 0:
            events.emit("assistant.map_view.failed", reason="empty_map")
            return None, "no_candidates", calls
        labels = {c["id"]: c["label"] for c in candidates}
        # Сущности вопроса, которых нет на карте (без дат, места, термины): читатель узнаёт,
        # что их нет, и может открыть карточку. Неоднозначные (вес < 1) не называем.
        missing = [
            {"field": "sel", "value": e["id"], "label": e["label"], "reason": "not_on_map"}
            for e in ctx.entities
            if e["weight"] >= 1.0 and e["id"] not in labels
        ]
        events.emit(
            "assistant.map_view.drafted",
            candidates=len(candidates),
            fields=sorted(k for k, v in checked["view"].items() if v not in (None, [], False)),
            dropped=len(checked["dropped"]) + len(missing),
            shown=shown,
            duration_ms=round((time.perf_counter() - started) * 1000, 2),
        )
        return (
            {
                "href": checked["href"],
                "caption": caption,
                "shown": shown,
                "view": checked["view"],
                "labels": labels,
                "dropped": missing
                + [
                    {**d, "label": d.get("label") or labels.get(d["value"], str(d["value"]))}
                    for d in checked["dropped"]
                ],
            },
            None,
            calls,
        )

    @staticmethod
    def _map_view_block(found: dict[str, Any]) -> str:
        """Вид карты для модели ответа: что на карте и что не вошло — без идентификаторов."""
        view, labels = found["view"], found["labels"]
        lines = []
        if view["sel"]:
            lines.append(f"Выбрано: {labels.get(view['sel'], view['sel'])}")
        if view["groups"]:
            lines.append(
                "Направления и школы: " + ", ".join(labels.get(g, g) for g in view["groups"])
            )
        if view["from"] is not None or view["to"] is not None:
            lines.append(f"Годы: {view['from'] or '…'}–{view['to'] or '…'}")
        for key, title in (("roles", "Роли"), ("kinds", "Виды трудов"), ("ekinds", "Виды событий")):
            if view[key]:
                lines.append(f"{title}: {', '.join(view[key])}")
        lines.append(
            f"На карте видно: персон {found['shown']['people']}, трудов и идей "
            f"{found['shown']['works']}"
        )
        if found["dropped"]:
            lines.append(
                "Не вошло: "
                + "; ".join(
                    f"{d['label']} — {DROP_REASONS.get(d['reason'], d['reason'])}"
                    for d in found["dropped"]
                )
            )
        return "\n".join(lines)

    # --- ответ ---

    def ask(self, request: AskRequest) -> Iterator[dict[str, Any]]:
        started = time.perf_counter()
        events.emit(
            "assistant.question.received",
            question_length=len(request.question),
            has_selection=bool(request.selection),
            sources_only=request.sources_only,
        )
        if (
            len(request.question) > self.settings.max_question_chars
            or len(request.selection or "") > self.settings.max_selection_chars
        ):
            events.emit("assistant.refused", reason="too_long")
            yield {
                "type": "refused",
                "reason": "too_long",
                "message": "Слишком длинный фрагмент или вопрос: выделите меньше.",
            }
            return
        wait = self.limits.check(request.visitor)
        if wait is not None:
            events.emit("assistant.refused", reason="visitor_limit")
            yield {
                "type": "unavailable",
                "reason": "visitor_limit",
                "retry_after_seconds": wait,
                "message": f"Слишком много вопросов подряд. Спросите снова через "
                f"{max(1, wait // 60)} мин.",
            }
            return
        if not request.question.strip() and request.selection:
            request.question = "Объясни этот фрагмент."
        try:
            kind, names = self.route(request)
        except LlmUnavailable:
            yield from self._unavailable("budget_exhausted")
            return
        # N12: вопрос шире книги — граница без составления ответа (5.10).
        if request.context == "book" and kind == "other_authors" and not request.handoff_declined:
            events.emit("assistant.handoff", reason="broader")
            yield {"type": "handoff", "reason": "broader"}
            yield {
                "type": "done",
                "kind": kind,
                "stats": {"fragments": 0, "grounded": 0, "ungrounded": 0, "hidden": 0},
                "passages": 0,
                "llm_calls": 0,
                "total_ms": round((time.perf_counter() - started) * 1000, 2),
                "answer_language": answer_language(request.question),
            }
            return
        calls = 1
        if CHAINS[kind].get("refuse"):
            events.emit("assistant.refused", reason="off_topic")
            yield {
                "type": "refused",
                "reason": "off_topic",
                "message": "Я помогаю разбираться с материалами по философии.",
            }
            return
        ctx = self._ontology(kind, request, names)
        found_view: dict[str, Any] | None = None
        if CHAINS[kind].get("map_view"):
            yield {"type": "stage", "name": "map_view"}
            found_view, problem, calls = self._map_view(request, ctx, calls)
            if found_view is None:
                yield {"type": "notice", "kind": "map_" + problem, "message": MAP_NOTICES[problem]}
                kind = CHAINS[kind]["fallback"]
        yield {"type": "stage", "name": "searching"}
        try:
            results = self._gather(kind, request, names, ctx)
        except ServiceUnavailable:
            yield {
                "type": "unavailable",
                "reason": "search_unavailable",
                "message": "Ответ временно недоступен: поиск не отвечает.",
            }
            return
        strict = request.sources_only or not request.generation
        # Абзацы без разрешения внешней обработки модели не передаются (группа 7): читатель
        # получает пометку «найдено в источниках, не пересказывается» со ссылками на них.
        model_results = [r for r in results if r.get("external", True)]
        hidden = [r for r in results if not r.get("external", True)]
        if hidden:
            yield {
                "type": "notice",
                "kind": "found_not_retold",
                "message": "Найдено в источниках, не пересказывается.",
                "suggestions": [
                    {"paragraph_id": r["paragraph_id"], "title": self._found_title(r)}
                    for r in hidden
                ],
            }
        if not model_results and strict:
            events.emit("assistant.refused", reason="no_sources")
            yield {
                "type": "no_answer",
                "message": "В источниках ответа не нашлось.",
                "suggestions": [],
            }
            return
        passages = {
            i + 1: Passage(
                i + 1,
                r["paragraph_id"],
                r["source_id"],
                r.get("chapter_id"),
                r.get("section_title") or "",
                r["text"],
                quoting=r.get("quoting", True),
                source_title=r.get("source_title"),
                chapter_title=self._chapter_title(r),
                paragraph_start=r["text"][:120],
            )
            for i, r in enumerate(model_results)
        }
        # Утверждения онтологии — под своими номерами, проверяются так же, как абзацы.
        for s in ctx.statements if ctx else []:
            number = len(passages) + 1
            passages[number] = Passage(
                number,
                s["evidence"][0]["paragraph_id"] if s["evidence"] else "",
                s["sources"][0] if s["sources"] else "",
                None,
                f"утверждение: {s['text']}",
                s["text"],
                kind="statement",
                statement_id=s["id"],
                grounds=s["status"] in ("verified", "sourced"),
                entity_id=s.get("entity_id"),
            )
        paragraphs = [p for p in passages.values() if p.kind == "paragraph"]
        if kind == "other_authors":
            # Ответ по авторам: абзацы сгруппированы по источникам.
            titles = {
                r["source_id"]: r.get("source_title") or r["source_id"] for r in model_results
            }
            paragraphs.sort(key=lambda p: (titles.get(p.source_id, ""), p.number))
        if not model_results:
            yield {
                "type": "notice",
                "kind": "no_library_support",
                "message": "Ответ составлен без опоры на библиотеку.",
            }
        data = {
            "question": request.question,
            "history": self._history_summary(request),
            "answer_language": answer_language(request.question),
            "passages": self._passages_block(kind, paragraphs, model_results),
        }
        statements = [p for p in passages.values() if p.kind == "statement"]
        if statements:
            data["statements"] = "\n".join(
                f"[{p.number}] {s['text']} "
                f"(так считает: {', '.join(s['attributed_to']) or 'не указано'}; "
                f"статус: {STATUS_TITLES.get(s['status'], s['status'])})"
                for p, s in zip(statements, ctx.statements, strict=True)
            )
        positions = ctx.positions if ctx is not None else []
        # Покрыл ли ответ 2+ позиций сам (True) или понадобился fallback-блок (False);
        # None — позиций меньше двух, проверка покрытия не выполнялась. Входит в событие done
        # для оценочного стенда: сколько позиций предложено модели и был ли fallback.
        positions_covered: bool | None = None
        if positions:
            data["positions"] = self._positions_block(positions, passages)
            events.emit("assistant.positions.offered", positions=len(positions))
        if kind not in ("knowledge", "map"):
            data["selection"] = request.selection or ""
        if found_view is not None:
            data["map_view"] = self._map_view_block(found_view)
        stream = FragmentStream(passages)
        stats = {
            "fragments": 0,
            "grounded": 0,
            "ungrounded": 0,
            "hidden": 0,
            "removed_citations": 0,
            "removed_quotes": 0,
        }
        first_ms = -1.0
        calls += 1
        assert calls <= self.settings.max_llm_calls
        cited_book = False  # N12: хоть один фрагмент опёрся на абзац книги панели
        cited_statements: set[str] = set()
        cited_paragraphs: set[str] = set()

        def emit_fragments(fragments) -> Iterator[dict[str, Any]]:
            nonlocal first_ms, cited_book
            for fragment in fragments:
                stats["removed_citations"] += fragment.removed_citations
                stats["removed_quotes"] += fragment.removed_quotes
                if fragment.removed_citations:
                    events.emit("assistant.citation.invented", count=fragment.removed_citations)
                if ctx is not None and "verification" in self.ontology.steps:
                    problems = self.ontology.check(fragment.text, ctx)
                    if problems:
                        fragment.contradicts = problems
                        fragment.grounded = False  # противоречит проверенному утверждению
                if not fragment.grounded and strict:
                    stats["hidden"] += 1
                    continue
                stats["fragments"] += 1
                stats["grounded" if fragment.grounded else "ungrounded"] += 1
                if fragment.grounded:
                    for p in fragment.citations:
                        if p.statement_id:
                            cited_statements.add(p.statement_id)
                        if p.paragraph_id:
                            cited_paragraphs.add(p.paragraph_id)
                if request.source_id and any(
                    p.source_id == request.source_id for p in fragment.citations
                ):
                    cited_book = True
                if first_ms < 0:
                    first_ms = round((time.perf_counter() - started) * 1000, 2)
                    metrics.observe("assistant.first_fragment_ms", first_ms)
                yield {"type": "fragment", **fragment.to_json()}

        yield {"type": "stage", "name": "composing", "found": len(passages)}
        try:
            try:
                for item in self.llm.stream("main", CHAINS[kind]["template"], data, "answer"):
                    if item["type"] == "delta":
                        yield from emit_fragments(stream.feed(item["text"]))
                    elif item["type"] == "error":
                        yield from emit_fragments(stream.finish())
                        events.emit(
                            "assistant.answer.interrupted",
                            type=kind,
                            fragments=stats["fragments"],
                            error_kind="stream_broken",
                        )
                        yield {
                            "type": "error",
                            "message": "Ответ оборвался. Можно повторить.",
                            "retry": True,
                        }
                        return
            except LlmUnavailable as exc:
                yield from self._unavailable(exc.kind)
                return
            yield from emit_fragments(stream.finish())
        except GeneratorExit:
            events.emit("assistant.stopped", fragments=stats["fragments"])
            raise
        # Позиции показываем при двух и более трактовках или при спорном утверждении
        # (разногласие сохраняется, даже если позиция одна).
        disputed = any(p["axis"] == "dispute" for p in positions)
        if len(positions) >= 2 or disputed:
            cited = sum(
                1
                for p in positions
                if p["statement_id"] in cited_statements
                or any(e["paragraph_id"] in cited_paragraphs for e in p["evidence"])
            )
            # Fallback — только позиции с реальной опорой (абзацем подтверждения); без опоры
            # позицию не выдаём за подтверждённую.
            grounded = [p for p in positions if p["evidence"]]
            required = 2 if len(positions) >= 2 else 1
            if cited < required and grounded:
                positions_covered = False
                events.emit("assistant.positions.fallback", positions=len(grounded), cited=cited)
                yield {
                    "type": "positions",
                    "covered": False,
                    "positions": self._positions_payload(grounded, passages),
                }
            elif cited >= required:
                positions_covered = True
                events.emit("assistant.positions.covered", positions=len(positions), cited=cited)
        if strict and stats["fragments"] == 0:
            yield {
                "type": "no_answer",
                "message": "В источниках ответа не нашлось.",
                "suggestions": [
                    {"paragraph_id": p.paragraph_id, "title": p.title}
                    for p in passages.values()
                    if p.kind == "paragraph"
                ][:3],
            }
        if ctx is not None and ctx.graph and stats["fragments"]:
            yield {"type": "suggestion", "kind": "graph", **ctx.graph}
        if found_view is not None:
            # Кнопка ведёт на проверенный сервером адрес; текст модели — только подпись.
            yield {
                "type": "suggestion",
                "kind": "map",
                "href": found_view["href"],
                "caption": found_view["caption"],
                "shown": found_view["shown"],
                "dropped": found_view["dropped"],
            }
        # N12: ответ составлен, но ни один фрагмент не опёрся на абзацы книги (5.10).
        if (
            request.context == "book"
            and request.source_id
            and stats["fragments"] > 0
            and not cited_book
            and not request.handoff_declined
        ):
            events.emit("assistant.handoff", reason="outside_book")
            yield {"type": "handoff", "reason": "outside_book"}
        total = round((time.perf_counter() - started) * 1000, 2)
        events.emit(
            "assistant.answer.completed",
            type=kind,
            passages=len(passages),
            llm_calls=calls,
            first_fragment_ms=first_ms,
            total_ms=total,
            **stats,
        )
        yield {
            "type": "done",
            "kind": kind,
            "stats": stats,
            "passages": len(passages),
            "llm_calls": calls,
            "first_fragment_ms": first_ms,
            "total_ms": total,
            "positions_offered": len(positions),
            "positions_covered": positions_covered,
            "answer_language": answer_language(request.question),
        }

    @staticmethod
    def _passages_block(kind: str, paragraphs: list[Passage], results: list[dict]) -> str:
        titles = {r["source_id"]: r.get("source_title") or "" for r in results}
        lines, current = [], None
        for p in paragraphs:
            if kind == "other_authors" and titles.get(p.source_id) != current:
                current = titles.get(p.source_id)
                lines.append(f"Источник: {current or p.source_id}")
            lines.append(
                f"[{p.number}] {p.title}\n{p.text}"
                + ("" if p.quoting else "\n(пересказывай, не цитируй дословно)")
            )
        return "\n\n".join(lines)

    @staticmethod
    def _positions_block(positions: list[dict[str, Any]], passages: dict[int, Passage]) -> str:
        """Позиции для модели: различимые трактовки с авторами, статусом и ссылкой на опору —
        абзац подтверждения (если передан) или утверждение. Спорное показано двумя сторонами."""
        number_of = {p.statement_id: p.number for p in passages.values() if p.statement_id}
        paragraph_no = {
            p.paragraph_id: p.number
            for p in passages.values()
            if p.kind == "paragraph" and p.paragraph_id
        }
        lines = []
        for p in positions:
            who = ", ".join(p["authors"]) or "не указано"
            against = f"; оспаривают: {', '.join(p['disputed_by'])}" if p["disputed_by"] else ""
            status = STATUS_TITLES.get(p["status"], p["status"])
            consensus = "" if p["consensus"] == "unknown" else f"; согласие: {p['consensus']}"
            refs = [n for e in p["evidence"] if (n := paragraph_no.get(e["paragraph_id"]))]
            if refs:
                marker = f" [абзацы {', '.join(str(n) for n in refs[:3])}]"
            elif p["statement_id"] in number_of:
                marker = f" [утверждение {number_of[p['statement_id']]}]"
            else:
                marker = ""
            line = (
                f"Позиция: {p['claim']} (так считает: {who}{against}; статус: {status}{consensus})"
            )
            lines.append(f"{line}{marker}")
        return "\n".join(lines)

    @staticmethod
    def _positions_payload(
        positions: list[dict[str, Any]], passages: dict[int, Passage]
    ) -> list[dict[str, Any]]:
        """Позиции для клиента/оценщика: подтверждающие абзацы с подписями для ссылок."""
        para = {p.paragraph_id: p for p in passages.values() if p.kind == "paragraph"}
        enriched = []
        for p in positions:
            evidence = []
            for e in p["evidence"]:
                passage = para.get(e["paragraph_id"])
                evidence.append(
                    {
                        "paragraph_id": e["paragraph_id"],
                        "source_id": e["source_id"],
                        "title": passage.title if passage else None,
                        "source_title": passage.source_title if passage else None,
                    }
                )
            enriched.append({**p, "evidence": evidence})
        return enriched

    def _unavailable(self, kind: str) -> Iterator[dict[str, Any]]:
        if kind == "budget_exhausted":
            events.emit("assistant.refused", reason="budget_exhausted")
            yield {
                "type": "unavailable",
                "reason": "budget_exhausted",
                "message": "Сегодня ассистент недоступен, он заработает завтра. Чтение и "
                "карточки работают.",
            }
        else:
            events.emit("assistant.refused", reason="llm_unavailable")
            yield {
                "type": "unavailable",
                "reason": "llm_unavailable",
                "message": "Ассистент временно недоступен. Чтение и карточки работают.",
            }
