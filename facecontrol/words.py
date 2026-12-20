"""تنبؤ الكلمات: قائمة تردد حقيقية + تعلّم محلي من كتابة المستخدم (كلمة وكلمة تالية)."""
import json
import logging
import os
import re
import threading

from .commands import norm
from .config import data_dir, resource

log = logging.getLogger(__name__)
_WORD = re.compile(r"[ء-ي]+|[A-Za-z']+")
STARTERS = {"ar": ["أنا", "ممكن", "عايز", "لو", "من"], "en": ["I", "can", "please", "the", "yes"]}


class Predictor:
    def __init__(self, user_file=None):
        self.user_file = user_file or data_dir() / "words.json"
        self.lock = threading.Lock()
        self.base = {}
        for lang in ("ar", "en"):
            try:
                words = resource("data", f"words_{lang}.txt").read_text(encoding="utf-8").split()
            except OSError:
                log.error("missing word list %s", lang)
                words = []
            self.base[lang] = [(norm(w), w) for w in words]
        self.counts, self.pairs = {}, {}
        try:
            d = json.loads(self.user_file.read_text(encoding="utf-8"))
            self.counts = {str(k): int(v) for k, v in d.get("counts", {}).items()}
            self.pairs = {str(k): {str(a): int(b) for a, b in v.items()}
                          for k, v in d.get("pairs", {}).items()}
        except FileNotFoundError:
            pass
        except Exception:
            log.exception("learned words unreadable")

    def predict(self, text, lang="ar", n=5):
        tokens = _WORD.findall(text)
        typing = bool(text) and not text[-1].isspace() and bool(tokens)
        prefix = norm(tokens[-1]) if typing else ""
        prev = tokens[-2] if typing and len(tokens) > 1 else (tokens[-1] if tokens and not typing else None)
        arabic = lang == "ar"

        def right_script(w):
            return ("؀" <= w[0] <= "ۿ") == arabic

        out, seen = [], set()

        def add(w):
            key = norm(w)
            if len(out) < n and key not in seen and key.startswith(prefix) and key != prefix and right_script(w):
                seen.add(key)
                out.append(w)

        with self.lock:
            if prev:
                for w, _ in sorted(self.pairs.get(prev, {}).items(), key=lambda x: -x[1]):
                    add(w)
            for w, _ in sorted(self.counts.items(), key=lambda x: -x[1]):
                add(w)
        if prefix:
            for key, w in self.base[lang]:
                if len(out) >= n:
                    break
                if key.startswith(prefix):
                    add(w)
        else:
            for w in STARTERS[lang]:
                add(w)
        return out

    def learn(self, text):
        tokens = [t for t in _WORD.findall(text) if len(t) > 1]
        if not tokens:
            return
        with self.lock:
            for i, w in enumerate(tokens):
                self.counts[w] = self.counts.get(w, 0) + 1
                if i:
                    nxt = self.pairs.setdefault(tokens[i - 1], {})
                    nxt[w] = nxt.get(w, 0) + 1
            if len(self.counts) > 4000:
                self.counts = dict(sorted(self.counts.items(), key=lambda x: -x[1])[:3000])
                self.pairs = {k: v for k, v in self.pairs.items() if k in self.counts}
            self._save()

    def forget(self):
        with self.lock:
            self.counts, self.pairs = {}, {}
            self._save()

    def _save(self):
        tmp = self.user_file.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps({"counts": self.counts, "pairs": self.pairs}, ensure_ascii=False),
                           encoding="utf-8")
            os.replace(tmp, self.user_file)
        except OSError:
            log.exception("could not save learned words")
