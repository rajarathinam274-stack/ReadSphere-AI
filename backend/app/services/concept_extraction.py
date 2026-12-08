"""Concept extraction, alias normalization, and provenance tracking (M4)."""

from __future__ import annotations

import importlib.util
import re
from dataclasses import dataclass

from app.services.nlp_eval_dataset import CONCEPT_EVAL_SAMPLES, DATASET_VERSION

CONCEPT_EXTRACTOR_VERSION = "concept-hybrid-v1"


@dataclass(frozen=True)
class CuratedConceptSpec:
    slug: str
    canonical_name: str
    domain: str
    description: str
    aliases: tuple[str, ...]


@dataclass(frozen=True)
class ExtractedConcept:
    slug: str
    canonical_name: str
    domain: str
    description: str | None
    aliases: tuple[str, ...]
    surface_form: str
    source_span: str
    extraction_method: str
    confidence: float


@dataclass(frozen=True)
class ConceptEvalResult:
    model_name: str
    model_version: str
    dataset_version: str
    split_strategy: str
    config: dict
    metrics: dict


CURATED_CONCEPTS: tuple[CuratedConceptSpec, ...] = (
    CuratedConceptSpec(
        "information-retrieval",
        "Information Retrieval",
        "computer-science-ai",
        "Searching and ranking relevant documents or passages for an information need.",
        ("information retrieval", "passage retrieval", "hybrid retrieval", "hybrid search"),
    ),
    CuratedConceptSpec(
        "bm25-ranking",
        "BM25 Ranking",
        "computer-science-ai",
        "Probabilistic lexical scoring function over inverted indexes.",
        ("bm25", "bm25 ranking", "inverted index", "inverted indexes"),
    ),
    CuratedConceptSpec(
        "vector-embedding",
        "Vector Embedding",
        "computer-science-ai",
        "Dense numerical representation of text in semantic vector space.",
        (
            "vector embedding",
            "vector embeddings",
            "dense vector embeddings",
            "embeddings",
            "pgvector",
        ),
    ),
    CuratedConceptSpec(
        "retrieval-augmented-generation",
        "Retrieval-Augmented Generation",
        "computer-science-ai",
        "Grounding language model generation in retrieved source evidence.",
        ("retrieval-augmented generation", "retrieval augmented generation", "rag"),
    ),
    CuratedConceptSpec(
        "cross-encoder-reranking",
        "Cross-Encoder Reranking",
        "computer-science-ai",
        "Joint scoring of query-passage pairs to refine top-k retrieval candidates.",
        ("cross-encoder reranking", "cross-encoder", "reranking"),
    ),
    CuratedConceptSpec(
        "knowledge-graph",
        "Knowledge Graph",
        "computer-science-ai",
        "Graph representation of canonical entities, concepts, and typed relations.",
        ("knowledge graph", "knowledge graphs"),
    ),
    CuratedConceptSpec(
        "machine-learning",
        "Machine Learning",
        "computer-science-ai",
        "Statistical algorithms that learn patterns and predictions from data.",
        ("machine learning", "supervised learning"),
    ),
    CuratedConceptSpec(
        "tf-idf",
        "TF-IDF",
        "computer-science-ai",
        "Term frequency-inverse document frequency lexical feature weighting.",
        ("tf-idf", "tfidf"),
    ),
    CuratedConceptSpec(
        "logistic-regression",
        "Logistic Regression",
        "computer-science-ai",
        "Linear probabilistic classifier trained via log-loss optimization.",
        ("logistic regression",),
    ),
    CuratedConceptSpec(
        "support-vector-machine",
        "Support Vector Machine",
        "computer-science-ai",
        "Maximum-margin hyperplane classifier such as LinearSVC.",
        ("support vector machine", "support vector machines", "linear svm", "linearsvc"),
    ),
    CuratedConceptSpec(
        "distributed-consensus",
        "Distributed Consensus",
        "systems-networking",
        "Agreement protocols (e.g., Raft, Paxos) across fault-prone network nodes.",
        ("distributed consensus", "raft", "paxos", "consensus protocols"),
    ),
    CuratedConceptSpec(
        "quorum-replication",
        "Quorum Replication",
        "systems-networking",
        "Intersecting read/write replica sets ensuring durable state agreement.",
        ("quorum replication", "quorum", "quorums"),
    ),
    CuratedConceptSpec(
        "write-ahead-log",
        "Write-Ahead Log",
        "systems-networking",
        "Append-only durability log persisted before applying storage mutations.",
        ("write-ahead log", "write-ahead logs", "wal"),
    ),
    CuratedConceptSpec(
        "database-indexing",
        "Database Indexing",
        "systems-networking",
        "Ordered data structures like B-trees accelerating lookup and range scans.",
        ("database indexing", "database indexes", "b-tree", "b-tree indexing"),
    ),
    CuratedConceptSpec(
        "mvcc",
        "Multi-Version Concurrency Control",
        "systems-networking",
        "Snapshot isolation allowing concurrent readers and writers without blocking.",
        ("mvcc", "snapshot isolation"),
    ),
    CuratedConceptSpec(
        "serializability",
        "Serializability",
        "systems-networking",
        "Transaction isolation guarantee equivalent to a sequential schedule.",
        ("serializability", "serializable isolation"),
    ),
    CuratedConceptSpec(
        "linear-algebra",
        "Linear Algebra",
        "mathematics-statistics",
        "Study of vectors, matrices, linear maps, and vector spaces.",
        ("linear algebra", "orthogonal bases", "eigenvalues"),
    ),
    CuratedConceptSpec(
        "singular-value-decomposition",
        "Singular Value Decomposition",
        "mathematics-statistics",
        "Matrix factorization into orthogonal singular vectors and singular values.",
        ("singular value decomposition", "svd"),
    ),
    CuratedConceptSpec(
        "statistical-inference",
        "Statistical Inference",
        "mathematics-statistics",
        "Drawing population conclusions and uncertainty estimates from sample data.",
        ("statistical inference",),
    ),
    CuratedConceptSpec(
        "bayesian-inference",
        "Bayesian Inference",
        "mathematics-statistics",
        "Updating prior probability beliefs with observed evidence likelihoods.",
        ("bayesian inference", "bayesian statistical inference", "prior probability"),
    ),
    CuratedConceptSpec(
        "hypothesis-testing",
        "Hypothesis Testing",
        "mathematics-statistics",
        "Formal statistical procedure evaluating null hypotheses against test statistics.",
        ("hypothesis testing", "p-values", "confidence intervals"),
    ),
    CuratedConceptSpec(
        "thermodynamics",
        "Thermodynamics",
        "physics-engineering",
        "Physics of heat, work, temperature, energy conservation, and entropy.",
        ("thermodynamics", "classical thermodynamics", "carnot"),
    ),
    CuratedConceptSpec(
        "entropy",
        "Entropy",
        "physics-engineering",
        "Measure of energy dispersal or microscopic state multiplicity in a system.",
        ("entropy",),
    ),
    CuratedConceptSpec(
        "electromagnetism",
        "Electromagnetism",
        "physics-engineering",
        "Interaction of electric charges, magnetic flux, and electromagnetic radiation.",
        ("electromagnetism", "electromagnetic waves", "faraday induction"),
    ),
    CuratedConceptSpec(
        "maxwell-equations",
        "Maxwell Equations",
        "physics-engineering",
        "Fundamental partial differential equations governing classical electromagnetism.",
        ("maxwell equations", "maxwell's equations"),
    ),
    CuratedConceptSpec(
        "natural-selection",
        "Natural Selection",
        "biology-life-sciences",
        "Differential survival and reproduction of organisms with heritable traits.",
        ("natural selection", "allele frequencies"),
    ),
    CuratedConceptSpec(
        "dna-transcription",
        "DNA Transcription",
        "biology-life-sciences",
        "Enzymatic synthesis of messenger RNA from a DNA template.",
        ("dna transcription", "messenger rna"),
    ),
    CuratedConceptSpec(
        "cellular-respiration",
        "Cellular Respiration",
        "biology-life-sciences",
        "Metabolic biochemical pathways generating ATP inside cells.",
        ("cellular respiration", "oxidative phosphorylation"),
    ),
    CuratedConceptSpec(
        "synaptic-plasticity",
        "Synaptic Plasticity",
        "biology-life-sciences",
        "Activity-dependent strengthening or weakening of neural synapses.",
        ("synaptic plasticity", "long-term potentiation"),
    ),
    CuratedConceptSpec(
        "action-potential",
        "Action Potential",
        "biology-life-sciences",
        "Rapid electrical depolarization impulse propagating along a neuron axon.",
        ("action potential", "action potentials"),
    ),
    CuratedConceptSpec(
        "social-contract",
        "Social Contract",
        "history-humanities",
        "Political philosophy examining consent and legitimacy of civic authority.",
        ("social contract", "social contract theory"),
    ),
    CuratedConceptSpec(
        "historiography",
        "Historiography",
        "history-humanities",
        "Critical methodology and study of historical sources and writing.",
        ("historiography", "archival historiography"),
    ),
    CuratedConceptSpec(
        "market-equilibrium",
        "Market Equilibrium",
        "economics-finance",
        "Price-quantity state where supply matches demand in a market.",
        ("market equilibrium", "supply and demand"),
    ),
    CuratedConceptSpec(
        "price-elasticity",
        "Price Elasticity",
        "economics-finance",
        "Sensitivity of quantity demanded or supplied to price changes.",
        ("price elasticity",),
    ),
    CuratedConceptSpec(
        "monetary-policy",
        "Monetary Policy",
        "economics-finance",
        "Central bank actions regulating money supply and interest rates.",
        ("monetary policy", "interest rates"),
    ),
    CuratedConceptSpec(
        "asymmetric-information",
        "Asymmetric Information",
        "economics-finance",
        "Market condition where one party holds superior private information.",
        ("asymmetric information", "adverse selection", "moral hazard"),
    ),
    CuratedConceptSpec(
        "spaced-repetition",
        "Spaced Repetition",
        "education-learning-science",
        "Scheduling memory review sessions over expanding time intervals.",
        ("spaced repetition",),
    ),
    CuratedConceptSpec(
        "active-recall",
        "Active Recall",
        "education-learning-science",
        "Testing memory retrieval actively rather than passive rereading.",
        ("active recall", "retrieval practice"),
    ),
    CuratedConceptSpec(
        "formative-assessment",
        "Formative Assessment",
        "education-learning-science",
        "Ongoing low-stakes diagnostic evaluation guiding learner feedback.",
        ("formative assessment",),
    ),
    CuratedConceptSpec(
        "cognitive-load",
        "Cognitive Load",
        "education-learning-science",
        "Working-memory demand imposed by instructional design and task complexity.",
        ("cognitive load", "cognitive load theory"),
    ),
)

