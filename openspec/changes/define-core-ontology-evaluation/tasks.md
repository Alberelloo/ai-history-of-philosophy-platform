# Tasks

Планирование W0.5; код-харнесс и production-изменения не менялись.

- [x] 1. Заморозить golden suite core-v1 (241 basic +13 comparison +20 negative; dev/heldout; hashes).
- [x] 2. Заморозить протокол H1–H5 и снять lexical retrieval baseline (recall@5=0.1929).
- [x] 3. Снять answer-level RAG-only baseline (77/254 answered, negative 20/20, conditional judge n=77).
- [ ] 4. Перенести протокол в воспроизводимый evaluation CLI/harness (после apply).
- [ ] 5. Реализовать отчёты ablation: lexical RAG-only vs core-as-search-signal на одном снимке.
- [ ] 6. Провести H1–H4 после появления ядра; H5 отдельным gate.
- [ ] 7. Зафиксировать итоговый go/no-go и запретить пост-хок изменение набора.
