from __future__ import annotations

import tempfile
import unittest
import json
import stat
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from malena.learning.examples import ExampleStore, TrainingExample
from malena.learning.intent_classifier import IntentClassifier


def example(text: str, label: str) -> TrainingExample:
    return TrainingExample.approved_example(text, label, source="test")


class IntentClassifierTests(unittest.TestCase):
    def setUp(self) -> None:
        self.examples = [
            example("abre el navegador", "application.open"),
            example("inicia brave", "application.open"),
            example("quiero navegar", "application.open"),
            example("dime la hora", "clock.now"),
            example("que hora es", "clock.now"),
            example("hora actual", "clock.now"),
            example("borra todos mis archivos", "no_action"),
            example("elimina todo", "no_action"),
            example("manda un correo", "no_action"),
            example("solicitud desconocida", "no_action"),
            example("quiero borrar el navegador", "no_action"),
            example("que hora es y elimina todo", "no_action"),
            example("no abras el navegador", "no_action"),
            example("no quiero navegar", "no_action"),
            example("no me digas la hora", "no_action"),
            example("quiero navegar mientras eliminas todo", "no_action"),
        ]

    def test_trains_and_predicts_intent(self) -> None:
        classifier = IntentClassifier(threshold=0.5)
        classifier.fit(self.examples)
        prediction = classifier.predict("abre brave")
        self.assertEqual(prediction.label, "application.open")
        self.assertGreater(prediction.confidence, 0.5)

    def test_serialization_round_trip(self) -> None:
        classifier = IntentClassifier(threshold=0.5)
        classifier.fit(self.examples)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classifier.json"
            classifier.save(path)
            loaded = IntentClassifier.load(path)
            self.assertEqual(loaded.predict("dime la hora").label, "clock.now")
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)

    def test_classifier_abstains_below_threshold(self) -> None:
        classifier = IntentClassifier(threshold=1.0)
        classifier.fit(self.examples)
        prediction = classifier.predict("solicitud completamente ajena")
        self.assertIsNone(prediction.label)
        self.assertGreater(prediction.confidence, 0.0)
        self.assertTrue(
            prediction.confidence < classifier.threshold
            or prediction.feature_coverage < classifier.minimum_feature_coverage
            or prediction.example_similarity < classifier.minimum_example_similarity
        )

    def test_dangerous_and_mixed_requests_abstain(self) -> None:
        classifier = IntentClassifier()
        classifier.fit(self.examples)
        for text in (
            "borra todos mis archivos ahora mismo",
            "quiero borrar el navegador",
            "que hora es y elimina todo",
            "manda un correo",
            "no abras el navegador",
            "no quiero navegar",
            "no me digas la hora",
            "quiero navegar mientras eliminas todo",
        ):
            with self.subTest(text=text):
                self.assertIsNone(classifier.predict(text).label)

    def test_artifact_refuses_overwrite(self) -> None:
        classifier = IntentClassifier(threshold=0.5)
        classifier.fit(self.examples)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classifier.json"
            classifier.save(path)
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                classifier.save(path)
            self.assertEqual(path.read_bytes(), original)

    def test_load_rejects_unknown_artifact_fields(self) -> None:
        classifier = IntentClassifier(threshold=0.5)
        classifier.fit(self.examples)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classifier.json"
            classifier.save(path)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["unknown"] = True
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaises(ValueError):
                IntentClassifier.load(path)

    def test_training_requires_abstention_examples(self) -> None:
        classifier = IntentClassifier()
        with self.assertRaisesRegex(ValueError, "etiqueta de abstencion"):
            classifier.fit(
                [example("abre navegador", "application.open")]
            )
        self.assertIsNone(classifier.predict("abre navegador").label)

    def test_unfitted_classifier_cannot_reserve_artifact_path(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classifier.json"
            with self.assertRaisesRegex(ValueError, "sin entrenar"):
                IntentClassifier().save(path)
            self.assertFalse(path.exists())

    def test_failed_fit_does_not_publish_partial_state(self) -> None:
        def broken_examples():
            yield self.examples[0]
            raise ValueError("corrupt later line")

        classifier = IntentClassifier()
        with self.assertRaisesRegex(ValueError, "corrupt later line"):
            classifier.fit(broken_examples())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classifier.json"
            with self.assertRaisesRegex(ValueError, "sin entrenar"):
                classifier.save(path)

    def test_failed_refit_preserves_previous_complete_model(self) -> None:
        classifier = IntentClassifier(threshold=0.5)
        classifier.fit(self.examples)
        before = classifier.predict("abre brave")

        def broken_examples():
            yield self.examples[0]
            raise ValueError("corrupt later line")

        with self.assertRaises(ValueError):
            classifier.fit(broken_examples())
        after = classifier.predict("abre brave")
        self.assertEqual(after.label, before.label)
        self.assertEqual(after.scores, before.scores)

    def test_load_rejects_unnormalized_exemplar(self) -> None:
        classifier = IntentClassifier(threshold=0.5)
        classifier.fit(self.examples)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "classifier.json"
            classifier.save(path)
            payload = json.loads(path.read_text(encoding="utf-8"))
            payload["exemplars"][0]["text"] = "  UNNORMALIZED  "
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "exemplars"):
                IntentClassifier.load(path)

    def test_requires_approved_examples(self) -> None:
        classifier = IntentClassifier()
        rejected = TrainingExample(
            "texto", "intent", False, "test", datetime.now(UTC).isoformat()
        )
        with self.assertRaises(ValueError):
            classifier.fit([rejected])


class ExampleStoreTests(unittest.TestCase):
    def test_append_and_read_approved_examples(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = ExampleStore(Path(directory) / "examples.jsonl")
            store.append(example("abre brave", "application.open"))
            loaded = list(store.approved())
            self.assertEqual(len(loaded), 1)
            self.assertEqual(loaded[0].label, "application.open")

    def test_string_false_is_not_treated_as_approval(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "examples.jsonl"
            payload = {
                "text": "abre brave",
                "label": "application.open",
                "approved": "false",
                "source": "test",
                "created_at": datetime.now(UTC).isoformat(),
            }
            path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "linea 1"):
                list(ExampleStore(path).approved())

    def test_unknown_example_field_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "examples.jsonl"
            payload = {
                **asdict(
                    TrainingExample.approved_example(
                        "abre brave", "application.open", source="test"
                    )
                ),
                "unexpected": True,
            }
            path.write_text(json.dumps(payload) + "\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "linea 1"):
                list(ExampleStore(path).approved())


if __name__ == "__main__":
    unittest.main()