CURATED_BY_SLUG = {spec.slug: spec for spec in CURATED_CONCEPTS}


def _slugify(value: str) -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    return cleaned[:150] or "concept"


def _snippet(text: str, start: int, end: int) -> str:
    left = max(0, start - 45)
    right = min(len(text), end + 65)
    part = text[left:right].replace("\n", " ").strip()
    if left > 0:
        part = f"...{part}"
    if right < len(text):
        part = f"{part}..."
    return part[:480]


def _extract_spacy_or_np_candidates(text: str) -> list[tuple[str, int, int, str]]:
    """Extract noun phrases using spaCy if available, else deterministic pattern baseline."""
    if importlib.util.find_spec("spacy") is not None:
        try:
            import spacy

            nlp = spacy.load("en_core_web_sm")
            doc = nlp(text[:15000])
            items: list[tuple[str, int, int, str]] = []
            for chunk in doc.noun_chunks:
                phrase = chunk.text.strip()
                if 2 <= len(phrase.split()) <= 4 and len(phrase) >= 6:
                    items.append((phrase, chunk.start_char, chunk.end_char, "spacy_noun_chunk"))
            if items:
                return items
        except Exception:
            pass

    # Deterministic linguistic multi-word noun-phrase baseline (capitalized / hyphenated terms)
    pattern = re.compile(
        r"\b([A-Z][a-zA-Z0-9-]{2,}(?:\s+(?:[A-Z][a-zA-Z0-9-]{2,}|[a-z]{3,})){1,2})\b"
    )
    stop_starts = {"The", "This", "That", "These", "Those", "When", "Where", "Chapter", "Section"}
    candidates: list[tuple[str, int, int, str]] = []
    for match in pattern.finditer(text):
        phrase = match.group(1).strip()
        first_word = phrase.split()[0]
        if first_word in stop_starts or len(phrase) < 7:
            continue
        candidates.append((phrase, match.start(), match.end(), "noun_phrase_baseline"))
    return candidates


