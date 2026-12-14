"""Local retrieval over a caller-authorized document set. No shared index or remote model."""

from __future__ import annotations

import importlib
import math
import os
import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from typing import Any

# Map common research vocabulary into the same dimensions even in a one-note study.
# The co-occurrence and optional LSA dimensions below are learned from this query's corpus.
_CONCEPTS = """
reproducibility reproducible replication replicability replicate reproduce repeating repeatable repeated repeat rerun
evaluation evaluate evaluating assessment assess validation validate testing test benchmark benchmarking
accuracy accurate correctness precision
sample samples sampling cohort population participants respondents subjects
dataset datasets corpus corpora data
bias biased biases skew skewed imbalance imbalanced unbalanced
memory ram vram
cost costs budget spending expense expenses expenditure pricing
latency delay duration speed runtime timing
failure failures failed fail failing unsuccessful error errors breakdown crash crashed
mitigate mitigation prevent prevention avoid avoiding reduce reducing
training train trained fitting fit
holdout withheld heldout unseen
leakage leaks leak contamination contaminated
uncertainty uncertain variability variation variance
hypothesis hypotheses conjecture prediction
method methods methodology protocol procedure approach technique
findings finding result results outcome outcomes
citation citations bibliography references reference
publication publish publishing submission
paper manuscript article
reviewers reviewer referees referee
limitation limitations weaknesses weakness drawbacks
statistical statistics stats
performance effectiveness efficacy
significance significant
privacy confidentiality confidential
deletion delete erase removal remove
duplicate duplicates duplication duplicated deduplicate deduplication
missing absent incomplete
randomness seed seeds random randomization
reliability robustness robust reliable stability stable
threshold cutoff cutoffs thresholds
improve improved improvement increase increased higher gains
worse decrease decreased lower dropped decline
"""
_ALIASES = {v: line.split()[0] for line in _CONCEPTS.splitlines() for v in line.split()}
_STOP = frozenset(
    [
        "a",
        "an",
        "the",
        "by",
        "is",
        "are",
        "be",
        "been",
        "to",
        "of",
        "on",
        "and",
        "for",
        "it",
        "in",
        "with",
        "as",
        "how",
        "what",
        "which",
        "why",
        "that",
        "we",
        "our",
        "does",
        "did",
        "from",
        "about",
        "or",
        "was",
        "were",
        "this",
        "these",
        "at",
        "than",
        "has",
        "do",
        "into",
    ]
)
Row = dict[str, Any]


def terms(text: str) -> list[str]:
    text = re.sub(r"\bheld[- ]out\b", "holdout", text.casefold())
    return [_ALIASES.get(t, t) for t in re.findall(r"\w+", text) if t not in _STOP]


def _cosine(left: dict[str, float], right: dict[str, float]) -> float:
    norm = math.sqrt(sum(x * x for x in left.values()) * sum(x * x for x in right.values()))
    return sum(x * right.get(t, 0.0) for t, x in left.items()) / norm if norm else 0.0


def _lsa(documents: list[list[str]], query: list[str]) -> list[float] | None:
    """Optional scikit-learn LSA. Use only when explicitly enabled in the app's environment."""
    if os.environ.get("ARF_MEMORY_LSA") != "1" or len(documents) < 4 or len(documents) > 5000:
        return None
    try:
        TruncatedSVD = importlib.import_module("sklearn.decomposition").TruncatedSVD
        TfidfVectorizer = importlib.import_module("sklearn.feature_extraction.text").TfidfVectorizer
        cosine_similarity = importlib.import_module("sklearn.metrics.pairwise").cosine_similarity

        transform = TfidfVectorizer(token_pattern=r"(?u)\b\w+\b", max_features=12000)
        matrix = transform.fit_transform([" ".join(tokens) for tokens in documents])
        dimensions = min(64, len(documents) // 2, matrix.shape[1] - 1)
        if dimensions < 2:
            return None
        model = TruncatedSVD(n_components=dimensions, random_state=0)
        embedding = model.fit_transform(matrix)
        vector = model.transform(transform.transform([" ".join(query)]))
        return [float(value) for value in cosine_similarity(vector, embedding)[0]]
    except (ImportError, ValueError, RuntimeError, OSError):
        return None


def rank(rows: list[Row], query: str, lexical: list[Row]) -> tuple[list[Row], str]:
    """Hybrid retrieval. TF-IDF concepts plus distributional vectors and reciprocal text rank."""
    engine = "Local concepts + context"
    if not query.strip():
        return rows, engine
    tokens = terms(query)
    docs = [
        terms(
            " ".join(
                [
                    n["text"],
                    n["topic"],
                    *n.get("tags", []),
                    n.get("claim", ""),
                    n.get("value", ""),
                    n["evidence"],
                    n["category"],
                ]
            )
        )[:500]
        for n in rows
    ]
    frequency: Counter[str] = Counter()
    for doc in docs:
        frequency.update(set(doc))

    def weighted(words: Iterable[str]) -> dict[str, float]:
        return {
            word: (1 + math.log(count)) * (1 + math.log((len(docs) + 1) / (frequency[word] + 1)))
            for word, count in Counter(words).items()
        }

    # Each term is embedded by its nearby context words. Only expand queries via direct neighbors.
    target = weighted(tokens)
    neighborhoods: dict[str, Counter[str]] = defaultdict(Counter)
    for doc in docs:
        for pos, word in enumerate(doc):
            if word in target:
                neighbors = set(doc[max(0, pos - 5) : pos + 6]).difference(target)
                neighborhoods[word].update(neighbors)
    context = weighted(t for group in neighborhoods.values() for t, _ in group.most_common(16))
    latent = _lsa(docs, tokens)
    if latent is not None:
        engine += " + LSA"
    lexical_ranks = {id(n): i for i, n in enumerate(lexical)}
    matches = []
    for i, (note, doc) in enumerate(zip(rows, docs, strict=True)):
        vector = weighted(doc)
        concept = _cosine(target, vector)
        nearby = _cosine(context, vector) if len(context.keys() & vector.keys()) >= 2 else 0.0
        text = 1 / (1 + lexical_ranks[id(note)] / 5) if id(note) in lexical_ranks else 0.0
        learned = max(0.0, latent[i]) if latent is not None else 0.0
        if not (text or concept or nearby >= 0.32 or learned >= 0.72):
            continue
        score = 0.55 * concept + 0.24 * text + 0.12 * nearby + 0.09 * learned
        signals = [
            key
            for key, active in (
                ("word match", text),
                ("concept", concept),
                ("context", nearby),
                ("LSA", learned >= 0.4),
            )
            if active
        ]
        matches.append({**note, "match": {"score": round(score, 5), "signals": signals}})
    return sorted(matches, key=lambda n: -n["match"]["score"]), engine
