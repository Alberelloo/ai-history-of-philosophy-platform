# Tasks (R2/R3, draft)

- [ ] 1. Импортировать research fast_vectors_chunks (383600 chunks) в штатный Qdrant-индекс/работую копию батчами; сверить count/dim/payload.
- [x] 2. Реализовать semantic-only режим поиска и fail-open lexical fallback без онтологии.
- [ ] 3. Вынести jina-v3 worker в стабильный процесс; убрать зависимость HTTP-поиска от in-process DirectML.
- [ ] 4. Закрыть или явно покрыть fallback для19366 длинных документов; зафиксировать manifest покрытия.
- [ ] 5. OpenSpec тесты: semantic-only ранжирование, фильтры, per_chapter, fallback, деградация health, отсутствие ontology.
  - [x] semantic-only ранжирование, фильтры, per_chapter, fallback (недоступность, пустой/короткий semantic, непокрытые документы), деградация (событие, semantic_used=false), отсутствие ontology — `tests/search/test_semantic_only.py`
  - [ ] деградация health — вместе с п. 3 (service-runtime: Health различает available/degraded/lexical fallback)
- [ ] 6. Shadow/staging: latency/error/coverage/candidate integrity; отчёт.
- [ ] 7. Production gate только после shadow PASS; мониторинг H5 quality coverage.
