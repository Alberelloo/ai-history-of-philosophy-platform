import { useEffect, useMemo, useState } from "react";
import { api, SourceItem, SourceList, RestrictedSourceItem } from "./api";
import { navigate } from "./App";
import { pick, useT } from "./i18n";
import { authorAliases, rememberSources } from "./sources";
import { storage } from "./storage";
import { FilterMenu, Icon, Seg } from "./ui";

const KINDS = ["textbook", "primary", "reference"];
type Sort = "title" | "author" | "year";

// У закрытого по региону источника нет года, вида и языка — в порядке он «неизвестно».
const yearOf = (s: SourceItem | RestrictedSourceItem) => ("restricted" in s ? null : s.year);

export function LibraryPage() {
  const t = useT();
  const [kinds, setKinds] = useState<string[]>([]);
  const [languages, setLanguages] = useState<string[]>([]);
  const [query, setQuery] = useState("");
  const [sort, setSort] = useState<Sort>("title");
  const [data, setData] = useState<SourceList | null>(null);
  const [allLanguages, setAllLanguages] = useState<string[]>([]);
  const [openLicense, setOpenLicense] = useState<string | null>(null);
  // Написание, по которому нашлись книги, когда обычный поиск был пуст (варианты имени автора).
  const [aliasName, setAliasName] = useState<string | null>(null);
  const [aliasChecked, setAliasChecked] = useState(false);
  const current = storage.currentSource();
  const notSet = t.library.notSet;
  const languageName = (code: string) => pick(t.library.languages, code) ?? code;

  useEffect(() => {
    let cancelled = false;
    const load = async () => {
      let result = await api.sources({ kinds, languages, query });
      if (cancelled) return;
      let used: string | null = null;
      if (result.sources.length === 0 && query.trim()) {
        // Обычный поиск пуст: онтология знает другие написания имени автора («Юм» → «David Hume»).
        const variants = await authorAliases(query);
        if (cancelled) return;
        const merged = new Map<string, SourceItem | RestrictedSourceItem>();
        for (const variant of variants) {
          const found = await api.sources({ kinds, languages, query: variant });
          if (cancelled) return;
          if (found.sources.length && used === null) used = variant;
          found.sources.forEach((s) => merged.set(s.id, s));
        }
        if (merged.size) {
          result = {
            ...result,
            sources: [...merged.values()].sort((a, b) =>
              a.title.localeCompare(b.title, "ru"),
            ),
          };
        }
      }
      rememberSources(result.sources);
      setData(result);
      setAllLanguages(result.languages);
      setAliasName(used);
      setAliasChecked(result.sources.length === 0 && query.trim() !== "");
    };
    void load();
    return () => {
      cancelled = true;
    };
  }, [kinds, languages, query]);

  const reset = () => {
    setKinds([]);
    setLanguages([]);
    setQuery("");
  };
  const choose = (id: string) => {
    storage.setCurrentSource(id);
    navigate(`/read/${id}`);
  };
  const filtered = kinds.length > 0 || languages.length > 0 || query !== "";

  // Порядок — представление уже полученного списка: API отбирает, клиент показывает.
  const shown = useMemo(() => {
    const list = [...(data?.sources ?? [])];
    const byTitle = (a: { title: string }, b: { title: string }) => a.title.localeCompare(b.title, "ru");
    list.sort((a, b) => {
      if (sort === "author") {
        return (a.authors[0] ?? "").localeCompare(b.authors[0] ?? "", "ru") || byTitle(a, b);
      }
      if (sort === "year") {
        const ya = yearOf(a);
        const yb = yearOf(b);
        if (ya === null || yb === null) return ya === yb ? byTitle(a, b) : ya === null ? 1 : -1;
        return ya - yb || byTitle(a, b);
      }
      return byTitle(a, b);
    });
    return list;
  }, [data, sort]);

  // «Начните здесь» — подсказка первого экрана: только без поиска и фильтров.
  const start = useMemo(() => {
    if (!data || filtered) return [];
    const books = data.sources.filter((s): s is SourceItem => !("restricted" in s));
    const picked: { source: SourceItem; reason: string }[] = [];
    const textbook =
      books.find((s) => s.id === data.default_source_id) ??
      books.find((s) => s.kind === "textbook");
    if (textbook) picked.push({ source: textbook, reason: t.library.startDefault });
    const primary = books.find((s) => s.kind === "primary" && s.id !== textbook?.id);
    if (primary) picked.push({ source: primary, reason: t.library.startPrimary });
    return picked.slice(0, 2);
  }, [data, filtered, t]);

  return (
    <main className="page library" style={{ paddingTop: "var(--space-6)" }}>
      <header className="page-header" style={{ marginBottom: "var(--space-4)" }}>
        <div>
          <h1 className="page-title">{t.library.title}</h1>
          <p className="page-lead">{t.library.lead}</p>
        </div>
        <button className="pg-btn pg-btn--primary" onClick={() => navigate("/read")}>
          <Icon name="book" />
          {t.library.startReading}
        </button>
      </header>

      <section className="filters" aria-label={t.library.filters}>
        <div className="pg-field filters__search">
          <div className="pg-field__control">
            <Icon name="search" />
            <input
              className="pg-input"
              type="search"
              aria-label={t.library.searchLabel}
              placeholder={t.library.searchPlaceholder}
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
        </div>
        <FilterMenu
          label={t.library.kind}
          items={KINDS.map((value) => ({ value, label: pick(t.library.kinds, value) ?? value }))}
          selected={kinds}
          onChange={setKinds}
        />
        <FilterMenu
          label={t.library.language}
          items={allLanguages.map((value) => ({ value, label: languageName(value) }))}
          selected={languages}
          onChange={setLanguages}
        />
        {/* Сброс всегда на своём месте: строка не прыгает, когда фильтры выбирают и снимают.
            Неактивна через aria-disabled: после нажатия фокус остаётся на кнопке. */}
        <button
          className="pg-btn pg-btn--ghost pg-btn--sm filters__reset"
          onClick={() => filtered && reset()}
          aria-disabled={!filtered || undefined}
        >
          <Icon name="close" small />
          {t.library.reset}
        </button>
      </section>

      {start.length > 0 && (
        <section className="pg-notice pg-notice--stacked library-start" aria-label={t.library.startHere}>
          <Icon name="book" />
          {/* Одна строка: подсказка не должна отодвигать карточки на первом экране 1024. */}
          <p>
            <strong>{t.library.startHere}:</strong>{" "}
            {start.map(({ source, reason }, index) => (
              <span key={source.id}>
                {index > 0 && " · "}
                <button
                  className="pg-btn pg-btn--ghost pg-btn--sm"
                  onClick={() => choose(source.id)}
                >
                  {source.title}
                </button>{" "}
                — {reason}
              </span>
            ))}
          </p>
        </section>
      )}

      {data && (
        <div className="filters" style={{ marginBottom: 0 }} aria-label={t.library.order}>
          <p className="page-lead" data-testid="library-found">
            {t.library.found(shown.length)}
          </p>
          <Seg<Sort>
            label={t.library.sort}
            value={sort}
            onChange={setSort}
            items={[
              { value: "title", label: t.library.sortTitle },
              { value: "author", label: t.library.sortAuthor },
              { value: "year", label: t.library.sortYear },
            ]}
          />
        </div>
      )}

      {data && data.sources.length === 0 && (
        <div className="pg-notice empty" role="status">
          <Icon name="info" />
          <div>
            <p>{t.library.empty}</p>
            {aliasChecked && query.trim() !== "" && (
              <p className="pg-field__hint">{t.library.aliasHint}</p>
            )}
          </div>
          <button className="pg-btn pg-btn--ghost pg-btn--sm" onClick={reset}>
            {t.library.reset}
          </button>
        </div>
      )}

      {aliasName && (
        <p className="pg-field__hint" role="status">
          {t.library.aliasFound(aliasName)}
        </p>
      )}

      <ul className="sources">
        {shown.map((s) =>
          "restricted" in s ? (
            // Источник закрыт для региона читателя: название, авторы и пометка, без открытия.
            <li key={s.id} className="source source--restricted">
              <div className="source-main">
                <div className="source-head">
                  <h2>{s.title}</h2>
                  <div className="source-badges">
                    <span className="badge" title={t.library.restrictedHint}>
                      {t.library.restricted}
                    </span>
                  </div>
                </div>
                <dl>
                  <dt>{t.library.author}</dt>
                  <dd>{s.authors.length ? s.authors.join(", ") : notSet}</dd>
                </dl>
              </div>
            </li>
          ) : (
            <li key={s.id} className={s.id === current ? "source current" : "source"}>
              <div className="source-main">
                <div className="source-head">
                  <h2>{s.title}</h2>
                  <div className="source-badges">
                    {s.id === current && <span className="badge badge--accent">{t.library.current}</span>}
                    {s.id === data?.default_source_id && <span className="badge">{t.library.byDefault}</span>}
                  </div>
                </div>
                <dl>
                  <dt>{t.library.author}</dt>
                  <dd>{s.authors.length ? s.authors.join(", ") : notSet}</dd>
                  <dt>{t.library.year}</dt>
                  <dd className="num">{s.year ?? notSet}</dd>
                  <dt>{t.library.languageAndKind}</dt>
                  <dd>
                    {s.language ? languageName(s.language) : notSet} ·{" "}
                    {pick(t.library.kinds, s.kind) ?? notSet}
                  </dd>
                  <dt>{t.library.license}</dt>
                  <dd>
                    <button
                      className="pg-btn pg-btn--ghost pg-btn--sm license-toggle"
                      aria-expanded={openLicense === s.id}
                      title={s.license.title ? `${s.license.title}${s.license.url ? ` — ${s.license.url}` : ""}` : undefined}
                      onClick={() => setOpenLicense(openLicense === s.id ? null : s.id)}
                    >
                      {s.license.title ?? notSet}
                      <Icon name="chevronDown" small className="license-toggle__chevron" />
                    </button>
                    {openLicense === s.id && (
                      <span className="license-details" role="note">
                        {s.license.title ?? notSet}
                        {s.license.url && (
                          <>
                            {" — "}
                            <a href={s.license.url} target="_blank" rel="noreferrer">
                              {t.library.licenseText}
                            </a>
                          </>
                        )}
                      </span>
                    )}
                  </dd>
                </dl>
              </div>
              <div className="source-actions">
                <button className="pg-btn pg-btn--secondary" onClick={() => choose(s.id)}>
                  {t.library.read}
                </button>
              </div>
            </li>
          ),
        )}
      </ul>
    </main>
  );
}
