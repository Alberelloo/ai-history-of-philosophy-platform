"""Фоновый исполнитель очереди сервиса знаний.

Сервис знаний подписан на ``knowledge:*`` (``app.subscribe``), поэтому задачи своей подписки
обязан разбирать сам: отдельный процесс ``philograph.worker`` берёт только задачи библиотеки.
Цикл не завершается от сбоя захвата задачи — пишет ``knowledge.queue.failed`` и продолжает
опрос после паузы.
"""

from __future__ import annotations

import threading

from philograph.platform import events
from philograph.platform.queue import Queue

events.define(
    "knowledge.queue.failed",
    "warning",
    "Сбой фонового цикла очереди сервиса знаний",
    required=("reason",),
)
events.define(
    "knowledge.queue.started",
    "info",
    "Фоновый исполнитель очереди сервиса знаний запущен",
    required=("service",),
)


def serve(queue: Queue, stop: threading.Event, *, idle_seconds: float = 1.0) -> None:
    """Берёт готовые задачи, пока не попросят остановиться; сбой цикла — событие и пауза."""
    while not stop.is_set():
        try:
            worked = queue.run_once()
        except Exception as exc:  # цикл не должен умирать от сбоя базы или захвата
            events.emit("knowledge.queue.failed", reason=f"{type(exc).__name__}: {exc}"[:300])
            stop.wait(idle_seconds)
            continue
        if not worked:
            stop.wait(idle_seconds)


def start(queue: Queue, *, idle_seconds: float = 1.0) -> tuple[threading.Thread, threading.Event]:
    """Запускает фоновый цикл и возвращает поток и событие остановки."""
    stop = threading.Event()
    thread = threading.Thread(
        target=serve,
        args=(queue, stop),
        kwargs={"idle_seconds": idle_seconds},
        daemon=True,
        name="knowledge-queue",
    )
    thread.start()
    events.emit("knowledge.queue.started", service="knowledge")
    return thread, stop
