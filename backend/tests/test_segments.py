import random
import unittest
from threading import Event
from types import SimpleNamespace
from unittest.mock import Mock, patch

from inference_runtime import LOCAL_INFERENCE_LOCK
from providers import hymt, nllb, ollama
from segments import bisect, nllb_segments, prompt_segments


class SegmentTests(unittest.TestCase):
    def test_sentence_boundaries_keep_abbreviations_decimals_quotes_and_layout(self):
        text = '  Dr. Kim paid $8.50.  "Really?"\r\n\tSee example.com.\n\n'
        parts = list(nllb_segments(text, "kor_Hang"))
        self.assertEqual("".join(parts), text)
        self.assertEqual([p for p in parts if not p.isspace()], [
            "Dr. Kim paid $8.50.", '"Really?"', "See example.com.",
        ])

    def test_unspaced_sentences_use_target_spacing(self):
        text = "こんにちは。明日は？「はい！」"
        self.assertEqual("".join(nllb_segments(text, "zho_Hans")), text)
        self.assertEqual("".join(nllb_segments(text, "eng_Latn")), "こんにちは。 明日は？ 「はい！」")

    def test_bounded_parts_preserve_all_characters_even_without_spaces(self):
        rng = random.Random(42)
        for text in (
            "가" * 5000, "🌎" * 5000, "hello world, " * 300, "a" * 5000,
            "".join(rng.choices("abcdef你好？！가🙂\n \t\r.", k=5000)),
        ):
            for pieces, limit in ((nllb_segments(text, "jpn_Jpan"), 384),
                                  (prompt_segments(text, 4096), 1920)):
                parts = list(pieces)
                self.assertEqual("".join(parts), text)
                self.assertTrue(all(0 < len(p.encode()) <= limit for p in parts))

    def test_short_llm_input_keeps_context_and_long_input_preserves_separators(self):
        text = "A short sentence. The next one.\nAnd another."
        self.assertEqual(list(prompt_segments(text, 4096)), [text])
        self.assertEqual(list(prompt_segments("hello. " * 12, 384)), [
            "hello. " * 8 + "hello.", " ", "hello. hello. hello.", " ",
        ])

    def test_bisect_always_makes_progress(self):
        for text in ["Two words", "a  b", "xy", "中文", "안녕하세요!"]:
            parts = bisect(text)
            self.assertEqual("".join(parts), text)
            self.assertTrue(all(len(p) < len(text) for p in parts))
        with self.assertRaisesRegex(RuntimeError, "limit"):
            bisect("x")


def hypothesis(text, *, complete=True):
    tokens = ["kor_Hang", text]
    if complete:
        tokens.append("</s>")
    return SimpleNamespace(hypotheses=[tokens])


class NLLBParagraphTests(unittest.TestCase):
    def setUp(self):
        self.provider = nllb.NLLBProvider()
        self.provider._translator = Mock()
        tk = self.provider._tokenizer = Mock(eos_token="</s>")
        tk.encode.side_effect = lambda s: [s]
        tk.convert_ids_to_tokens.side_effect = tk.convert_tokens_to_ids.side_effect = lambda ids: ids
        tk.decode.side_effect = lambda tokens: "".join(tokens)
        self.batch = self.provider._translator.translate_batch
        self.batch.side_effect = lambda inputs, **kw: [hypothesis(row[0].upper()) for row in inputs]

    def stream(self, text, **kwargs):
        return self.provider.stream_translate(text, "eng_Latn", "kor_Hang", **kwargs)

    def test_first_result_is_prompt_then_ordered_deduplicated_batches_and_edit_reuse(self):
        text = "First. Second.  Third! Second.\n\nLast."
        stream = self.stream(text)
        self.assertEqual(next(stream), "FIRST.")
        self.assertEqual(self.batch.call_args.args[0], [["First."]])
        self.assertEqual("FIRST." + "".join(stream), text.upper())
        self.assertEqual(self.batch.call_count, 2)
        self.assertEqual(self.batch.call_args.args[0], [["Second."], ["Third!"], ["Last."]])
        self.assertEqual(self.batch.call_args.kwargs["target_prefix"], [["kor_Hang"]] * 3)
        self.assertEqual(self.batch.call_args.kwargs["beam_size"], 4)
        self.assertTrue(self.batch.call_args.kwargs["return_end_token"])
        self.assertEqual(self.batch.call_args.kwargs["max_input_length"], 0)
        changed = text.replace("Third!", "Changed!")
        self.assertEqual(self.provider.translate(changed, "eng_Latn", "kor_Hang"), changed.upper())
        self.assertEqual(self.batch.call_args.args[0], [["Changed!"]])
        self.assertEqual(self.batch.call_count, 3)

    def test_missing_eos_splits_only_the_capped_item_and_caches_complete_text(self):
        self.batch.side_effect = lambda inputs, **kw: [
            hypothesis("TRUNCATED", complete=False) if row[0] == "two words" else hypothesis(row[0])
            for row in inputs
        ]
        for _ in range(2):
            self.assertEqual("".join(self.stream("two words")), "two words")
        self.assertEqual(self.batch.call_count, 2)
        self.assertNotIn("TRUNCATED", self.provider._cache.values())

    def test_cannot_cache_empty_or_permanently_incomplete_output(self):
        for result in [hypothesis(""), hypothesis("partial", complete=False)]:
            self.batch.side_effect = lambda inputs, **kw: [result for row in inputs]
            with self.assertRaises(RuntimeError):
                list(self.stream("x"))
            self.assertFalse(self.provider._cache)
            self.assertFalse(LOCAL_INFERENCE_LOCK.locked())

    def test_cancellation_after_first_batch_prevents_more_work(self):
        cancel = Event()
        stream = self.stream(" ".join(f"Sentence {i}." for i in range(35)), cancel=cancel)
        self.assertEqual(next(stream), "SENTENCE 0.")
        self.assertEqual(next(stream), " ")
        self.assertEqual(next(stream), "SENTENCE 1.")
        self.assertEqual(len(self.batch.call_args.args[0]), nllb.BATCH_SIZE)
        self.assertFalse(LOCAL_INFERENCE_LOCK.locked())
        cancel.set()
        with self.assertRaises(InterruptedError):
            next(stream)
        self.assertEqual(self.batch.call_count, 2)


class PromptProviderTests(unittest.TestCase):
    def test_long_paragraphs_are_bounded_and_sync_matches_stream(self):
        text = "안녕하세요. " * 500
        hy = hymt.HyMTProvider()
        hy._llm = Mock()
        oll = ollama.OllamaProvider()
        for provider, method in [(hy, "_stream_translate_line"), (oll, "_stream_part")]:
            with patch.object(provider, method, side_effect=lambda part, *_: iter([part])) as stream, \
                    patch.object(oll, "_translate", side_effect=lambda part, *_: part):
                self.assertEqual("".join(provider.stream_translate(text, "kor_Hang", "eng_Latn")), text)
                self.assertGreater(stream.call_count, 1)
                self.assertTrue(all(len(c.args[0].encode()) <= 1920 for c in stream.call_args_list))
                self.assertEqual(provider.translate(text, "kor_Hang", "eng_Latn"), text)
