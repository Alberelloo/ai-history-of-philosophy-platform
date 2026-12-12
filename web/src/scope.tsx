import { useT } from "./i18n";
import { storage, useStored, type Settings } from "./storage";
import { Switch } from "./ui";

// Переключатель источников «только выбранный учебник / все источники» и настройки генерации.
// Значение общее для графа, карточек, ассистента и экрана настроек: изменение в одном месте
// видно в остальных, в том числе в других вкладках.
//
// Область переключателя — открытая книга: на странице книги её передают свойством, в разделе
// «Ассистент» её нет, поэтому берём текущую открытую книгу из хранилища. Значение при этом
// одно на все экраны: без книги переключатель выключен, но сохранённый выбор не сбрасывается.
//
// Названия книг — данные онтологии и могут быть на другом языке; в подписи интерфейса их нет
// (иначе EN-интерфейс показывал бы русские названия как непереведённые строки). Область
// называется «открытая книга» или «все источники», а что именно открыто — видно в чтении.

export type Scope = Settings;

export function setScope(change: Partial<Settings>): void {
  storage.setSettings(change);
}

export function useScope(): Settings {
  return useStored((s) => s.settings);
}

export function ScopeToggle({ textbook }: { textbook?: string }) {
  const t = useT();
  const scope = useScope();
  const current = useStored((s) => s.currentSource);
  const book = Boolean(textbook ?? current);
  const area = book ? t.scope.areaOpenBook : t.scope.areaAll;
  return (
    <span className="scope-toggle" data-scope-book={book ? "open" : undefined}>
      <Switch
        label={t.scope.onlyTextbook}
        checked={scope.onlyTextbook}
        disabled={!book}
        title={book ? `${area}. ${t.scope.affects}` : t.scope.chooseFirst}
        onChange={(value) => setScope({ onlyTextbook: value })}
      />
      {/* Область названа и для слушателя: подсказка недоступна с клавиатуры. */}
      <span className="visually-hidden" data-scope-area="">
        {book ? `${area}. ${t.scope.affects}` : t.scope.chooseFirst}
      </span>
    </span>
  );
}
