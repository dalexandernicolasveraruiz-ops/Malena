from __future__ import annotations

import json
import math
import os
import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Mapping
from uuid import uuid4

from malena.core.router import normalize_text
from malena.learning.examples import TrainingExample


@dataclass(frozen=True, slots=True)
class IntentPrediction:
    label: str | None
    confidence: float
    feature_coverage: float
    example_similarity: float
    scores: Mapping[str, float]


class IntentClassifier:
    """Small character n-gram classifier that can be retrained on this laptop."""

    ABSTAIN_LABELS = frozenset({"no_action", "clarify", "deny"})

    def __init__(
        self,
        *,
        ngram_min: int = 3,
        ngram_max: int = 5,
        alpha: float = 1.0,
        threshold: float = 0.92,
        minimum_feature_coverage: float = 0.25,
        minimum_example_similarity: float = 0.10,
    ) -> None:
        if ngram_min < 1 or ngram_max < ngram_min:
            raise ValueError("Rango de n-gramas invalido")
        if alpha <= 0:
            raise ValueError("alpha debe ser positivo")
        if not 0.0 <= threshold <= 1.0:
            raise ValueError("threshold debe estar entre 0 y 1")
        if not 0.0 <= minimum_feature_coverage <= 1.0:
            raise ValueError("minimum_feature_coverage debe estar entre 0 y 1")
        if not 0.0 <= minimum_example_similarity <= 1.0:
            raise ValueError("minimum_example_similarity debe estar entre 0 y 1")
        self.ngram_min = ngram_min
        self.ngram_max = ngram_max
        self.alpha = alpha
        self.threshold = threshold
        self.minimum_feature_coverage = minimum_feature_coverage
        self.minimum_example_similarity = minimum_example_similarity
        self._label_counts: Counter[str] = Counter()
        self._feature_counts: dict[str, Counter[str]] = defaultdict(Counter)
        self._feature_totals: Counter[str] = Counter()
        self._vocabulary: set[str] = set()
        self._exemplars: list[tuple[str, str]] = []

    def fit(self, examples: Iterable[TrainingExample]) -> None:
        label_counts: Counter[str] = Counter()
        feature_counts: dict[str, Counter[str]] = defaultdict(Counter)
        feature_totals: Counter[str] = Counter()
        vocabulary: set[str] = set()
        exemplars: list[tuple[str, str]] = []

        for example in examples:
            if not example.approved:
                continue
            features = self._features(example.text)
            label_counts[example.label] += 1
            feature_counts[example.label].update(features)
            feature_totals[example.label] += sum(features.values())
            vocabulary.update(features)
            exemplars.append((example.label, normalize_text(example.text)))

        if not label_counts:
            raise ValueError("Se necesita al menos un ejemplo aprobado")
        if not self.ABSTAIN_LABELS.intersection(label_counts):
            raise ValueError("Se necesita al menos una etiqueta de abstencion aprobada")
        self._label_counts = label_counts
        self._feature_counts = feature_counts
        self._feature_totals = feature_totals
        self._vocabulary = vocabulary
        self._exemplars = exemplars

    def predict(self, text: str) -> IntentPrediction:
        if not self._label_counts or not normalize_text(text):
            return IntentPrediction(None, 0.0, 0.0, 0.0, {})

        features = self._features(text)
        total_feature_count = sum(features.values())
        known_feature_count = sum(
            count for feature, count in features.items() if feature in self._vocabulary
        )
        feature_coverage = known_feature_count / max(1, total_feature_count)
        labels = len(self._label_counts)
        total_examples = sum(self._label_counts.values())
        vocabulary_size = max(1, len(self._vocabulary))
        log_scores: dict[str, float] = {}

        for label, label_count in self._label_counts.items():
            score = math.log((label_count + self.alpha) / (total_examples + self.alpha * labels))
            denominator = self._feature_totals[label] + self.alpha * vocabulary_size
            counts = self._feature_counts[label]
            for feature, occurrences in features.items():
                probability = (counts[feature] + self.alpha) / denominator
                score += occurrences * math.log(probability)
            log_scores[label] = score

        maximum = max(log_scores.values())
        exponentials = {label: math.exp(score - maximum) for label, score in log_scores.items()}
        normalizer = sum(exponentials.values())
        scores = {label: value / normalizer for label, value in exponentials.items()}
        winner = max(scores, key=scores.get)
        similarities: dict[str, float] = defaultdict(float)
        for label, exemplar in self._exemplars:
            similarities[label] = max(
                similarities[label],
                _weighted_jaccard(features, self._features(exemplar)),
            )
        winner_similarity = similarities[winner]
        abstain_similarity = max(
            (similarities[label] for label in self.ABSTAIN_LABELS),
            default=0.0,
        )
        abstention_veto = (
            abstain_similarity >= self.minimum_example_similarity
            and abstain_similarity >= winner_similarity
        )
        label = (
            winner
            if scores[winner] >= self.threshold
            and feature_coverage >= self.minimum_feature_coverage
            and winner_similarity >= self.minimum_example_similarity
            and winner not in self.ABSTAIN_LABELS
            and not abstention_veto
            else None
        )
        return IntentPrediction(
            label,
            scores[winner],
            feature_coverage,
            winner_similarity,
            scores,
        )

    def save(self, path: Path) -> str:
        if not self._label_counts:
            raise ValueError("No se puede guardar un clasificador sin entrenar")
        path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        payload = {
            "version": 4,
            "ngram_min": self.ngram_min,
            "ngram_max": self.ngram_max,
            "alpha": self.alpha,
            "threshold": self.threshold,
            "minimum_feature_coverage": self.minimum_feature_coverage,
            "minimum_example_similarity": self.minimum_example_similarity,
            "label_counts": dict(self._label_counts),
            "feature_counts": {label: dict(counts) for label, counts in self._feature_counts.items()},
            "feature_totals": dict(self._feature_totals),
            "vocabulary": sorted(self._vocabulary),
            "exemplars": [
                {"label": label, "text": text}
                for label, text in sorted(set(self._exemplars))
            ],
        }
        encoded = (json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")
        temporary = path.parent / f".{path.name}.tmp-{os.getpid()}-{uuid4().hex}"
        descriptor = os.open(temporary, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            os.link(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            if temporary.exists():
                temporary.unlink()
        return hashlib.sha256(encoded).hexdigest()

    @classmethod
    def load(cls, path: Path) -> "IntentClassifier":
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as error:
            raise ValueError(f"Artefacto de clasificador invalido: {error}") from error
        expected = {
            "version",
            "ngram_min",
            "ngram_max",
            "alpha",
            "threshold",
            "minimum_feature_coverage",
            "minimum_example_similarity",
            "label_counts",
            "feature_counts",
            "feature_totals",
            "vocabulary",
            "exemplars",
        }
        if not isinstance(payload, dict) or set(payload) != expected:
            raise ValueError("Esquema de clasificador invalido")
        if payload.get("version") != 4:
            raise ValueError("Version de clasificador no compatible")
        for field in ("ngram_min", "ngram_max"):
            if type(payload[field]) is not int:
                raise ValueError(f"{field} debe ser entero")
        for field in (
            "alpha",
            "threshold",
            "minimum_feature_coverage",
            "minimum_example_similarity",
        ):
            if type(payload[field]) not in {int, float}:
                raise ValueError(f"{field} debe ser numerico")
        label_counts = _positive_int_mapping(payload["label_counts"], "label_counts")
        feature_totals = _positive_int_mapping(
            payload["feature_totals"], "feature_totals", allow_zero=True
        )
        raw_feature_counts = payload["feature_counts"]
        if not isinstance(raw_feature_counts, dict) or set(raw_feature_counts) != set(label_counts):
            raise ValueError("feature_counts no coincide con las etiquetas")
        feature_counts = {
            label: _positive_int_mapping(counts, f"feature_counts.{label}", allow_zero=True)
            for label, counts in raw_feature_counts.items()
        }
        if set(feature_totals) != set(label_counts):
            raise ValueError("feature_totals no coincide con las etiquetas")
        vocabulary = payload["vocabulary"]
        if not isinstance(vocabulary, list) or not all(isinstance(item, str) for item in vocabulary):
            raise ValueError("vocabulary debe ser una lista de texto")
        raw_exemplars = payload["exemplars"]
        if not isinstance(raw_exemplars, list) or not raw_exemplars:
            raise ValueError("exemplars debe ser una lista no vacia")
        exemplars: list[tuple[str, str]] = []
        for item in raw_exemplars:
            if (
                not isinstance(item, dict)
                or set(item) != {"label", "text"}
                or not isinstance(item["label"], str)
                or item["label"] not in label_counts
                or not isinstance(item["text"], str)
                or not item["text"]
                or normalize_text(item["text"]) != item["text"]
            ):
                raise ValueError("exemplars contiene una entrada invalida")
            exemplars.append((item["label"], item["text"]))
        classifier = cls(
            ngram_min=payload["ngram_min"],
            ngram_max=payload["ngram_max"],
            alpha=float(payload["alpha"]),
            threshold=float(payload["threshold"]),
            minimum_feature_coverage=float(payload["minimum_feature_coverage"]),
            minimum_example_similarity=float(payload["minimum_example_similarity"]),
        )
        if not cls.ABSTAIN_LABELS.intersection(label_counts):
            raise ValueError("El artefacto no contiene una etiqueta de abstencion")
        classifier._label_counts.update(label_counts)
        for label, counts in feature_counts.items():
            classifier._feature_counts[label].update(counts)
        classifier._feature_totals.update(feature_totals)
        classifier._vocabulary.update(vocabulary)
        classifier._exemplars.extend(exemplars)
        return classifier

    def _features(self, text: str) -> Counter[str]:
        normalized = f" {normalize_text(text)} "
        features: Counter[str] = Counter()
        for size in range(self.ngram_min, self.ngram_max + 1):
            features.update(normalized[index : index + size] for index in range(len(normalized) - size + 1))
        return features


def _positive_int_mapping(
    value: object, name: str, *, allow_zero: bool = False
) -> dict[str, int]:
    if not isinstance(value, dict) or not value:
        raise ValueError(f"{name} debe ser un objeto no vacio")
    result: dict[str, int] = {}
    minimum = 0 if allow_zero else 1
    for key, count in value.items():
        if not isinstance(key, str) or type(count) is not int or count < minimum:
            raise ValueError(f"{name} contiene una cuenta invalida")
        result[key] = count
    return result


def _weighted_jaccard(left: Counter[str], right: Counter[str]) -> float:
    features = left.keys() | right.keys()
    union = sum(max(left[feature], right[feature]) for feature in features)
    if union == 0:
        return 0.0
    intersection = sum(min(left[feature], right[feature]) for feature in features)
    return intersection / union
