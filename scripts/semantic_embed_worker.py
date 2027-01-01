"""I2 shadow stable CPU query embedding worker (jina-v3, task_id=0), stdlib HTTP server."""

from __future__ import annotations

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastembed.common.preprocessor_utils import load_tokenizer

MODEL = Path(os.environ.get("PHI_EMBED_MODEL_DIR", "/models/jina-v3"))
PORT = int(os.environ.get("PHI_EMBED_WORKER_PORT", "8765"))
lock = threading.Lock()
tok = None
sess = None
names = set()
started = None


def load():
    global tok, sess, names, started
    if sess is None:
        t = time.time()
        tok, _ = load_tokenizer(MODEL)
        opts = ort.SessionOptions()
        opts.intra_op_num_threads = int(os.environ.get("PHI_EMBED_THREADS", "16"))
        opts.inter_op_num_threads = 1
        opts.add_session_config_entry("session.intra_op.allow_spinning", "0")
        sess = ort.InferenceSession(
            str(MODEL / "onnx/model.onnx"), sess_options=opts, providers=["CPUExecutionProvider"]
        )
        names = {n.name for n in sess.get_inputs()}
        started = round(time.time() - t, 1)
        print("cpu worker loaded", started, flush=True)


def embed_query(texts):
    with lock:
        enc = tok.encode_batch(texts)
        ids = np.array([e.ids for e in enc], dtype=np.int64)
        mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
        feeds = {"input_ids": ids, "attention_mask": mask}
        if "token_type_ids" in names:
            feeds["token_type_ids"] = np.zeros_like(ids)
        if "task_id" in names:
            feeds["task_id"] = np.array(0, dtype=np.int64)
        te = sess.run(None, feeds)[0]
        m = mask.astype(np.float32)[:, :, None]
        p = (te.astype(np.float32) * m).sum(axis=1) / np.maximum(m.sum(axis=1), 1e-9)
        p = p / np.maximum(np.linalg.norm(p, axis=1, keepdims=True), 1e-12)
        return p.astype(np.float32)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path in ("/health", "/api/health", "/v1/health"):
            self._send(
                200,
                {
                    "status": "ok",
                    "model": "jina-v3",
                    "dimension": 1024,
                    "provider": "CPUExecutionProvider",
                    "task_id": 0,
                    "backend": "onnxruntime-local",
                    "load_seconds": started,
                },
            )
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if self.path not in ("/embed", "/api/embed", "/v1/embed"):
            return self._send(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(n) or b"{}")
            texts = body.get("texts")
            task = body.get("task", "query")
            if (
                task != "query"
                or not isinstance(texts, list)
                or not all(isinstance(x, str) for x in texts)
            ):
                return self._send(400, {"error": "only task=query and texts[] supported"})
            t = time.time()
            vec = embed_query(texts)
            self._send(
                200,
                {
                    "vectors": vec.tolist(),
                    "dimension": 1024,
                    "model": "jina-v3",
                    "seconds": round(time.time() - t, 3),
                },
            )
        except Exception as e:
            self._send(500, {"error": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetThreadExecutionState(
            0x80000001
        )  # keep system awake while worker serves latency runs
    load()
    for warm in ("прогрев", "Что такое философия?", "философия разум познание бытие " * 40):
        embed_query([warm])
    print("listening", PORT, flush=True)
    ThreadingHTTPServer(
        (os.environ.get("PHI_EMBED_WORKER_HOST", "0.0.0.0"), PORT), H
    ).serve_forever()
