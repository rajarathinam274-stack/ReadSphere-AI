"""Versioned, work-split evaluation dataset for M4 NLP classification & concept extraction.

NOTE: This is a curated project-owned benchmark corpus (`m4-domain-benchmark-v1`)
created specifically to measure TF-IDF baseline classifiers and concept extractors
without external copyrighted books and with strict work-level train/test isolation.
"""

from __future__ import annotations

from dataclasses import dataclass

DATASET_VERSION = "m4-domain-benchmark-v1"


@dataclass(frozen=True)
class ClassificationSample:
    sample_id: str
    work_id: str
    category_slug: str
    text: str


@dataclass(frozen=True)
class ConceptGoldSample:
    sample_id: str
    work_id: str
    category_slug: str
    text: str
    gold_concept_slugs: tuple[str, ...]


# 64 multi-sentence textbook passages across 32 distinct works (4 works per category)
CLASSIFICATION_SAMPLES: tuple[ClassificationSample, ...] = (
    # computer-science-ai
    ClassificationSample(
        "cs-1a",
        "work-cs-1",
        "computer-science-ai",
        (
            "Modern information retrieval systems combine inverted lexical indexes with BM25 term "
            "weighting to rank relevant passages for natural language queries quickly."
        ),
    ),
    ClassificationSample(
        "cs-1b",
        "work-cs-1",
        "computer-science-ai",
        (
            "Dense vector embeddings map semantic search passages into continuous metric spaces "
            "where cosine retrieval finds conceptually related documents."
        ),
    ),
    ClassificationSample(
        "cs-2a",
        "work-cs-2",
        "computer-science-ai",
        (
            "Retrieval-augmented generation grounds machine learning language models on retrieved "
            "passages so every generated answer includes verifiable evidence citations."
        ),
    ),
    ClassificationSample(
        "cs-2b",
        "work-cs-2",
        "computer-science-ai",
        (
            "Cross-encoder reranking scores query and document pairs jointly to refine top-k "
            "information retrieval candidates before answer synthesis."
        ),
    ),
    ClassificationSample(
        "cs-3a",
        "work-cs-3",
        "computer-science-ai",
        (
            "Knowledge graphs represent concepts and entities with typed semantic relationships, "
            "improving retrieval and concept discovery across textbook corpora."
        ),
    ),
    ClassificationSample(
        "cs-3b",
        "work-cs-3",
        "computer-science-ai",
        (
            "Supervised machine learning baselines pair TF-IDF document representations with "
            "logistic regression or support vector machines for topic classification."
        ),
    ),
    ClassificationSample(
        "cs-4a",
        "work-cs-4",
        "computer-science-ai",
        (
            "Natural language processing pipelines normalize tokens, extract noun-phrase concepts, "
            "and evaluate classification F1 scores on held-out document splits."
        ),
    ),
    ClassificationSample(
        "cs-4b",
        "work-cs-4",
        "computer-science-ai",
        (
            "Neural language models require retrieval grounding and prompt isolation when "
            "answering questions over large unstructured digital libraries."
        ),
    ),
    # systems-networking
    ClassificationSample(
        "sys-1a",
        "work-sys-1",
        "systems-networking",
        (
            "Distributed consensus protocols such as Raft elect a single leader and replicate "
            "append-only write-ahead logs across fault-tolerant storage nodes."
        ),
    ),
    ClassificationSample(
        "sys-1b",
        "work-sys-1",
        "systems-networking",
        (
            "Quorum replication prevents split-brain writes when network partitions divide "
            "distributed database replicas across availability zones."
        ),
    ),
    ClassificationSample(
        "sys-2a",
        "work-sys-2",
        "systems-networking",
        (
            "Relational database engines rely on balanced B-tree indexes, buffer pools, and "
            "write-ahead logging to achieve durable low-latency reads and commits."
        ),
    ),
    ClassificationSample(
        "sys-2b",
        "work-sys-2",
        "systems-networking",
        (
            "Multi-version concurrency control provides snapshot isolation and strict "
            "serializability guarantees for concurrent distributed transactions."
        ),
    ),
    ClassificationSample(
        "sys-3a",
        "work-sys-3",
        "systems-networking",
        (
            "Operating system kernels manage virtual memory page tables, context switches, and "
            "concurrent process scheduling across hardware cores."
        ),
    ),
    ClassificationSample(
        "sys-3b",
        "work-sys-3",
        "systems-networking",
        (
            "TCP congestion control regulates packet transmission rates across network routers "
            "using round-trip latency and acknowledgment windows."
        ),
    ),
    ClassificationSample(
        "sys-4a",
        "work-sys-4",
        "systems-networking",
        (
            "Fault-tolerant distributed systems monitor node heartbeats, enforce lease timeouts, "
            "and recover consistent replicated state from checkpoints."
        ),
    ),
    ClassificationSample(
        "sys-4b",
        "work-sys-4",
        "systems-networking",
        (
            "Storage engines balance sequential write-ahead log throughput against compaction "
            "overhead and concurrent database lock contention."
        ),
    ),
    # mathematics-statistics
    ClassificationSample(
        "math-1a",
        "work-math-1",
        "mathematics-statistics",
        (
            "Linear algebra studies vector spaces, matrix transformations, eigenvalues, and "
            "orthogonal decompositions across finite-dimensional spaces."
        ),
    ),
    ClassificationSample(
        "math-1b",
        "work-math-1",
        "mathematics-statistics",
        (
            "Singular value decomposition factorizes arbitrary real matrices into orthogonal bases "
            "and diagonal singular values for dimensionality reduction."
        ),
    ),
    ClassificationSample(
        "math-2a",
        "work-math-2",
        "mathematics-statistics",
        (
            "Bayesian statistical inference updates prior probability distributions using observed "
            "sample likelihoods and posterior normalization."
        ),
    ),
    ClassificationSample(
        "math-2b",
        "work-math-2",
        "mathematics-statistics",
        (
            "Classical hypothesis testing evaluates p-values, confidence intervals, and estimator "
            "variance under formal probability sampling models."
        ),
    ),
    ClassificationSample(
        "math-3a",
        "work-math-3",
        "mathematics-statistics",
        (
            "Convex optimization minimizes differentiable objective functions over linear "
            "constraints using gradient descent and duality theorems."
        ),
    ),
    ClassificationSample(
        "math-3b",
        "work-math-3",
        "mathematics-statistics",
        (
            "Stochastic probability theory characterizes Markov chains, expectation bounds, and "
            "stationary matrix eigenvectors."
        ),
    ),
    ClassificationSample(
        "math-4a",
        "work-math-4",
        "mathematics-statistics",
        (
            "Statistical estimators balance bias and variance when inferring population parameters "
            "from finite noisy probability samples."
        ),
    ),
    ClassificationSample(
        "math-4b",
        "work-math-4",
        "mathematics-statistics",
        (
            "Matrix inner products, vector norms, and spectral projections form the mathematical "
            "backbone of quantitative statistics and optimization."
        ),
    ),
    # physics-engineering
    ClassificationSample(
        "phy-1a",
        "work-phy-1",
        "physics-engineering",
        (
            "Classical thermodynamics governs heat transfer, work, internal energy conservation, "
            "and entropy growth in macroscopic physical systems."
        ),
    ),
    ClassificationSample(
        "phy-1b",
        "work-phy-1",
        "physics-engineering",
        (
            "Carnot heat engines establish maximum thermodynamic thermal efficiency between "
            "high-temperature and low-temperature reservoirs."
        ),
    ),
    ClassificationSample(
        "phy-2a",
        "work-phy-2",
        "physics-engineering",
        (
            "Maxwell equations unify electric and magnetic fields, describing how oscillating "
            "charges radiate propagating electromagnetic waves."
        ),
    ),
    ClassificationSample(
        "phy-2b",
        "work-phy-2",
        "physics-engineering",
        (
            "Faraday electromagnetic induction converts changing magnetic flux into electrical "
            "voltage across engineered transformer coils."
        ),
    ),
    ClassificationSample(
        "phy-3a",
        "work-phy-3",
        "physics-engineering",
        (
            "Control engineering uses proportional-integral-derivative feedback loops to stabilize "
            "mechanical actuators and reject physical disturbances."
        ),
    ),
    ClassificationSample(
        "phy-3b",
        "work-phy-3",
        "physics-engineering",
        (
            "Lagrangian mechanics derives equations of motion for rigid engineering structures "
            "from kinetic and potential energy functionals."
        ),
    ),
    ClassificationSample(
        "phy-4a",
        "work-phy-4",
        "physics-engineering",
        (
            "Thermal physics and electromagnetism rely on differential conservation laws to model "
            "energy flux, heat conduction, and field propagation."
        ),
    ),
    ClassificationSample(
        "phy-4b",
        "work-phy-4",
        "physics-engineering",
        (
            "Mechanical engineering systems analyze torque, harmonic oscillations, damping ratios, "
            "and thermodynamic cycle efficiency."
        ),
    ),
    # biology-life-sciences
    ClassificationSample(
        "bio-1a",
        "work-bio-1",
        "biology-life-sciences",
        (
            "Cellular respiration generates ATP energy through oxidative phosphorylation inside "
            "eukaryotic mitochondria and metabolic enzyme pathways."
        ),
    ),
    ClassificationSample(
        "bio-1b",
        "work-bio-1",
        "biology-life-sciences",
        (
            "Biochemical enzyme catalysts lower reaction activation barriers within living cells "
            "while regulating homeostatic metabolism."
        ),
    ),
    ClassificationSample(
        "bio-2a",
        "work-bio-2",
        "biology-life-sciences",
        (
            "Molecular genetics describes DNA replication, RNA transcription, and protein "
            "synthesis across cellular ribosomes."
        ),
    ),
    ClassificationSample(
        "bio-2b",
        "work-bio-2",
        "biology-life-sciences",
        (
            "Evolutionary biology explains how natural selection shifts genetic allele frequencies "
            "and adapts organism populations."
        ),
    ),
    ClassificationSample(
        "bio-3a",
        "work-bio-3",
        "biology-life-sciences",
        (
            "Neuroscience investigates synaptic plasticity, neurotransmitter signaling, and neural "
            "circuits in biological brains."
        ),
    ),
    ClassificationSample(
        "bio-3b",
        "work-bio-3",
        "biology-life-sciences",
        (
            "Action potentials propagate electrical signals along myelinated neuron axons via "
            "voltage-gated cellular ion channels."
        ),
    ),
    ClassificationSample(
        "bio-4a",
        "work-bio-4",
        "biology-life-sciences",
        (
            "Organism physiology integrates cellular metabolism, genetic regulation, and "
            "ecological adaptation across biological species."
        ),
    ),
    ClassificationSample(
        "bio-4b",
        "work-bio-4",
        "biology-life-sciences",
        (
            "Molecular cellular biology links gene expression and enzymatic pathways to organismal "
            "development and tissue function."
        ),
    ),
    # history-humanities
    ClassificationSample(
        "his-1a",
        "work-his-1",
        "history-humanities",
        (
            "Archival historiography critically evaluates primary manuscripts, diplomatic "
            "treaties, and civic census records across historical periods."
        ),
    ),
    ClassificationSample(
        "his-1b",
        "work-his-1",
        "history-humanities",
        (
            "Early modern maritime empires reshaped global trade, urban institutions, and cultural "
            "exchange across continents."
        ),
    ),
    ClassificationSample(
        "his-2a",
        "work-his-2",
        "history-humanities",
        (
            "Enlightenment political philosophy examined social contract legitimacy, civic rights, "
            "and constitutional governance."
        ),
    ),
    ClassificationSample(
        "his-2b",
        "work-his-2",
        "history-humanities",
        (
            "Historical constitutional charters balanced parliamentary deliberation with civic "
            "jurisprudence and moral philosophy."
        ),
    ),
    ClassificationSample(
        "his-3a",
        "work-his-3",
        "history-humanities",
        (
            "Movable-type printing accelerated vernacular literacy, historical chronicles, and "
            "scholarly humanist debate in early cities."
        ),
    ),
    ClassificationSample(
        "his-3b",
        "work-his-3",
        "history-humanities",
        (
            "Moral philosophy contrasts deontological civic duty with historical traditions of "
            "virtue ethics and public justice."
        ),
    ),
    ClassificationSample(
        "his-4a",
        "work-his-4",
        "history-humanities",
        (
            "Comparative historiography traces how civic institutions, philosophical texts, and "
            "cultural archives preserve human memory."
        ),
    ),
    ClassificationSample(
        "his-4b",
        "work-his-4",
        "history-humanities",
        (
            "Humanities scholarship interprets primary historical sources within their political, "
            "ethical, and institutional context."
        ),
    ),
    # economics-finance
    ClassificationSample(
        "eco-1a",
        "work-eco-1",
        "economics-finance",
        (
            "Microeconomics analyzes supply and demand market equilibrium, consumer utility, and "
            "competitive pricing behavior."
        ),
    ),
    ClassificationSample(
        "eco-1b",
        "work-eco-1",
        "economics-finance",
        (
            "Price elasticity quantifies how consumer market demand responds to marginal price "
            "changes and household budget constraints."
        ),
    ),
    ClassificationSample(
        "eco-2a",
        "work-eco-2",
        "economics-finance",
        (
            "Central bank monetary policy adjusts nominal interest rates to stabilize "
            "macroeconomic inflation and aggregate employment."
        ),
    ),
    ClassificationSample(
        "eco-2b",
        "work-eco-2",
        "economics-finance",
        (
            "Sovereign bond yields, fiscal deficits, and capital investment shape long-run "
            "macroeconomic output and financial markets."
        ),
    ),
    ClassificationSample(
        "eco-3a",
        "work-eco-3",
        "economics-finance",
        (
            "Asymmetric information in financial credit markets produces adverse selection and "
            "moral hazard between lenders and borrowers."
        ),
    ),
    ClassificationSample(
        "eco-3b",
        "work-eco-3",
        "economics-finance",
        (
            "Financial portfolio theory diversifies asset risk across equity markets using asset "
            "return covariance and pricing models."
        ),
    ),
    ClassificationSample(
        "eco-4a",
        "work-eco-4",
        "economics-finance",
        (
            "Macroeconomic policy balances monetary inflation targets against fiscal market "
            "incentives and financial stability."
        ),
    ),
    ClassificationSample(
        "eco-4b",
        "work-eco-4",
        "economics-finance",
        (
            "Market equilibrium and financial contract incentives govern resource allocation "
            "across competitive economic institutions."
        ),
    ),
    # education-learning-science
    ClassificationSample(
        "edu-1a",
        "work-edu-1",
        "education-learning-science",
        (
            "Spaced repetition schedules learner memory review intervals to strengthen durable "
            "long-term knowledge retention."
        ),
    ),
    ClassificationSample(
        "edu-1b",
        "work-edu-1",
        "education-learning-science",
        (
            "Active recall and retrieval practice outperform passive rereading on delayed student "
            "comprehension assessments."
        ),
    ),
    ClassificationSample(
        "edu-2a",
        "work-edu-2",
        "education-learning-science",
        (
            "Cognitive load theory distinguishes intrinsic instructional complexity from "
            "extraneous working-memory burden in pedagogy."
        ),
    ),
    ClassificationSample(
        "edu-2b",
        "work-edu-2",
        "education-learning-science",
        (
            "Worked instructional examples scaffold novice problem solving before independent "
            "learner mastery testing."
        ),
    ),
    ClassificationSample(
        "edu-3a",
        "work-edu-3",
        "education-learning-science",
        (
            "Formative assessment provides diagnostic learning feedback to personalize student "
            "study paths and concept revision."
        ),
    ),
    ClassificationSample(
        "edu-3b",
        "work-edu-3",
        "education-learning-science",
        (
            "Metacognitive calibration helps learners detect knowledge gaps and regulate effective "
            "educational study habits."
        ),
    ),
    ClassificationSample(
        "edu-4a",
        "work-edu-4",
        "education-learning-science",
        (
            "Evidence-based pedagogy combines spaced practice, formative quizzes, and active "
            "retrieval to build lasting conceptual mastery."
        ),
    ),
    ClassificationSample(
        "edu-4b",
        "work-edu-4",
        "education-learning-science",
        (
            "Instructional design manages learner cognitive load while guiding students through "
            "structured revision and reflection."
        ),
    ),
)