def extract_concepts_from_text(
    text: str,
    *,
    include_noun_phrases: bool = True,
    max_np_candidates: int = 8,
) -> list[ExtractedConcept]:
    """Extract normalized canonical concepts + optional AI-suggested noun phrases."""
    if not text.strip():
        return []

    found: dict[str, ExtractedConcept] = {}

    # 1. Curated vocabulary + alias matching
    for spec in CURATED_CONCEPTS:
        sorted_aliases = sorted(spec.aliases, key=len, reverse=True)
        for alias in sorted_aliases:
            pattern = re.compile(rf"(?<!\w){re.escape(alias)}(?!\w)", re.IGNORECASE)
            matches = list(pattern.finditer(text))
            if not matches:
                continue
            first = matches[0]
            confidence = min(0.98, 0.84 + 0.04 * (len(matches) - 1))
            found[spec.slug] = ExtractedConcept(
                slug=spec.slug,
                canonical_name=spec.canonical_name,
                domain=spec.domain,
                description=spec.description,
                aliases=spec.aliases,
                surface_form=first.group(0),
                source_span=_snippet(text, first.start(), first.end()),
                extraction_method="curated_vocab",
                confidence=round(confidence, 4),
            )
            break

    # 2. Linguistic noun-phrase / spaCy fallback candidates (marked clearly lower-confidence)
    if include_noun_phrases:
        added_np = 0
        for phrase, start, end, method in _extract_spacy_or_np_candidates(text):
            slug = _slugify(phrase)
            if slug in found or slug in CURATED_BY_SLUG:
                continue
            found[slug] = ExtractedConcept(
                slug=slug,
                canonical_name=phrase[:180],
                domain="general-candidate",
                description=None,
                aliases=(phrase.lower(),),
                surface_form=phrase[:180],
                source_span=_snippet(text, start, end),
                extraction_method=method,
                confidence=0.55,
            )
            added_np += 1
            if added_np >= max_np_candidates:
                break

    return list(found.values())


