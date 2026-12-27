"""NLLB-200 engine — local inference via CTranslate2 (int8).

Light enough to run on a free HuggingFace Spaces CPU. Heavy objects load lazily
on first use and are shared across requests.
"""

from __future__ import annotations

import os
from collections import OrderedDict
from collections.abc import Iterator
from threading import Event, Lock

from inference_runtime import check_cancelled, cpu_thread_count, local_inference
from languages import is_valid
from providers.base import TranslationProvider
from segments import bisect, nllb_segments

MODEL_DIR = os.environ.get("CT2_MODEL_DIR", "models/nllb-200-distilled-600M-int8")
HF_MODEL = os.environ.get("HF_MODEL", "facebook/nllb-200-distilled-600M")
DEVICE = os.environ.get("CT2_DEVICE", "cpu")
COMPUTE_TYPE = os.environ.get("CT2_COMPUTE_TYPE", "int8")
MAX_DECODING_LENGTH = int(os.environ.get("MAX_DECODING_LENGTH", "256"))
N_THREADS = int(os.environ.get("CT2_THREADS", "0"))
BATCH_SIZE = 8


class NLLBProvider(TranslationProvider):
    id = "nllb"
    name = "NLLB-200 (600M)"
    kind = "local"
    description = "Meta's open translation model · 200 languages · runs offline"
    private = True
    setup_hint = "Convert the model: `python convert_model.py`"

    def __init__(self) -> None:
        self._translator = None
        self._tokenizer = None
        self._lock = Lock()
        self._infer_lock = Lock()  # HF fast tokenizers are not thread-safe
        self._cache: OrderedDict[tuple[str, str, str], str] = OrderedDict()
        self._cache_lock = Lock()

    def is_available(self) -> bool:
        return os.path.isdir(MODEL_DIR)

    def _ensure_loaded(self) -> None:
        if self._translator is not None:
            return
        with self._lock:
            if self._translator is not None:
                return
            import ctranslate2
            import transformers

            # Load the tokenizer first and publish `_translator` LAST: it is the
            # guard the fast path checks, so a concurrent request must never see
            # the translator ready while the tokenizer is still None.
            try:
                tokenizer = transformers.AutoTokenizer.from_pretrained(HF_MODEL, local_files_only=True)
            except OSError:
                tokenizer = transformers.AutoTokenizer.from_pretrained(HF_MODEL)
            translator = ctranslate2.Translator(
                MODEL_DIR,
                device=DEVICE,
                compute_type=COMPUTE_TYPE,
                intra_threads=cpu_thread_count(N_THREADS),
                inter_threads=1,
            )
            self._tokenizer = tokenizer
            self._translator = translator

    def _cached_line(self, key: tuple[str, str, str]) -> str | None:
        with self._cache_lock:
            if key not in self._cache:
                return None
            self._cache.move_to_end(key)
            return self._cache[key]

    def _decode(self, texts: list[str], tgt: str, cancel: Event | None) -> list[str]:
        """Decode under the inference lock. Never publish a capped hypothesis."""
        check_cancelled(cancel)
        tokenizer = self._tokenizer
        sources = [tokenizer.convert_ids_to_tokens(tokenizer.encode(text)) for text in texts]
        results = self._translator.translate_batch(
            sources, target_prefix=[[tgt] for _ in sources], beam_size=4,
            max_input_length=0, max_decoding_length=MAX_DECODING_LENGTH,
            return_end_token=True,
        )
        check_cancelled(cancel)
        output = []
        for text, result in zip(texts, results, strict=True):
            tokens = result.hypotheses[0][1:]  # drop target language
            if not tokens or tokens[-1] != tokenizer.eos_token:
                # A high expansion ratio can exhaust the output budget even
                # for a short source. Discard the partial result and retry.
                pieces = bisect(text)
                translated = iter(self._decode([p for p in pieces if not p.isspace()], tgt, cancel))
                output.append("".join(p if p.isspace() else next(translated) for p in pieces))
                continue
            value = tokenizer.decode(tokenizer.convert_tokens_to_ids(tokens[:-1]))
            if not value.strip():
                raise RuntimeError("NLLB returned no translation. Try another engine.")
            output.append(value)
        return output

    def _batch(
        self, texts: list[str], src: str, tgt: str, cancel: Event | None
    ) -> dict[str, str]:
        # Serialize tokenizer use: the Rust fast tokenizer raises "Already
        # borrowed" under concurrent access, and setting src_lang mutates it.
        with local_inference(cancel), self._infer_lock:
            ready = {}
            missing = []
            for text in dict.fromkeys(texts):
                cached = self._cached_line((text, src, tgt))
                if cached is not None:
                    ready[text] = cached
                else:
                    missing.append(text)
            if not missing:
                return ready
            self._tokenizer.src_lang = src
            translations = self._decode(missing, tgt, cancel)
            check_cancelled(cancel)
            with self._cache_lock:
                for text, translated in zip(missing, translations, strict=True):
                    self._cache[(text, src, tgt)] = ready[text] = translated
                while len(self._cache) > 2048:
                    self._cache.popitem(last=False)
            return ready

    def translate(self, text, src, tgt, api_key=None, model=None) -> str:
        return "".join(self.stream_translate(text, src, tgt, api_key, model))

    def stream_translate(
        self, text, src, tgt, api_key=None, model=None, cancel: Event | None = None
    ) -> Iterator[str]:
        check_cancelled(cancel)
        if not is_valid(src) or not is_valid(tgt):
            raise ValueError("Unknown language code for NLLB.")
        self._ensure_loaded()
        # Show the first sentence promptly. Batch the rest in small groups
        # to amortize beam search without monopolizing the shared CPU slot.
        parts = list(nllb_segments(text, tgt))
        first = True
        ready = {}
        for index, part in enumerate(parts):
            check_cancelled(cancel)
            if part.isspace():
                yield part
                continue
            value = ready.get(part) or self._cached_line((part, src, tgt))
            if value is None:
                batch = [part]
                if not first:
                    for following in parts[index + 1:]:
                        if following.isspace():
                            continue
                        batch.append(following)
                        if len(batch) == BATCH_SIZE:
                            break
                ready = self._batch(batch, src, tgt, cancel)
                value = ready[part]
            first = False
            yield value
