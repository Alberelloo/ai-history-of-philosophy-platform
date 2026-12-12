import { useEffect, useRef, useState } from "react";
import { useT } from "./i18n";
import { setScope, useScope } from "./scope";
import { storage, useStored } from "./storage";
import { Generated, Icon, Seg, Switch } from "./ui";

// Уведомление при первом входе: как помечено сгенерированное и кто обрабатывает вопросы.
// Версия меняется при существенном изменении текста (например, смене провайдера моделей) —
// тогда уведомление показывается снова.
export const NOTICE_VERSION = "2026-12";
const ATTENTION = "philograph:notice-attention";

export function useNoticeAccepted(): boolean {
  return useStored((s) => s.notice === NOTICE_VERSION);
}

// Ассистент просит показать уведомление, если вопрос задают до его закрытия.
export function requestNotice(): void {
  window.dispatchEvent(new Event(ATTENTION));
}

export function NoticeText({ withExample = true }: { withExample?: boolean }) {
  const t = useT();
  // Пример пометки не рвётся между строками, и точка после него не уходит на следующую строку.
  const punct = /^[.,;:!?…]*/.exec(t.notice.markedAfter)?.[0] ?? "";
  // В компактном уведомлении пример уже показан выше, чтобы не дублировать разметку.
  const after = t.notice.markedAfter.replace(/^[.,;:!?…]\s*/, "");
  return (
    <div className="notice-text">
      <p>{t.notice.about}</p>
      {withExample ? (
        <p>
          {t.notice.markedBefore}{" "}
          <span className="pg-nowrap notice-example-wrap">
            <Generated className="card-description ungrounded notice-example">{t.notice.example}</Generated>
            {punct}
          </span>
          {t.notice.markedAfter.slice(punct.length)}
        </p>
      ) : (
        <p>{after}</p>
      )}
      <p>{t.notice.generationOn}</p>
      <p>{t.notice.provider}</p>
    </div>
  );
}

// Полный выбор параметров генерации для экрана настроек. В уведомлении — один компактный
// контрол режима: два переключателя подряд читались как две независимые настройки одного и того же.
export function GenerationSettings() {
  const t = useT();
  const scope = useScope();
  return (
    <div className="generation-settings">
      <Switch
        label={t.notice.generation}
        hint={t.notice.generationHint}
        checked={scope.generation}
        onChange={(value) => setScope({ generation: value })}
      />
      <Switch
        label={t.notice.sourcesOnly}
        hint={t.notice.sourcesOnlyHint}
        checked={scope.sourcesOnly}
        onChange={(value) => setScope({ sourcesOnly: value })}
      />
    </div>
  );
}

type Mode = "generation" | "sources";

export function FirstRunNotice() {
  const t = useT();
  const accepted = useNoticeAccepted();
  const scope = useScope();
  const [attention, setAttention] = useState(false);
  const box = useRef<HTMLElement>(null);
  const punct = /^[.,;:!?…]*/.exec(t.notice.markedAfter)?.[0] ?? "";
  // Один контрол вместо двух: выбор пишет те же поля настроек, что и переключатели.
  const mode: Mode = scope.sourcesOnly ? "sources" : "generation";
  const setMode = (value: Mode) =>
    setScope(
      value === "sources"
        ? { generation: false, sourcesOnly: true }
        : { generation: true, sourcesOnly: false },
    );

  useEffect(() => {
    const show = () => {
      setAttention(true);
      box.current?.focus({ preventScroll: true });
      box.current?.scrollIntoView({ block: "nearest" });
    };
    window.addEventListener(ATTENTION, show);
    return () => window.removeEventListener(ATTENTION, show);
  }, []);

  const accept = () => {
    // Сообщение стоит в потоке над страницей: после закрытия текст не должен прыгнуть.
    const height = box.current?.offsetHeight ?? 0;
    const scrolled = window.scrollY > 0;
    storage.acceptNotice(NOTICE_VERSION);
    if (scrolled && height) window.scrollBy(0, -height);
  };

  if (accepted) return null;
  // Сообщение в потоке страницы (Notice): не всплывает и не закрывает контент. Читать можно
  // сразу, а вопрос ассистенту уйдёт только после «Понятно».
  return (
    <section
      ref={box}
      tabIndex={-1}
      className={attention ? "pg-notice first-run attention" : "pg-notice first-run"}
      aria-label={t.notice.label}
    >
      <Icon name="info" />
      <div className="first-run__body">
        <h2 className="first-run__title">{t.notice.title}</h2>
        <p>
          {t.notice.markedShort}{" "}
          <span className="pg-nowrap notice-example-wrap">
            <Generated className="card-description ungrounded notice-example">
              {t.notice.example}
            </Generated>
            {punct}
          </span>{" "}
          {t.notice.providerShort}
        </p>
        <Seg<Mode>
          label={t.notice.mode}
          value={mode}
          onChange={setMode}
          items={[
            { value: "generation", label: t.notice.modeGeneration },
            { value: "sources", label: t.notice.sourcesOnly },
          ]}
        />
        <details className="first-run__more">
          <summary>{t.notice.more}</summary>
          <NoticeText withExample={false} />
        </details>
      </div>
      <button className="pg-btn pg-btn--ghost pg-btn--sm" onClick={accept}>
        {t.notice.accept}
      </button>
    </section>
  );
}
