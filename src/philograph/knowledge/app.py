"""HTTP-интерфейс сервиса знаний, версия v1, и подписка на события библиотеки."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, Query, Request, Response
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import NoResultFound

from philograph import __version__
from philograph.knowledge.assist import STEPS, AssistantKnowledge
from philograph.knowledge.cards import Cards
from philograph.knowledge.catalog import Catalog, CatalogRejected
from philograph.knowledge.context import Context, ContextRejected
from philograph.knowledge.entities import EntityNotFound
from philograph.knowledge.epochs import EpochList
from philograph.knowledge.geo import PlaceLayer
from philograph.knowledge.graph import Graphs, RecipeNotApplicable, hidden_by_region, ndjson
from philograph.knowledge.map import MapViews, SectionMap
from philograph.knowledge.mentions import Mentions
from philograph.knowledge.polities import (
    BadYear,
    PolitiesUnavailable,
    PolityLayer,
    parse_year,
    reject_year,
)
from philograph.knowledge.portraits import PortraitNotFound, Portraits, content_type
from philograph.knowledge.registry import RegistryError
from philograph.knowledge.review import Review
from philograph.knowledge.statements import Statements
from philograph.operator.access import (
    SESSION_COOKIE,
    ActionLog,
    InvalidPassword,
    LoginLocked,
    OperatorAuth,
    Session,
    require,
)
from philograph.platform.client import ServiceClient, ServiceUnavailable
from philograph.platform.health import Health
from philograph.platform.queue import Job, Queue
from philograph.platform.web import UserFacingError, create_app

EVENTS = ("source.published", "source.unpublished", "source.deleted", "source.metadata_registered")
REGION_HEADER = "X-Philograph-Region"


def closed_sources(client: ServiceClient, region: str | None) -> frozenset[str]:
    """Идентификаторы источников, закрытых для читателя, из ``GET /internal/access``.

    Регион приходит заголовком ``X-Philograph-Region`` от шлюза или в теле запроса ассистента.
    Библиотека сама нормализует значение; без региона она считает его неизвестным и закрывает
    все ограниченные источники. В ``hidden`` — источники без права показа (in_copyright/unknown):
    их текст и цитаты читателю не отдаются, но производные факты (сущности, связи) остаются.
    Недоступная библиотека поднимает ``ServiceUnavailable``.
    """
    params = {"region": region} if region else None
    response = client.get("internal/access", params=params)
    body = response.json()
    return frozenset(list(body.get("closed", [])) + list(body.get("hidden", [])))


def library_paragraphs(client: ServiceClient):
    """Текст абзаца — только через интерфейс библиотеки."""

    def text(paragraph_id: str) -> str | None:
        response = client.get(f"internal/paragraphs/{paragraph_id}")
        return response.json()["text"] if response.status_code == 200 else None

    return text


def without_closed(statement: dict[str, Any], closed: frozenset[str]) -> dict[str, Any]:
    """Утверждение без подтверждений и атрибуций закрытых источников.

    Сырые маршруты (``/entities/{id}/statements`` и ``/graph``) отдают утверждения как есть;
    через шлюз они доступны читателю, поэтому цитаты, ссылки на абзацы и атрибуция источников
    закрытых для региона источников снимаются так же, как в карточке и графе.
    """
    if not closed:
        return statement
    return {
        **statement,
        "evidence": [e for e in statement.get("evidence", []) if e.get("source_id") not in closed],
        "attributions": [
            a for a in statement.get("attributions", []) if not hidden_by_region(a, closed)
        ],
    }


class Login(BaseModel):
    password: str


class Decision(BaseModel):
    decision: str
    changes: dict[str, Any] | None = None


class GraphRequest(BaseModel):
    entity_id: str
    recipe: str
    depth: int | None = None
    textbook: str | None = None  # выбранный учебник читателя
    only_textbook: bool = False  # переключатель «только выбранный учебник»
    generation: bool = True
    visitor_limited: bool = False  # ставит шлюз, когда посетитель исчерпал лимит


class AssistantContextRequest(BaseModel):
    text: str
    names: list[str] = []
    paragraphs: list[str] = []  # абзацы выделенного фрагмента
    steps: list[str] = list(STEPS)
    recipe: str | None = None
    textbook: str | None = None  # режим «только выбранный учебник»
    region: str | None = None  # регион читателя от ассистента (вызов сервис-сервис)


class MapViewRequest(BaseModel):
    """Черновик вида карты; лишние поля и значения не того типа сервер отбрасывает сам."""

    sel: str | None = None
    groups: list[Any] = []
    from_: Any = Field(default=None, alias="from")
    to: Any = None
    roles: list[Any] = []
    kinds: list[Any] = []
    ekinds: list[Any] = []
    verified: bool = False
    lens: list[Any] = []
    textbook: str | None = None
    only_textbook: bool = False


class MapOptionsRequest(BaseModel):
    entities: list[str] = []
    textbook: str | None = None
    only_textbook: bool = False


class SampleRequest(BaseModel):
    relation: str
    size: int = 20
    seed: int | None = None


def build_app(
    statements: Statements,
    health: Health | None = None,
    *,
    review: Review | None = None,
    auth: OperatorAuth | None = None,
    cards: Cards | None = None,
    mentions: Mentions | None = None,
    graphs: Graphs | None = None,
    assistant: AssistantKnowledge | None = None,
    library: ServiceClient | None = None,
    portraits: Portraits | None = None,
    actions: ActionLog | None = None,
    section_map: SectionMap | None = None,
    catalog: Catalog | None = None,
    place_layer: PlaceLayer | None = None,
    polity_layer: PolityLayer | None = None,
) -> FastAPI:
    app = create_app("knowledge", __version__, health or Health("knowledge", __version__))
    router = APIRouter(prefix="/v1")
    entities = statements.entities

    def _closed_for(region: str | None) -> frozenset[str]:
        """Множество закрытых источников для запроса; без библиотеки фильтр выключен."""
        if library is None:
            return frozenset()
        try:
            return closed_sources(library, region)
        except ServiceUnavailable as exc:
            raise UserFacingError(
                "Сервис знаний временно недоступен",
                status=503,
                kind="knowledge_unavailable",
            ) from exc

    def region_closed(request: Request) -> frozenset[str]:
        return _closed_for(request.headers.get(REGION_HEADER))

    @router.get("/entities")
    def find(name: str) -> list[dict[str, Any]]:
        return entities.find(name)

    @router.get("/entities/{entity_id}")
    def entity(entity_id: str) -> dict[str, Any]:
        return entities.get(entity_id)

    @router.get("/entities/{entity_id}/statements")
    def about(
        entity_id: str,
        family: list[str] = Query(default=[]),
        attributed_to: str | None = None,
        closed: frozenset[str] = Depends(region_closed),
    ) -> list[dict[str, Any]]:
        rows = statements.about(entity_id, families=family or None, attributed_to=attributed_to)
        return [without_closed(row, closed) for row in rows]

    @router.get("/graph")
    def graph(
        recipe: str,
        start: list[str] = Query(),
        depth: int | None = None,
        attributed_to: str | None = None,
        closed: frozenset[str] = Depends(region_closed),
    ) -> dict[str, Any]:
        try:
            result = statements.traverse(recipe, start, depth=depth, attributed_to=attributed_to)
        except RegistryError as exc:
            raise UserFacingError(str(exc), status=400, kind="recipe_not_applicable") from exc
        return {
            **result,
            "edges": [without_closed(edge, closed) for edge in result["edges"]],
        }

    if catalog is not None:

        @router.get("/catalog")
        def catalog_list(
            request: Request,
            q: str | None = None,
            types: list[str] = Query(default=[], alias="type"),
            epoch: str | None = None,
            textbook: str | None = None,
            sort: str | None = None,
            page: str | None = None,
            limit: str | None = None,
            lang: str | None = None,
        ) -> dict[str, Any]:
            """Справочник из снимка онтологии, без модели. Регион (заголовок шлюза) нужен
            только фильтру по разделу: библиотека спрашивается лишь при ``textbook``."""
            try:
                return catalog.list(
                    q=q,
                    types=types,
                    epoch=epoch,
                    textbook=textbook,
                    sort=sort,
                    page=page,
                    limit=limit,
                    lang=lang,
                    closed=lambda: region_closed(request),
                )
            except CatalogRejected as exc:
                raise UserFacingError(str(exc), status=400, kind=exc.kind) from exc

        epoch_list = EpochList(catalog)

        @router.get("/epochs")
        def epochs_list() -> dict[str, Any]:
            """Эпохи по времени с нечёткими границами, источником датировки и счётчиками по
            видам; без датировки — в ``undated``. Снимок справочника, без модели."""
            return epoch_list.list()

        context = Context(catalog)

        @router.get("/context")
        def context_of(
            request: Request,
            epoch: str | None = None,
            from_: str | None = Query(default=None, alias="from"),
            to: str | None = None,
            kinds: str | None = None,
            verified: str | None = None,
            textbook: str | None = None,
            lang: str | None = None,
        ) -> dict[str, Any]:
            """Исторический контекст эпохи (``epoch``) или окна времени (``from``, ``to``):
            события со связями «стимулировало», без модели и без цитат. Подтверждения
            и атрибуции закрытых для региона (заголовок шлюза) источников снимаются."""
            try:
                return context.get(
                    epoch=epoch,
                    from_=from_,
                    to=to,
                    kinds=kinds,
                    verified=verified,
                    textbook=textbook,
                    lang=lang,
                    closed=lambda: region_closed(request),
                )
            except ContextRejected as exc:
                raise UserFacingError(str(exc), status=400, kind=exc.kind) from exc

    if section_map is not None:

        @router.get("/map")
        def map_of(textbook: str | None = None, only_textbook: bool = False) -> dict[str, Any]:
            """Карта раздела из сохранённых утверждений, без модели. Цитат и атрибуций в ней
            нет — подробности связи клиент берёт из ``/entities/{id}/statements``."""
            return section_map.build(textbook=textbook, only_textbook=only_textbook)

        # Слой мест — на той же карте и том же снимке (geo-timeline).
        places = place_layer or PlaceLayer(section_map, section_map.snapshots)

        @router.get("/map/places")
        def map_places(textbook: str | None = None, only_textbook: bool = False) -> dict[str, Any]:
            """Географический слой карты: места с координатами, размещения персон и событий
            карты, сущности без места. Без модели и внешних запросов; цитат нет."""
            return places.build(textbook=textbook, only_textbook=only_textbook)

        views = MapViews(section_map)

        @router.post("/map/view")
        def map_view(body: MapViewRequest) -> dict[str, Any]:
            """Проверка вида карты: на карте остаётся только то, что в ней есть; адрес — тот
            же, что пишет клиент. Без модели."""
            draft = body.model_dump(by_alias=True, exclude={"textbook", "only_textbook"})
            return views.normalize(draft, textbook=body.textbook, only_textbook=body.only_textbook)

        @router.post("/internal/assistant/map-options")
        def map_options(body: MapOptionsRequest) -> dict[str, Any]:
            """Только для ассистента: что из сущностей вопроса есть на карте, коды фильтров."""
            return views.options(
                body.entities[:20], textbook=body.textbook, only_textbook=body.only_textbook
            )

    # Исторические границы (add-historical-polities): без артефакта — 503, глобус остаётся
    # на современной карте.
    polities = polity_layer or PolityLayer(None)

    @router.get("/map/polities")
    def map_polities(year: str | None = None) -> Response:
        """Политические образования, активные на год ``year`` (Cliopatria): название,
        статус названия, Wikidata-id, упрощённая геометрия, интервал постоянного набора
        и атрибуция. Из артефакта сборки, без модели и внешних запросов."""
        try:
            value = parse_year(year)
        except BadYear as exc:
            reject_year()
            raise UserFacingError(
                "Год — целое число от −9999 до 9999", status=400, kind="bad_year"
            ) from exc
        try:
            body = polities.serve(value)
        except PolitiesUnavailable as exc:
            raise UserFacingError(
                "Исторические границы недоступны", status=503, kind="polities_unavailable"
            ) from exc
        return Response(body, media_type="application/json")

    if assistant is not None:

        @router.post("/internal/assistant/context")
        def assistant_context(body: AssistantContextRequest) -> dict[str, Any]:
            """Только для ассистента: шлюз внутренние адреса наружу не пропускает."""
            return assistant.context(
                text=body.text[:4000],
                names=body.names[:10],
                paragraphs=body.paragraphs[:50],
                steps=[s for s in body.steps if s in STEPS],
                recipe=body.recipe,
                textbook=body.textbook,
                closed=_closed_for(body.region),
            )

        @router.post("/internal/assistant/positions")
        def assistant_positions(body: AssistantContextRequest) -> dict[str, Any]:
            """Только для ассистента: быстрый путь только для позиций, без тяжёлой проверки."""
            return assistant.positions(
                text=body.text[:4000],
                names=body.names[:10],
                paragraphs=body.paragraphs[:50],
                textbook=body.textbook,
                closed=_closed_for(body.region),
            )

    if graphs is not None:

        @router.get("/entities/{entity_id}/recipes")
        def recipes(entity_id: str) -> list[dict[str, Any]]:
            return graphs.recipes_for(entity_id)

        @router.get("/graph/edges/{statement_id}")
        def edge(
            statement_id: str,
            textbook: str | None = None,
            closed: frozenset[str] = Depends(region_closed),
        ) -> dict[str, Any]:
            """Подробности одной связи карты в том же виде, что рёбра потока графа."""
            try:
                statement = graphs.statements.get(statement_id)
            except NoResultFound as exc:
                raise UserFacingError(
                    "Связь не найдена", status=404, kind="edge_not_found"
                ) from exc
            if statement["status"] == "rejected":
                raise UserFacingError("Связь не найдена", status=404, kind="edge_not_found")
            return graphs.edge(statement, textbook, closed)

        @router.post("/graph/build")
        def build(
            body: GraphRequest, closed: frozenset[str] = Depends(region_closed)
        ) -> StreamingResponse:
            """Поток графа: сохранённое сразу, достроенное моделью — по мере появления."""
            try:
                graphs.check_recipe(body.entity_id, body.recipe)
            except RecipeNotApplicable as exc:
                raise UserFacingError(
                    "Этот рецепт не подходит сущности, выберите другой",
                    status=400,
                    kind="recipe_not_applicable",
                    details={"suggestions": exc.suggestions},
                ) from exc
            except RegistryError as exc:
                raise UserFacingError(str(exc), status=400, kind="unknown_recipe") from exc
            items = graphs.build(
                body.entity_id,
                body.recipe,
                depth=body.depth,
                textbook=body.textbook,
                only_textbook=body.only_textbook,
                generation=body.generation,
                visitor_limited=body.visitor_limited,
                closed=closed,
            )
            return StreamingResponse(ndjson(items), media_type="application/x-ndjson")

    if mentions is not None:

        @router.get("/mentions")
        def mentions_of(
            targets: str, closed: frozenset[str] = Depends(region_closed)
        ) -> list[dict[str, Any]]:
            """Упоминания для абзацев главы; без онтологии клиент показывает текст без них."""
            return mentions.for_targets([x for x in targets.split(",") if x][:500], closed)

        @router.get("/entities/{entity_id}/where")
        def where(
            entity_id: str, closed: frozenset[str] = Depends(region_closed)
        ) -> list[dict[str, Any]]:
            return mentions.where_to_read(entity_id, closed)

    if cards is not None:

        @router.get("/entities/{entity_id}/card")
        def card(
            entity_id: str,
            attributed_to: str | None = None,
            generation: bool = True,
            textbook: str | None = None,
            closed: frozenset[str] = Depends(region_closed),
        ) -> dict[str, Any]:
            try:
                return cards.card(
                    entity_id,
                    attributed_to=attributed_to,
                    generation=generation,
                    textbook=textbook,
                    closed=closed,
                )
            except EntityNotFound as exc:
                raise UserFacingError(
                    "Карточка не найдена", status=404, kind="entity_not_found"
                ) from exc

        @router.post("/entities/{entity_id}/description")
        def describe(entity_id: str, generation: bool = True) -> StreamingResponse:
            def lines():
                for item in cards.describe(entity_id, generation=generation):
                    yield json.dumps(item, ensure_ascii=False) + "\n"

            return StreamingResponse(lines(), media_type="application/x-ndjson")

    if portraits is not None:

        @router.get("/portraits/{portrait_id}")
        def portrait(portrait_id: int) -> Response:
            """Файл изображения: только подтверждённое и нескрытое, кешируется навсегда."""
            row = portraits.get(portrait_id)
            if row is None or row["status"] != "approved" or row["hidden"]:
                raise UserFacingError("Портрет не найден", status=404, kind="portrait_not_found")
            try:
                data = portraits.files.get(row["file_id"])
            except FileNotFoundError:
                raise UserFacingError(
                    "Портрет не найден", status=404, kind="portrait_not_found"
                ) from None
            return Response(
                content=data,
                media_type=content_type(data),
                headers={
                    "ETag": row["file_id"],
                    "Cache-Control": "public, max-age=31536000, immutable",
                },
            )

    if auth is not None:
        _login_route(router, auth)
    if review is not None and auth is not None:
        _review_routes(router, review, auth)
    if portraits is not None and auth is not None:
        _portrait_routes(router, portraits, actions, auth)
    app.include_router(router)
    return app


def _login_route(router: APIRouter, auth: OperatorAuth) -> None:
    """Вход оператора: общий для всех страниц проверки (онтология, портреты)."""

    @router.post("/operator/login")
    def login(body: Login, request: Request, response: Response) -> dict[str, str]:
        address = request.headers.get(
            "X-Forwarded-For", request.client.host if request.client else "?"
        )
        try:
            token = auth.login(body.password, address)
        except LoginLocked as exc:
            raise UserFacingError(
                "Слишком много попыток, попробуйте позже", status=429, kind="locked"
            ) from exc
        except InvalidPassword as exc:
            raise UserFacingError("Неверный пароль", status=401, kind="invalid") from exc
        response.set_cookie(SESSION_COOKIE, token, httponly=True, samesite="strict")
        return {"status": "ok"}


def _portrait_routes(
    router: APIRouter,
    portraits: Portraits,
    actions: ActionLog | None,
    auth: OperatorAuth,
) -> None:
    """Проверка портретов: только оператор с правом «проверять портреты», иначе 404."""
    guard = Depends(require(auth, "review_portraits"))

    @router.get("/review/portraits")
    def queue(status: str | None = "draft", session: Session = guard) -> list[dict[str, Any]]:
        return portraits.queue(status)

    @router.post("/review/portraits/{portrait_id}")
    def decide(
        portrait_id: int,
        action: str,
        session: Session = guard,
    ) -> dict[str, str]:
        """``approve`` | ``hide`` | ``show`` | ``main``. Действие пишется в журнал оператора."""
        if action not in ("approve", "hide", "show", "main"):
            raise UserFacingError(
                "Неизвестное действие с портретом", status=400, kind="unknown_action"
            )
        try:
            if action == "approve":
                portraits.approve(portrait_id, session.actor)
            elif action == "hide":
                portraits.hide(portrait_id, session.actor)
            elif action == "show":
                portraits.show(portrait_id, session.actor)
            else:
                portraits.make_main(portrait_id, session.actor)
        except PortraitNotFound as exc:
            raise UserFacingError("Портрет не найден", status=404, kind="not_found") from exc
        if actions is not None:
            actions.record(session, f"portrait_{action}", str(portrait_id))
        return {"status": "ok"}


def _review_routes(router: APIRouter, review: Review, auth: OperatorAuth) -> None:
    """Страница проверки: только оператор с правом «проверять онтологию», иначе 404."""
    guard = Depends(require(auth, "review_ontology"))

    @router.get("/review/queue")
    def queue(
        kind: str | None = None,
        relation: str | None = None,
        source: str | None = None,
        status: str | None = None,
        session: Session = guard,
    ) -> list[dict[str, Any]]:
        review.refresh_duplicates()
        return review.queue(kind=kind, relation=relation, source=source, status=status)

    @router.get("/review/statements/{statement_id}")
    def statement(statement_id: str, session: Session = guard) -> dict[str, Any]:
        return review.context(statement_id)

    @router.post("/review/statements/{statement_id}")
    def decide(statement_id: str, body: Decision, session: Session = guard) -> dict[str, str]:
        review.decide(statement_id, body.decision, session.actor, body.changes)
        return {"status": "ok"}

    @router.post("/review/items/{item_id}/link")
    def link(item_id: int, entity_id: str, session: Session = guard) -> dict[str, str]:
        review.resolve_link(item_id, entity_id, session.actor)
        return {"status": "ok"}

    @router.post("/review/items/{item_id}/duplicate")
    def duplicate(item_id: int, merge: bool, session: Session = guard) -> dict[str, str]:
        review.resolve_duplicate(item_id, merge, session.actor)
        return {"status": "ok"}

    @router.post("/review/proposals/{proposal_id}")
    def proposal(proposal_id: int, accept: bool, session: Session = guard) -> dict[str, str]:
        review.resolve_proposal(proposal_id, accept, session.actor)
        return {"status": "ok"}

    @router.post("/review/samples")
    def sample(body: SampleRequest, session: Session = guard) -> dict[str, Any]:
        sample_id = review.sample(body.relation, body.size, body.seed)
        return {"sample": sample_id, "items": review.sample_items(sample_id)}

    @router.post("/review/samples/{sample_id}/{statement_id}")
    def sample_decision(
        sample_id: str, statement_id: str, correct: bool, session: Session = guard
    ) -> dict[str, str]:
        review.decide_sample(sample_id, statement_id, correct, session.actor)
        return {"status": "ok"}

    @router.get("/review/samples/{sample_id}/export")
    def export(sample_id: str, session: Session = guard) -> list[dict[str, Any]]:
        return review.export_sample(sample_id)


def subscribe(
    queue: Queue, statements: Statements, filling=None, mentions=None, metadata=None
) -> None:
    """Подписка на события библиотеки: подтверждения обновляются всегда, извлечение — если
    подключено наполнение (публикация запускает его для добавленных и изменённых абзацев),
    метаданные — если подключён ``MetadataIngest``."""
    for kind in EVENTS:

        def handle(job: Job, kind: str = kind) -> None:
            if kind == "source.metadata_registered":
                if metadata is not None:
                    metadata.handle(job.payload)
                return
            statements.handle_library_event(kind, job.payload)
            if filling is not None and kind == "source.published":
                filling.handle_published(job.payload)
            if mentions is not None and kind == "source.published":
                mentions.handle_published(job.payload)
                created = list(getattr(filling, "created_entities", []))
                if filling is not None:
                    filling.created_entities.clear()
                for entity_id in created:  # новые сущности — пересчёт их названий везде
                    mentions.recompute_entity(entity_id)

        queue.handler(f"knowledge:{kind}")(handle)
