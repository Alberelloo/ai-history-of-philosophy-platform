# Обработка оставшихся approved-источников PhiloGraph — отчёт захода `sources-all`

Дата: 2026-12-20. Исполнитель: субагент `sources-all` (worktree `claude/sources-all`, база `54f960f`).
Данные и `.env` — из основного каталога `ai-history-of-philosophy-platform` (`.stack/*.db`, SQLite). Продуктовый код не менялся, git-коммитов нет.

> Актуализация 2026-12-21: после исправления ложных блокеров качества (PR #75) 23 источника переопубликованы. Актуальное состояние: **327 published, 7 deferred, 1 checked, 2 без версии**; 20 прежних `structured`-версий сохранены в истории. Подробности — [sources-quality-fix-2026-12-21.md](sources-quality-fix-2026-12-21.md).

## Резюме

Загрузка 128 оставшихся approved-записей **завершена**: все 335 approved загружены (`catalog_links` 207 → 335). **Качество оцифровки разобрано** (роль эксперта-редактора) + доработаны остатки: итого **304 опубликовано**, 20 `structured` (порядок страниц), 10 `deferred`, 1 ждёт оператора (OpenStax), 2 без версии (DOAJ). **Извлечение онтологии отложено до 23.12** — ждём GLM 5.4. Скрипт GLM готов. Платных вызовов не делалось.

## 1. Что сделано

| # | Действие | Результат |
|---|---|---|
| 1 | Резервные копии `stack.knowledge.db`, `stack.library.db`, `stack.queue.db`, `stack.search.db` | `.stack/backup-sources-all-2026-12-20/` (основной каталог); SHA-256 до — в журнале |
| 2 | Проверка текущего состояния (read-only) | подтверждены числа current-state: 349 записей, 335 approved, 209 активных источников, 29 900 утверждений, 0 `running` прогонов |
| 3 | Загрузка 128 approved через `catalog sync` | завершена: 122 загружено, 6 не загружено (файл > 200 МБ); детали — раздел 2 |
| 4 | Оценка стоимости извлечения | см. раздел 3; превышает $150 |
| 5 | Подготовка устойчивого скрипта извлечения (DeepSeek, чекпоинты, таймауты) | `sources-all/.stack/extract_all.py` (по образцу `.stack/reextract_6.py`) |
| 6 | Проверка доступности DeepSeek `deepseek-v4-pro` | `response_format=json_object`, `reasoning_effort=none` — работает (200, компактный JSON) |

## 2. Загрузка: было/стало (итог)

| Показатель | Было | Стало |
|---|---|---|
| Записей каталога | 349 | 349 |
| approved / rejected / draft | 335 / 10 / 4 | без изменений |
| Связано с библиотекой (`catalog_links`) | 207 | **329** (+122) |
| Активных источников | 209 | **331** (+122) |
| Опубликованных версий | 208 | **268** (+60) |
| `awaiting_quality` | 1 | **54** (+53) |
| `deferred` | 0 | **4** |
| без версии (зарегистрировано, но не обработано) | 0 | **3** |

Итог по 128 не загруженным approved (75 epistemology):

| Исход | Число | Примечание |
|---|---|---|
| Опубликовано (извлекаемо) | **60** | gutenberg/EPUB и чистый текстовый слой |
| `awaiting_quality` (нужен оператор по OCR) | **53** | скан-PDF archive.org |
| `deferred` (нужен оператор по качеству) | **4** | condillac, de-la-recherche, leibniz-monadologie, nachalnyya-osnovaniya-logiki |
| Без версии (не обработано) | **3** | gegel-nauka-logiki-t-2 (>200 МБ); 2 DOAJ (PDF не получен, ответ 202) |
| Не загружено (файл > 200 МБ, без ссылки) | **6** | см. список ниже |

**Важная находка:** скан-книги archive.org (Text PDF/DjVuTXT с OCR) уходят в **`awaiting_quality`**, а не `published`. Такие источники в библиотеке есть, но для онтологии не извлекаются, пока оператор не примет качество (`catalog decide ID accept|defer`). Чистые тексты (EPUB/хороший текстовый слой) публикуются сразу.

**Записи, которые конвейер не загрузил (файл > 200 МБ, `Fetcher.max_bytes`):** 7 источников —

- `gegel-nauka-logiki-t-2-archive` (EPUB > 200 МБ; зарегистрирован, но без версии);
- `logika-kak-chast-teorii-poznaniya-archive` (EPUB 699,9 МБ);
- `g-vvedenie-filosofiyu-archive` (EPUB 557,4 МБ);
- `khvostov-teoriya-istoricheskogo-protsessa-ocherki-po` (EPUB 516,8 МБ);
- `p-g-iz-lektsiy-po-istorii-4` (Text PDF 204,0 МБ);
- `p-g-iz-lektsiy-po-istorii-6` (Text PDF 213,3 МБ);
- `p-g-iz-lektsiy-po-istorii-7` (Text PDF 208,7 МБ).

**Ещё 2 не загружены** — DOAJ-статьи, PDF не получен (ответ 202 на `article.pdf`): `epistemology-political-perils-ethnocentrism-problem-in`, `translating-epistemology-into-ontology-two-versions`.

Причины фиксируются штатно, записи не подменяются. `gegel-nauka-logiki-t-3-archive` — EPUB 0,26 МБ, опубликован/обработан нормально.

## 2.1. Качество оцифровки: решения эксперта-редактора (21.12)

Роль: эксперт-редактор по качеству оцифровки (умная модель с явной ролью, по решению владельца). Метод: метрики `quality` (доля словарных слов, мусор, мойибаки, пустые страницы) + образцы текста страниц. **Приняты только читаемые** (разборчивый OCR, сохранённая структура); сомнительные — `defer` с причиной. Штатное `catalog decide` (без переиндексации поиска).

| Решение | Число | Итог |
|---|---|---|
| `accept` (качество OCR читаемо) | 48 | 28 → `published`; 19 → `structured` (не прошли проверку порядка страниц); 1 → ждёт оператора (OpenStax, `cc-by-nc-sa`) |
| `defer` (качество плохое) | 6 | `deferred` с причиной |
| уже `deferred` | 4 | 3 фр./нем. — ложный defer (словарь только русский); 1 — по делу (nachalnyya) |

**Отложено по качеству (6, с причиной):**

| Источник | Причина |
|---|---|
| `aristotel-katigorii-archive` | древнегреческий текст распознан неверно (греч. литеры → кириллица), 68 % страниц с ошибками |
| `debolskii-vvedenie-uchenie-poznanii-archive` | нет текстового слоя (микроформа), страницы пустые |
| `leontev-k-n-vizantizm-slavyanstvo-m` | низкое качество распознавания (доля словарных слов 0,64) |
| `lopatin-polozhitel-nyia-zadachi-filosofii-microform` | микроформа, текст не извлечён |
| `mikhaylovich-sredniy-period-istorii-filosofii-archive` | распознавание не читается (мусорный текст) |
| `radishchev-polnoe-sobrani-e-sochineni-n-2` | 14 % страниц с плохим распознаванием, повреждён франц. текст писем |

**19 принятых по OCR, но не прошедших проверку структуры** (`page_order` — нарушен порядок страниц в скане, страницы не по возрастанию): `berdiaev-sub-specie-aeternitatis`, `g-chelpanov-problema-vospriyatiya-prostranstva`, `gavriil-voskresenskiy-n-istoriya-filosofii-ch`, `ivanovich-emmanuil-kant-17241804`, `ivanovich-lektsii-po-istorii-novoy-filosofii`, `k-istoriya-novoy-filosofii-t-4`, `l-nachala-kontsy`, `lektsii-po-logik`, `leontev-k-n-sobranie-sochineniy-m`, `logika-dlya-gimnaziy`, `markovich-rukovodstvo-k-logike`, `p-filosofiya-plotina`, `radishchev-polnoe-sobrani-e-sochineni-n`, `s-sobranie-sochineniy-t-1/5/8/9/10`, `vasilevich-ponimanii`. Им нужна правка структуры (коррекция порядка страниц), не качество OCR.

**3 фр./нем. в `deferred` — ложная тревога словаря** (текст чистый, но `quality` знает только русский/английский): `condillac-trait-des-sensations-fr-wikisource`, `de-la-recherche-rit-fr-wikisource` (французский), `leibniz-leibnitz-monadologie-deutsch-mit-einer` (немецкий). Для их принятия нужен учёт языка в оценке качества (изменение кода), не входит в этот заход.

## 2.2. Доработка остатков (21.12, без платных вызовов)

**7 книг > 200 МБ → DjVuTXT.** Ссылки файлов в каталоге обновлены на меньший текстовый слой DjVuTXT (0,4–1,9 МБ; резервная копия каталога — `catalog.yaml.bak-2026-12-21`). Итог: **6 опубликовано** (`gegel-nauka-logiki-t-2`, `logika-kak-chast-teorii-poznaniya`, `g-vvedenie-filosofiyu`, `p-g-iz-lektsiy-po-istorii-4/6/7`), 1 (`khvostov-teoriya-istoricheskogo-protsessa`) — `structured` (см. «порядок страниц»).

**Порядок страниц (20 `structured`).** Проверено как экспертом: это **ложное срабатывание** проверки, а не дефект скана — сброс нумерации (предисловие/приложение с собственной нумерацией, напр. «1 после 8») или ошибка OCR в одном номере страницы (напр. «156 после 165»). Штатной правки меток страниц нет (коррекции правят текст/структуру, но не `PageMark`); автоматически исправить нельзя без правки кода (`infer_labels`/`checks.py` — порог надёжности 10 % и проверка `page_order`). Оставлено с причиной.

**3 ложных `deferred` из-за языка** (condillac, de-la-recherche — франц.; leibniz-monadologie — нем.). Текст чистый (проверено по сырому тексту), но `catalog decide accept` отказывает на состоянии `deferred` («версия не ждёт решения о качестве» — метод принимает только `awaiting_quality`), а оценка качества считает акцентированные латинские слова «не словами» (`is_known` в `quality.py`). Нужна правка кода. Оставлено `deferred` с обоснованием.

## 3. Оценка стоимости извлечения

Извлечение — модель **DeepSeek `deepseek-v4-pro`** (GLM `strong` недоступен до 23.12), `reasoning_effort=none`, `max_tokens=12000`, по образцу прошлого прохода `.stack/reextract_6.py` (PRICE_IN=$1.0, PRICE_OUT=$4.0 за 1M токенов).

**Калибровка цены за фрагмент** (из завершённого прошлого прохода, `filling_runs`): 4 источника, 342 фрагмента, 1 460 093 входных / 776 308 выходных токенов, **$4,57** → **≈ $0,0134/фрагмент** (диапазон $0,011–0,016).

**Объём фрагментов целей извлечения** (128 новых минус 7 «>200 МБ» + stepanovich + остаток yurkevich):

| Группа | Источников | Фрагменты (оценка) |
|---|---|---|
| Gutenberg (англ. классика), 16 уже загружено | ~29 | ~6 000 (16 загруженных = 3 392, измерено) |
| archive.org «ok» (< 200 МБ) | ~83 | ~11 000–14 000 (по размерам файлов) |
| Wikisource (нем./фр.) | 3 | ~700 (Кант «Критика чистого разума» и др.) |
| arXiv / DOAJ (совр. статьи) | 5 | ~150 |
| stepanovich (уже загружен, 0 утверждений) | 1 | 76 (измерено) |
| yurkevich (остаток ~7 фрагментов) | 1 | ~7 |
| **Итого** | **~122** | **~18 000–27 000** |

**Оценка стоимости: ~18 000–27 000 фрагментов × $0,0134 ≈ $240–360** (нижняя граница по $0,011 ≈ $200).

**Смета отдельно по разделам** (оценка, ±25 % из-за неизмеренных фрагментов archive.org):

| Раздел | Записей | Фрагментов (оценка) | Стоимость, $ |
|---|---|---|---|
| `epistemology` (75 approved, 73 грузятся + 2 «>200 МБ») | 75 | ~11 000 | **≈ 150** (140–175) |
| — в т.ч. stepanovich + остаток yurkevich | 2 | ~83 | ≈ 1,1 |
| прочие (53 approved, 48 грузятся + 5 «>200 МБ») | 53 | ~9 400 | **≈ 126** (105–150) |
| **Итого** | **128** | **~20 400** | **≈ 275** (245–325) |

Вывод: **полный проход дороже $150** → извлечение не запускалось (п. 4 инструкции). Раздел `epistemology` сам по себе ≈ $150 (на границе лимита), остальные 53 ≈ $126. Варианты сокращения — раздел 4.1.

## 4. Что осталось

1. **Остались нерешаемыми без правки кода/человека:**
   - **20 `structured`** (порядок страниц) — ложное срабатывание (сброс нумерации/ошибка OCR в номере), нет штатной правки меток; нужна правка `infer_labels`/`checks.py`.
   - **10 `deferred`**: 6 плохой OCR (по делу), 3 фр./нем. (чистые, но ложный defer — `is_known` не знает акцентов, и `catalog decide` не принимает `deferred`), 1 nachalnyya (по делу).
   - **1 ждёт оператора** — OpenStax `introduction-to-philosophyweb-pdf` (решение по лицензии `cc-by-nc-sa`).
   - **2 без версии** — DOAJ (De Gruyter Brill за бот-защитой, DOI отдаёт 202 с пустым телом; нужен ручной снимок PDF).
2. **Извлечение** после 23.12 — `python sources-all/.stack/extract_glm.py` (GLM 5.4). Цели — 304 опубликованных (в т.ч. stepanovich, остаток yurkevich); `--source-id` для выборочного прогона.
3. **Финал:** `python -m philograph.knowledge.quality_report --json`; проверка `running`; точечная дедупликация; 2 `public-domain-ru` (`external_processing=false`) — извлечение запрещено.
4. **Переиндексация поиска** (события `source.published` в outbox, в очередь не диспатчились) и 346 утверждений на снятых сущностях / 193 сироты — отдельная чистка.

## 4.1. Варианты сокращения стоимости извлечения

1. **Только раздел `epistemology`** (75 источников, пилотный раздел продукта): ≈ $150 — на границе лимита. Остальные 53 (≈ $126) — отдельным заходом после решения.
2. **Подмножество epistemology** (например, 47 учебников/справочников или только первоисточники): кратно дешевле.
3. **Более дешёвая модель:** `deepseek-flash` (в `config/llm.yaml`: вход $0,30 / выход $1,20 за 1M) — в ~3–4 раза дешевле `deepseek-v4-pro`, но ниже точность извлечения и выше отбраковка. Для чернового прохода допустимо, для итоговых данных — нет (п. 3 инструкции: «не используй fake-модели», но flash — реальная, слабее).
4. **Дождаться GLM 5.4 после 23.12** (роль `strong`): выше точность, выход $2,20/1M (в ~1,8 раза дешевле выхода v4-pro). Сейчас GLM недоступен (ошибка 1310, лимит).
5. **Ночное окно DeepSeek** (`config/llm.yaml`, 16:30–00:30 UTC, ×0,5): при запуске в ночное окно фактическая цена вполовину ниже — это ужимает ~$275 до ~$140–160. Требует проверки, что провайдер действительно применяет ночной тариф.

## 4.2. Решение владельца и план GLM (после 23.12)

**Решение владельца (20.12):** платное извлечение на DeepSeek не запускать; завершить только бесплатную загрузку/предобработку доступных approved-источников (кроме 7 «файл > 200 МБ»); извлечение — ждать GLM 5.4 после 23.12.

**Готовый скрипт:** `sources-all/.stack/extract_glm.py` (Z.ai GLM, `glm-5.4`, тариф вход $0,6 / выход $2,2 за 1M, чекпоинт `extract_state_glm.json`). Запуск после 23.12:

```powershell
# все цели (активные опубликованные без done-запуска glm):
python extract_glm.py
# только epistemology:
python extract_glm.py --source-id <id1> --source-id <id2> ...
# остаток yurkevich (пропустить первые 53 фрагмента):
python extract_glm.py --source-id yurkevich-razum-po-ucheniyu-platona-opyt --skip-fragments 53
```

**Оценка GLM:** ~20 400 фрагментов × ~$0,0076/фрагмент ≈ **$155** (тариф $0,6/$2,2; при reasoning-токенах GLM — возможно выше, замерить на пробе `--limit-fragments 2`). Эпистемология (75) ≈ $80–90, остальные 53 ≈ $70.

**Продолжение с чекпоинта:** скрипт идемпотентен — пропускает источники со статусом `done` в `extract_state_glm.json` и версии с `done`-запуском glm в `filling_runs`; повторный запуск продолжает с первого незавершённого источника. Перед запуском — резервная копия `stack.knowledge.db`.

## 5. Команды воспроизведения

```powershell
$main = "C:\Users\Ivano\Desktop\ai-philosophy-platform\ai-history-of-philosophy-platform"
$env:PHILOGRAPH_DATABASE_URL = "sqlite:///$($main.Replace('\','/'))/.stack/stack.db"
$env:PHILOGRAPH_FILES_ROOT = "$main\.stack\files"

# Загрузка (идеимпотентно, чекпоинт):
& "$main\.venv\Scripts\python.exe" "C:\Users\Ivano\Desktop\ai-philosophy-platform\sources-all\.stack\sync_inproc.py"

# Оценка стоимости / список целей:
& "$main\.venv\Scripts\python.exe" "C:\Users\Ivano\Desktop\ai-philosophy-platform\sources-all\.stack\frag_estimate.py"

# Извлечение (после решения по бюджету):
& "$main\.venv\Scripts\python.exe" "C:\Users\Ivano\Desktop\ai-philosophy-platform\sources-all\.stack\extract_all.py"

# Качество:
& "$main\.venv\Scripts\python.exe" -m philograph.knowledge.quality_report --json
```

Резервные копии: `.stack/backup-sources-all-2026-12-20/` (knowledge/library/queue/search).
