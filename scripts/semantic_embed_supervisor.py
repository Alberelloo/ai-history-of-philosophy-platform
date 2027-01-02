"""Минимальный host-supervisor для CPU embedding worker: перезапуск с backoff и лог.

Запускает scripts/semantic_embed_worker.py тем же Python (обычно .venv), пробрасывает
PHI_EMBED_*; модель по умолчанию — ../jina-v3 относительно репозитория.
"""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKER = ROOT / "scripts" / "semantic_embed_worker.py"


def main() -> int:
    env = os.environ.copy()
    env.setdefault("PHI_EMBED_MODEL_DIR", str(ROOT.parent / "jina-v3"))
    env.setdefault("PHI_EMBED_THREADS", "16")
    env.setdefault("PHI_EMBED_WORKER_PORT", "8765")
    env.setdefault("PHI_EMBED_WORKER_HOST", "127.0.0.1")
    child: subprocess.Popen[bytes] | None = None
    stopping = False

    def stop(*_: object) -> None:
        nonlocal stopping
        stopping = True
        if child is not None and child.poll() is None:
            child.terminate()

    signal.signal(signal.SIGINT, stop)
    signal.signal(signal.SIGTERM, stop)
    while not stopping:
        started = time.monotonic()
        print(f"supervisor: start worker {WORKER}", flush=True)
        child = subprocess.Popen([sys.executable, str(WORKER)], env=env)
        code = child.wait()
        if stopping:
            break
        print(f"supervisor: worker exit={code}; restart через backoff", flush=True)
        # Если процесс проработал больше минуты — перезапуск сразу, иначе ждём до 5 секунд.
        if time.monotonic() - started < 60:
            time.sleep(min(5.0, 1.0 + abs(code or 1) * 0.1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
