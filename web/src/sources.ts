import { useEffect, useState } from "react";
import {
  api,
  type RestrictedSourceItem,
  type SourceItem,
} from "./api";

// Описания источников (название, авторы, вид) для боковой панели и настроек. Библиотека
// сообщает то, что уже загрузила; иначе — один запрос полного списка на вкладку.

const known = new Map<string, SourceItem>();
const EVENT = "philograph:sources";
let loading: Promise<void> | null = null;

export function rememberSources(sources: (SourceItem | RestrictedSourceItem)[]): void {
  // Строку закрытого по региону источника помнить нечем: у неё нет вида и языка.
  sources.forEach((s) => {
    if (!("restricted" in s)) known.set(s.id, s);
  });
  window.dispatchEvent(new Event(EVENT));
}

function loadAll(): Promise<void> {
  loading ??= api
    .sources({ kinds: [], languages: [], query: "" })
    .then((list) => rememberSources(list.sources))
    .catch(() => {
      loading = null; // сервис недоступен: попробуем при следующем открытии книги
    });
  return loading;
}

// Описания этих источников; неизвестный (снят с публикации) — undefined.
export function useSources(ids: string[]): Record<string, SourceItem | undefined> {
  const [, setVersion] = useState(0);
  const key = ids.join(",");
  useEffect(() => {
    const refresh = () => setVersion((v) => v + 1);
    window.addEventListener(EVENT, refresh);
    if (ids.length) loadAll(); // полный список один раз: так видно, какие книги сняты с публикации
    return () => window.removeEventListener(EVENT, refresh);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  return Object.fromEntries(ids.map((id) => [id, known.get(id)]));
}

// --- Варианты имени автора (add-library-author-aliases) -----------------------------
//
// Поиск библиотеки сравнивает запрос с тем написанием автора, которое записано в карточке
// источника. Онтология знает другие написания той же персоны («Дэвид Юм» ↔ «David Hume»),
// поэтому при пустом результате читатель спрашивает её через публичный API (шлюз) и повторяет
// поиск по вариантам. Сервис знаний недоступен — поиск остаётся по введённому запросу.

const ALIAS_LIMIT = 4; // больше вариантов не перебираем: имя, как правило, имеет 2–3 написания
const PEOPLE_LIMIT = 3; // столько персон с похожим именем проверяем в онтологии
const CACHE_LIMIT = 50;
const aliases = new Map<string, Promise<string[]>>();

// То же правило, что `_norm` библиотеки: NFC, нижний регистр, «ё» → «е», пробелы схлопнуты.
export function normalizeQuery(text: string): string {
  return text
    .normalize("NFC")
    .toLocaleLowerCase("ru")
    .replace(/ё/g, "е")
    .replace(/\s+/g, " ")
    .trim();
}

async function getJson<T>(path: string): Promise<T | null> {
  try {
    const response = await fetch(path, { headers: { Accept: "application/json" } });
    if (!response.ok) return null;
    return (await response.json()) as T;
  } catch {
    return null; // нет сети или сервис знаний выключен: это не ошибка страницы
  }
}

type CatalogItem = { id?: string };
type EntityName = { text?: string };

async function lookup(query: string): Promise<string[]> {
  const catalog = await getJson<{ items?: CatalogItem[] }>(
    `/api/knowledge/v1/catalog?type=person&limit=${PEOPLE_LIMIT}&q=${encodeURIComponent(query)}`,
  );
  const ids = (catalog?.items ?? [])
    .map((item) => item.id)
    .filter((id): id is string => Boolean(id));
  if (!ids.length) return [];
  const seen = new Set([query]);
  const variants: string[] = [];
  for (const id of ids.slice(0, PEOPLE_LIMIT)) {
    const entity = await getJson<{ names?: EntityName[] }>(
      `/api/knowledge/v1/entities/${encodeURIComponent(id)}`,
    );
    for (const name of entity?.names ?? []) {
      const text = (name.text ?? "").trim();
      const key = normalizeQuery(text);
      if (!text || !key || seen.has(key)) continue;
      seen.add(key);
      variants.push(text);
      if (variants.length >= ALIAS_LIMIT) return variants;
    }
  }
  return variants;
}

/** Написания персон, подходящих под запрос; пустой список — данных алиасов нет. */
export function authorAliases(query: string): Promise<string[]> {
  const key = normalizeQuery(query);
  if (!key) return Promise.resolve([]);
  const cached = aliases.get(key);
  if (cached) return cached;
  const pending = lookup(key);
  aliases.set(key, pending);
  if (aliases.size > CACHE_LIMIT) {
    const oldest = aliases.keys().next().value;
    if (oldest !== undefined) aliases.delete(oldest);
  }
  return pending;
}
