import { useEffect, useState, type ReactNode } from "react";
import { useLayoutMetrics } from "./hooks/useLayoutMetrics";
import { useT } from "./i18n";
import { panelWidth } from "./layout";
import { useStored } from "./storage";
import { Icon } from "./ui";

// Каркас правой панели (docs/design/features/reader-panels.md, 2.3): на ширине окна ≥1280px
// панель «сдвигает» колонки, на 1024–1279px живёт в полоске 48px у правого края и разворачивается
// поверх текста. Содержимое (ассистент, полная карточка) приходит через children.

const COMPACT_MEDIA = "(max-width: 1279px)";
// Потолок ширины развёрнутой полоски на экране чтения (fit-reader-side-panel): 27.5rem = 440px при
// корневом кегле 16px. На 1024 панель лежит поверх текста, и 576px оставляли бы ~235px текста.
const READING_LIMIT_REM = 27.5;

// Экран чтения: только там действует потолок полоски. У карты своя панель и свои проверки ширины.
function onReadingScreen(): boolean {
  return /^\/read(\/|$)/.test(window.location.pathname);
}

export function useMedia(query: string): boolean {
  const [matches, setMatches] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const list = window.matchMedia(query);
    const update = () => setMatches(list.matches);
    list.addEventListener("change", update);
    update();
    return () => list.removeEventListener("change", update);
  }, [query]);
  return matches;
}

type Props = {
  expanded: boolean;
  onExpand: (expanded: boolean) => void;
  ariaLabel: string;
  // Что лежит наверху стека панели: подпись кнопки полоски «Развернуть ассистента/карточку».
  kind?: "assistant" | "card";
  // Подпись активной стадии, пока в книге идёт ответ; null — ответа нет (точка в полоске, 2.3).
  answering?: string | null;
  children: ReactNode;
};

export function SidePanel({ expanded, onExpand, ariaLabel, kind = "assistant", answering = null, children }: Props) {
  const t = useT();
  const compact = useMedia(COMPACT_MEDIA);
  const open = !compact || expanded;
  const expandLabel = kind === "card" ? t.panel.expandCard : t.panel.expandAssistant;
  const metrics = useLayoutMetrics();
  const pinned = useStored((s) => s.sidebarPinned);
  const measured = panelWidth({ ...metrics, pinned });
  // На 1024–1279 панель раскрывается поверх текста и не сдвигает раскладку: ограничиваем её
  // ширину, чтобы рядом оставался читаемый текст. Правило ширины не дублируется — берём готовое
  // значение из panelWidth и ограничиваем его.
  const width =
    compact && onReadingScreen() ? Math.min(measured, READING_LIMIT_REM * metrics.root) : measured;

  // Ширина панели — из той же функции, что и раскладка (layout.ts): CSS читает --panel.
  useEffect(() => {
    const root = document.documentElement;
    root.style.setProperty("--panel", `${width}px`);
    return () => {
      root.style.removeProperty("--panel");
    };
  }, [width]);

  // На ≥1280 панель занимает место и сдвигает содержимое: уведомления над текстом сужаются,
  // чтобы не уходить под панель (правило для .first-run в styles.css).
  useEffect(() => {
    if (!open || compact) return;
    document.documentElement.dataset.panel = "open";
    return () => {
      delete document.documentElement.dataset.panel;
    };
  }, [open, compact]);

  return (
    <>
      {compact && !expanded && (
        <button
          type="button"
          className="side-panel__strip"
          aria-expanded={false}
          aria-controls="side-panel"
          title={answering ?? expandLabel}
          onClick={() => onExpand(true)}
        >
          <Icon name={kind === "card" ? "book" : "chat"} />
          <span className="visually-hidden">{expandLabel}</span>
          {/* Пока идёт ответ — точка стадии с циклом ожидания и подпись для читалок (2.3, 5.3). */}
          {answering && (
            <>
              <span className="assistant__dot side-panel__dot" aria-hidden="true" />
              <span className="visually-hidden">{t.panel.answering}</span>
            </>
          )}
        </button>
      )}
      {open && (
        <aside
          id="side-panel"
          className="side-panel"
          data-mode={compact ? "strip" : "shift"}
          aria-label={ariaLabel}
        >
          {compact && (
            <button
              type="button"
              className="pg-btn pg-btn--ghost pg-btn--icon pg-btn--sm side-panel__collapse"
              aria-label={t.panel.collapse}
              title={t.panel.collapse}
              onClick={() => onExpand(false)}
            >
              <Icon name="chevronRight" small />
            </button>
          )}
          {children}
        </aside>
      )}
    </>
  );
}