CONCEPT_EVAL_SAMPLES: tuple[ConceptGoldSample, ...] = (
    ConceptGoldSample(
        "ce-1",
        "work-cs-1",
        "computer-science-ai",
        (
            "Hybrid search combines BM25 inverted indexes with dense vector embeddings "
            "stored in pgvector for high-recall information retrieval."
        ),
        ("information-retrieval", "vector-embedding", "bm25-ranking"),
    ),
    ConceptGoldSample(
        "ce-2",
        "work-cs-2",
        "computer-science-ai",
        (
            "Retrieval-augmented generation uses cross-encoder reranking and citation validation "
            "to keep grounded answers anchored to a knowledge graph."
        ),
        ("retrieval-augmented-generation", "cross-encoder-reranking", "knowledge-graph"),
    ),
    ConceptGoldSample(
        "ce-3",
        "work-sys-1",
        "systems-networking",
        (
            "Distributed consensus algorithms such as Raft rely on quorum replication and "
            "write-ahead logs to survive node failures."
        ),
        ("distributed-consensus", "quorum-replication", "write-ahead-log"),
    ),
    ConceptGoldSample(
        "ce-4",
        "work-sys-2",
        "systems-networking",
        (
            "Relational engines combine B-tree indexing with MVCC snapshot isolation to ensure "
            "transaction serializability."
        ),
        ("database-indexing", "mvcc", "serializability"),
    ),
    ConceptGoldSample(
        "ce-5",
        "work-math-1",
        "mathematics-statistics",
        (
            "Singular value decomposition and matrix factorization reveal orthogonal structure "
            "in linear algebra."
        ),
        ("linear-algebra", "singular-value-decomposition"),
    ),
    ConceptGoldSample(
        "ce-6",
        "work-math-2",
        "mathematics-statistics",
        (
            "Bayesian updating combines prior belief with likelihoods during statistical "
            "inference and hypothesis testing."
        ),
        ("statistical-inference", "bayesian-inference", "hypothesis-testing"),
    ),
    ConceptGoldSample(
        "ce-7",
        "work-phy-1",
        "physics-engineering",
        (
            "Classical thermodynamics bounds heat engine efficiency via entropy and thermal "
            "equilibrium."
        ),
        ("thermodynamics", "entropy"),
    ),
    ConceptGoldSample(
        "ce-8",
        "work-phy-2",
        "physics-engineering",
        (
            "Electromagnetism links Faraday induction and Maxwell equations across oscillating "
            "fields."
        ),
        ("electromagnetism", "maxwell-equations"),
    ),
    ConceptGoldSample(
        "ce-9",
        "work-bio-2",
        "biology-life-sciences",
        (
            "Natural selection acts on heritable traits encoded during DNA transcription and "
            "cellular respiration."
        ),
        ("natural-selection", "dna-transcription", "cellular-respiration"),
    ),
    ConceptGoldSample(
        "ce-10",
        "work-bio-3",
        "biology-life-sciences",
        (
            "Synaptic plasticity underlies memory formation through action potentials across "
            "neural circuits."
        ),
        ("synaptic-plasticity", "action-potential"),
    ),
    ConceptGoldSample(
        "ce-11",
        "work-his-2",
        "history-humanities",
        (
            "Enlightenment social contract theory shaped constitutional law and historiography."
        ),
        ("social-contract", "historiography"),
    ),
    ConceptGoldSample(
        "ce-12",
        "work-eco-1",
        "economics-finance",
        (
            "Market equilibrium depends on price elasticity while monetary policy manages "
            "inflation and asymmetric information."
        ),
        ("market-equilibrium", "price-elasticity", "monetary-policy", "asymmetric-information"),
    ),
    ConceptGoldSample(
        "ce-13",
        "work-edu-1",
        "education-learning-science",
        (
            "Spaced repetition and active recall lower forgetting rates when paired with "
            "formative assessment and cognitive load management."
        ),
        ("spaced-repetition", "active-recall", "formative-assessment", "cognitive-load"),
    ),
    ConceptGoldSample(
        "ce-14",
        "work-cs-3",
        "computer-science-ai",
        (
            "Machine learning baselines pair TF-IDF features with logistic regression or "
            "support vector machines."
        ),
        ("machine-learning", "tf-idf", "logistic-regression", "support-vector-machine"),
    ),
)
