import { useEffect, useRef, useState, type MouseEvent, type RefObject } from "react";
import { navigate } from "../App";
import { openCardInPanel } from "../FullCard";
import { useLang, useT } from "../i18n";
import type { CatalogItem } from "../reference/types";
import { Icon, StatusMark } from "../ui";
import {
  COUNT_GROUP,
  COUNT_KINDS,
  epochDating,
  fetchEpochs,
  fetchMembers,
  isAbort,
  nearestEpoch,
  spanText,
  wikidataUrl,
  type Epoch,
  type EpochsData,
  type MemberList,
  type UndatedEpoch,
} from "./api";
import { ContextBlock } from "./ContextBlock";
import { Timeline, TimelinePlaceholder } from "./Timeline";

// Страница эпох (epochs, «Страница эпох», «Описание эпохи», «Растушёвка и полоса на странице
// эпох»): /epochs и /epochs/<id>. Лента — данные GET /v1/epochs; без эпохи в адресе страница
// сама выбирает ближайшую к текущему году эпоху и пишет её в адрес заменой записи истории (это не
// действие читателя — «Назад» не возвращает на пустой лендинг). Описание выбранной — счётчики из
// списка, читаемая датировка (одна основная дата + варианты), блок «Описание» с честным пустым
// состоянием, ведущие персоны, труды и события — справочником (/v1/catalog?epoch=&type=), под ними
// — блок «Контекст эпохи» (ContextBlock, /v1/context). Выбор — в адресе: /epochs/<id> (запись
// истории), Esc на ленте — /epochs. Названия и id из адреса выводятся текстом React.

type Load = { status: "loading" } | { status: "error" } | { status: "ok"; data: EpochsData };
type Members = Partial<Record<MemberList, CatalogItem[] | "error">>;
const LISTS: MemberList[] = ["people", "works", "events"];

function href(path: string) {
  return (e: MouseEvent<HTMLAnchorElement>) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    navigate(path);
  };
}

