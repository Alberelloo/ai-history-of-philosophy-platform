"""Точка входа ассистента: ``uvicorn philograph.assistant.main:app``."""

from __future__ import annotations

import os

from philograph import __version__
from philograph.assistant.app import build_app
from philograph.assistant.clients import LibraryHttp, LlmHttp, SearchHttp
from philograph.assistant.ontology import KnowledgeHttp, Ontology, OntologySteps
from philograph.assistant.service import Assistant
from philograph.platform import events
from philograph.platform.client import ServiceClient
from philograph.platform.health import Health

if os.environ.get("PHILOGRAPH_SEARCH_URL"):
    events.configure(sinks=[events.json_sink()])
    # Онтология — если задан сервис знаний; шаги — PHILOGRAPH_ASSISTANT_ONTOLOGY.
    # По умолчанию выключена: после GLM-извлечения замер 26.12 показал, что полный
    # контекст ухудшает quality/faithfulness; включать шаги можно только осознанно.
    _ontology = (
        Ontology(
            KnowledgeHttp(
                ServiceClient(
                    "knowledge",
                    os.environ["PHILOGRAPH_KNOWLEDGE_URL"],
                    # После наполнения онтологии хвост контекста может занимать несколько
                    # секунд; 5 с обрывали полезный контекст и оставляли knowledge
                    # досчитывать брошенный запрос. Основная оптимизация — в knowledge;
                    # этот запас покрывает естественный хвост без накопления очереди.
                    timeout=float(os.environ.get("PHILOGRAPH_KNOWLEDGE_TIMEOUT_SECONDS", "20")),
                )
            ),
            OntologySteps.parse(os.environ.get("PHILOGRAPH_ASSISTANT_ONTOLOGY", "none")),
        )
        if os.environ.get("PHILOGRAPH_KNOWLEDGE_URL")
        else None
    )
    _assistant = Assistant(
        SearchHttp(ServiceClient("search", os.environ["PHILOGRAPH_SEARCH_URL"], timeout=10)),
        LlmHttp(
            ServiceClient(
                "llm",
                os.environ["PHILOGRAPH_LLM_URL"],
                timeout=float(os.environ.get("PHILOGRAPH_ASSISTANT_LLM_TIMEOUT_SECONDS", "120")),
            )
        ),
        ontology=_ontology,
        # Названия глав в ссылках (N4) — если задан адрес библиотеки.
        library=LibraryHttp(
            ServiceClient("library", os.environ["PHILOGRAPH_LIBRARY_URL"] + "/api", timeout=3)
        )
        if os.environ.get("PHILOGRAPH_LIBRARY_URL")
        else None,
    )
    app = build_app(_assistant, Health("assistant", __version__))
