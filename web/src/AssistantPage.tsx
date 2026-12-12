import { useMemo } from "react";
import { AssistantPanel, takePendingHandoff, type PendingHandoff } from "./AssistantPanel";
import { useT } from "./i18n";
import { useScope } from "./scope";
import { useStored } from "./storage";

// Страница раздела «Ассистент» (reader-panels.md, 5.10): диалог по всей библиотеке.
// Ссылка из панели книги несёт поручение в history.state; вопрос отправляется один раз.
//
// Область ответа объяснена на странице: по умолчанию вся библиотека, а переключатель
// источников в панели сужает её до текущей открытой книги (fix-assistant-textbook-scope).
export function AssistantPage({ search = "" }: { search?: string }) {
  const t = useT();
  const scope = useScope();
  const current = useStored((s) => s.currentSource);
  const pending = useMemo<PendingHandoff | null>(() => {
    const state = window.history.state as { handoff?: string } | null;
    return state?.handoff ? takePendingHandoff(state.handoff) : null;
  }, []);
  const q = useMemo(() => new URLSearchParams(search).get("q") ?? "", [search]);
  const from = useMemo(() => new URLSearchParams(search).get("from") ?? "", [search]);
  // Панель получает книгу только в режиме «только выбранный учебник»: выключенный режим
  // не меняет запрос (у книги нет source_id), а включённый ищет по открытой книге.
  const scoped = scope.onlyTextbook ? (current ?? "") : "";
  const note = !current
    ? t.assistantPage.scopeNoBook
    : scope.onlyTextbook
      ? t.assistantPage.scopeBookOpen
      : t.assistantPage.scopeHelpOpen;
  return (
    // Рабочая область на всю высоту окна: колонка сессий слева, диалог справа на всю ширину
    // (строка ответа ограничена для чтения), поле вопроса прижато к низу области.
    <main className="assistant-page">
      <header className="assistant-page__head">
        <h1 className="pg-display">{t.assistant.label}</h1>
        <p className="assistant-page__subtitle">{t.assistantPage.subtitle}</p>
        <p className="assistant-page__scope" data-assistant-scope="">
          {note}
        </p>
      </header>
      <AssistantPanel
        mode="library"
        sourceId={scoped}
        selection={null}
        selectionParagraphs={[]}
        onClose={() => {}}
        pending={pending}
        initialQuestion={q || undefined}
        pendingFrom={from || undefined}
      />
    </main>
  );
}