def evaluate_concept_extraction() -> list[ConceptEvalResult]:
    """Evaluate curated vocabulary and hybrid extraction against annotated gold passages."""
    runs: list[ConceptEvalResult] = []
    for include_np, model_name in (
        (False, "curated_vocab_matcher"),
        (True, "hybrid_vocab_plus_np_baseline"),
    ):
        tp = 0
        fp = 0
        fn = 0
        per_sample_f1: list[float] = []

        for sample in CONCEPT_EVAL_SAMPLES:
            extracted = extract_concepts_from_text(sample.text, include_noun_phrases=include_np)
            pred_slugs = {item.slug for item in extracted}
            gold_slugs = set(sample.gold_concept_slugs)

            sample_tp = len(pred_slugs & gold_slugs)
            sample_fp = len(pred_slugs - gold_slugs)
            sample_fn = len(gold_slugs - pred_slugs)
            tp += sample_tp
            fp += sample_fp
            fn += sample_fn

            s_prec = sample_tp / len(pred_slugs) if pred_slugs else 0.0
            s_rec = sample_tp / len(gold_slugs) if gold_slugs else 0.0
            s_f1 = (2 * s_prec * s_rec / (s_prec + s_rec)) if (s_prec + s_rec) > 0 else 0.0
            per_sample_f1.append(s_f1)

        precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        micro_f1 = (
            (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
        )
        macro_f1 = sum(per_sample_f1) / len(per_sample_f1) if per_sample_f1 else 0.0

        runs.append(
            ConceptEvalResult(
                model_name=model_name,
                model_version=CONCEPT_EXTRACTOR_VERSION,
                dataset_version=DATASET_VERSION,
                split_strategy="curated_gold_annotated_passages(n=14)",
                config={
                    "include_noun_phrases": include_np,
                    "vocabulary_size": len(CURATED_CONCEPTS),
                },
                metrics={
                    "samples": len(CONCEPT_EVAL_SAMPLES),
                    "true_positives": tp,
                    "false_positives": fp,
                    "false_negatives": fn,
                    "micro_precision": round(precision, 4),
                    "micro_recall": round(recall, 4),
                    "micro_f1": round(micro_f1, 4),
                    "macro_f1": round(macro_f1, 4),
                },
            )
        )
    return runs