export function EpochsPage({ epochId }: { epochId: string | null }) {
  const t = useT();
  const lang = useLang();
  const [load, setLoad] = useState<Load>({ status: "loading" });
  const [retry, setRetry] = useState(0);
  const [members, setMembers] = useState<{ id: string; lists: Members } | null>(null);
  // Авто-выбор ближайшей эпохи: адрес пишется заменой записи, React-маршрут не меняется,
  // поэтому выбранная эпоха хранится рядом с id из адреса.
  const [autoId, setAutoId] = useState<string | null>(null);
  const auto = useRef(false);
  const heading = useRef<HTMLHeadingElement>(null);
  const focusHeading = useRef(false);

  useEffect(() => {
    const controller = new AbortController();
    setLoad({ status: "loading" });
    fetchEpochs(controller.signal)
      .then((data) => setLoad({ status: "ok", data }))
      .catch((e) => {
        if (!isAbort(e)) setLoad({ status: "error" });
      });
    return () => controller.abort();
  }, [retry]);

  const data = load.status === "ok" ? load.data : null;
  const dated = data?.epochs ?? [];
  const undated = data?.undated ?? [];
  const chosenId = epochId ?? autoId;
  const chosen: Epoch | UndatedEpoch | null =
    (chosenId && (dated.find((e) => e.id === chosenId) ?? undated.find((e) => e.id === chosenId))) || null;
  const notFound = data !== null && epochId !== null && chosen === null;

  // Авто-выбор: только на /epochs без эпохи, один раз и до первого явного выбора. Адрес меняется
  // заменой записи истории — лендинг не должен появляться в «Назад». Фокус не переводится.
  useEffect(() => {
    if (epochId !== null) {
      auto.current = true; // адрес уже выбрал эпоху — авто-выбор не нужен и после Esc тоже
      return;
    }
    if (load.status !== "ok" || auto.current) return;
    auto.current = true;
    const near = nearestEpoch(load.data.epochs, new Date().getFullYear());
    if (!near) return;
    setAutoId(near.id);
    window.history.replaceState(
      window.history.state,
      "",
      `/epochs/${encodeURIComponent(near.id)}${window.location.search}${window.location.hash}`,
    );
  }, [epochId, load]);

  // Участники выбранной эпохи: три запроса справочника параллельно.
  const chosenEpochId = chosen?.id ?? null;
  useEffect(() => {
    if (!chosenEpochId) return;
    const controller = new AbortController();
    setMembers({ id: chosenEpochId, lists: {} });
    for (const list of LISTS) {
      fetchMembers(chosenEpochId, list, lang, controller.signal)
        .then((items) => setMembers((m) => (m && m.id === chosenEpochId ? { ...m, lists: { ...m.lists, [list]: items } } : m)))
        .catch((e) => {
          if (isAbort(e)) return;
          setMembers((m) => (m && m.id === chosenEpochId ? { ...m, lists: { ...m.lists, [list]: "error" } } : m));
        });
    }
    return () => controller.abort();
  }, [chosenEpochId, lang]);

  // После выбора на ленте фокус — на заголовке описания (авто-выбор фокус не трогает).
  useEffect(() => {
    if (chosenEpochId && focusHeading.current) {
      focusHeading.current = false;
      heading.current?.focus();
    }
  }, [chosenEpochId]);

  const select = (id: string) => {
    auto.current = true;
    focusHeading.current = true;
    if (id === chosenId) {
      heading.current?.focus();
      return;
    }
    setAutoId(null);
    navigate(`/epochs/${encodeURIComponent(id)}`);
  };
  const clear = () => {
    auto.current = true;
    setAutoId(null);
    if (epochId !== null) navigate("/epochs");
  };
  const chooseFromList = (id: string) => (e: MouseEvent<HTMLAnchorElement>) => {
    if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    select(id);
  };

  const empty = data !== null && dated.length === 0 && undated.length === 0;
  return (
    <main className="page epochs" data-auto-selected={autoId ?? undefined}>
      <header className="page-header epochs__header">
        <div>
          <h1 className="page-title">{t.epochs.title}</h1>
          <p className="page-lead epochs__lead">{t.epochs.lead}</p>
        </div>
      </header>

      {load.status === "loading" && <TimelinePlaceholder />}
      {load.status === "error" && (
        <div className="pg-notice pg-notice--warning epochs__notice" role="alert">
          <Icon name="info" />
          <div>
            <p>{t.epochs.error}</p>
            <button type="button" className="pg-btn pg-btn--secondary pg-btn--sm" onClick={() => setRetry((n) => n + 1)}>
              {t.epochs.retry}
            </button>
          </div>
        </div>
      )}
      {empty && (
        <div className="pg-notice epochs__notice" role="status">
          <Icon name="info" />
          <div>{t.epochs.empty}</div>
        </div>
      )}
      {dated.length > 0 && (
        <>
          <p className="epochs__hint">{t.epochs.hint}</p>
          <Timeline epochs={dated} selected={chosenId} onSelect={select} onClear={clear} />
          <p className="epochs__fade">{t.epochs.fadeLegend}</p>
          <EpochIndex epochs={dated} chosen={chosenId} onSelect={chooseFromList} />
        </>
      )}
      {notFound && (
        <p className="epochs__not-found" role="status">
          {t.epochs.notFound}
        </p>
      )}
      {chosen && (
        <Details
          key={chosen.id}
          epoch={chosen}
          heading={heading}
          lists={members?.id === chosen.id ? members.lists : {}}
        />
      )}
      {undated.length > 0 && (
        <section className="epochs__undated" aria-labelledby="epochs-undated">
          <h2 id="epochs-undated" className="epochs__undated-title">
            {t.epochs.undated}
          </h2>
          <ul className="epochs__undated-list">
            {undated.map((e) => (
              <li key={e.id}>
                <a className="epochs__undated-link" href={`/epochs/${encodeURIComponent(e.id)}`} onClick={chooseFromList(e.id)}>
                  {e.label}
                </a>
                <span className="epochs__undated-count"> {t.epochs.members(total(e.counts))}</span>
                <span className="epochs__undated-hint"> · {t.epochs.datesUpdating}</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}

const total = (c: Epoch["counts"]) => COUNT_KINDS.reduce((n, k) => n + c[k], 0);
const isDated = (e: Epoch | UndatedEpoch): e is Epoch => "from" in e;

function itemDates(item: CatalogItem): string | null {
  return item.dates ? item.dates.original || `${item.dates.from}–${item.dates.to}` : null;
}

// Список эпох с годами и числом участников (epochs, «Страница эпох»): каждый пункт — ссылка на
// /epochs/<id>; нажатие выбирает эпоху, как полоса на ленте.
function EpochIndex({
  epochs,
  chosen,
  onSelect,
}: {
  epochs: Epoch[];
  chosen: string | null;
  onSelect: (id: string) => (e: MouseEvent<HTMLAnchorElement>) => void;
}) {
  const t = useT();
  return (
    <nav className="epochs-index" aria-label={t.epochs.indexTitle}>
      <h2 className="epochs-index__title">{t.epochs.indexTitle}</h2>
      <ul className="epochs-index__list">
        {epochs.map((e) => {
          const path = `/epochs/${encodeURIComponent(e.id)}`;
          return (
            <li key={e.id}>
              <a
                className={e.id === chosen ? "epochs-index__item is-selected" : "epochs-index__item"}
                data-index-epoch={e.id}
                href={path}
                aria-current={e.id === chosen ? "true" : undefined}
                onClick={onSelect(e.id)}
              >
                <span className="epochs-index__name">{e.label}</span>
                <span className="epochs-index__years">{spanText(e.from, e.to, t.epochs.bce)}</span>
                <span className="epochs-index__count">{t.epochs.members(total(e.counts))}</span>
              </a>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

// Датировка: одна основная дата (пересечение границ), нечёткие границы — вариантами в скобках,
// исходная запись — подсказкой. Источник даты — отдельной подписью, Wikidata — ссылкой.
function Dating({ epoch }: { epoch: Epoch | UndatedEpoch }) {
  const t = useT();
  if (!isDated(epoch)) {
    return (
      <p className="epochs-details__dating">
        <span className="epochs-details__updating">{t.epochs.datesUpdating}</span>
      </p>
    );
  }
  const bce = t.epochs.bce;
  const view = epochDating(epoch, bce);
  const variants = [
    view.start ? t.epochs.datingStart(spanText(view.start[0], view.start[1], bce)) : null,
    view.end ? t.epochs.datingEnd(spanText(view.end[0], view.end[1], bce)) : null,
    !view.start && !view.end && view.original ? view.original : null,
  ].filter((v): v is string => Boolean(v));
  const wikidata = wikidataUrl(epoch.dating.wikidata);
  return (
    <p className="epochs-details__dating">
      <span
        className="epochs-details__range"
        title={epoch.original ?? undefined}
        data-original={epoch.original ?? ""}
      >
        {view.main}
      </span>
      {variants.length > 0 && <span className="epochs-details__variants"> ({variants.join("; ")})</span>}
      <span className="epochs-details__source">
        {" · "}
        {t.epochs.datingSource}: {t.epochs.source[epoch.dating.source]}
      </span>
      {wikidata && (
        <>
          {" · "}
          <a className="epochs-details__wikidata" href={wikidata} target="_blank" rel="noopener noreferrer">
            {t.epochs.wikidata}
          </a>
        </>
      )}
    </p>
  );
}

function Details({
  epoch,
  heading,
  lists,
}: {
  epoch: Epoch | UndatedEpoch;
  heading: RefObject<HTMLHeadingElement>;
  lists: Members;
}) {
  const t = useT();
  const id = encodeURIComponent(epoch.id);
  const shown = COUNT_KINDS.filter((k) => epoch.counts[k] > 0);
  const summary = isDated(epoch) ? epoch.summary : null;
  return (
    <section className="epochs-details" aria-labelledby="epochs-details-title">
      <h2 id="epochs-details-title" className="epochs-details__title" tabIndex={-1} ref={heading}>
        {epoch.label}
      </h2>
      <Dating epoch={epoch} />
      <div className="epochs-details__actions">
        {isDated(epoch) && (
          <a className="pg-btn pg-btn--secondary pg-btn--sm" href={`/graph?epochs=${id}`} onClick={href(`/graph?epochs=${id}`)}>
            {t.epochs.onMap}
          </a>
        )}
        <a className="pg-btn pg-btn--secondary pg-btn--sm" href={`/reference?epoch=${id}`} onClick={href(`/reference?epoch=${id}`)}>
          {t.epochs.inReference}
        </a>
        <button
          type="button"
          className="pg-btn pg-btn--secondary pg-btn--sm epochs-details__card"
          onClick={() => openCardInPanel(epoch.id, epoch.label)}
        >
          <Icon name="index" small /> {t.epochs.card}
        </button>
      </div>
      <section className="epochs-details__description" aria-labelledby="epochs-description-title">
        <h3 id="epochs-description-title" className="epochs-details__description-title">
          {t.epochs.description.title}
        </h3>
        {summary ? (
          <p className="epochs-details__summary">
            <span>{summary.text}</span>
            {summary.generated && (
              <span className="epochs-details__generated" data-generated="true">
                {" "}
                <StatusMark status="generated" />
              </span>
            )}
          </p>
        ) : (
          <div className="epochs-details__summary epochs-details__summary--empty" data-summary-empty="true">
            <p className="epochs-details__empty">{t.epochs.description.empty}</p>
            <p className="epochs-details__where">{t.epochs.description.where}</p>
          </div>
        )}
      </section>
      <p className="epochs-details__counts">
        {shown.length
          ? shown.map((k, i) => (
              <span key={k}>
                {i > 0 && " · "}
                <a
                  className="epochs-details__count"
                  data-count={k}
                  href={`/reference?epoch=${id}&group=${COUNT_GROUP[k]}`}
                  onClick={href(`/reference?epoch=${id}&group=${COUNT_GROUP[k]}`)}
                >
                  {t.epochs.counts[k]} {epoch.counts[k]}
                </a>
              </span>
            ))
          : t.epochs.nothing}
      </p>
      <div className="epochs-details__lists">
        {LISTS.map((list) => (
          <MemberColumn key={list} list={list} items={lists[list]} />
        ))}
      </div>
      <ContextBlock epochId={epoch.id} />
    </section>
  );
}

function MemberColumn({ list, items }: { list: MemberList; items: CatalogItem[] | "error" | undefined }) {
  const t = useT();
  if (Array.isArray(items) && items.length === 0) return null;
  return (
    <section className="epochs-members" data-list={list} aria-label={t.epochs.lists[list]} aria-busy={items === undefined}>
      <h3 className="epochs-members__title">{t.epochs.lists[list]}</h3>
      {items === undefined && <span className="epochs-members__placeholder" aria-hidden="true" />}
      {items === "error" && <p className="epochs-members__error">{t.epochs.listFailed}</p>}
      {Array.isArray(items) && (
        <ul className="epochs-members__list">
          {items.map((item) => {
            const dates = itemDates(item);
            return (
              <li key={item.id}>
                <button type="button" className="epochs-members__item" onClick={() => openCardInPanel(item.id, item.label)}>
                  {list === "events" && dates && <span className="epochs-members__year">{dates}</span>}
                  <span className="epochs-members__name">{item.label}</span>
                  {list !== "events" && dates && <span className="epochs-members__year">{dates}</span>}
                </button>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
