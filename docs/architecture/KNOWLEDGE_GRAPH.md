# ReadSphere AI — Book Knowledge Graph Design

> **Status:** Planned (Target Implementation: Week 9 / Milestone 8)  
> **Primary Store:** Neo4j (derived from authoritative PostgreSQL records)

---

## 1. Objectives

Represent structured knowledge inside and across books so readers and researchers can:
- Discover concepts, prerequisite topics, and cross-book explanations.
- Trace every graph node and edge back to exact book, edition, chapter, and passage provenance.
- Separate authoritative taxonomy edges, human-reviewed edges, and AI-suggested candidate edges.

---

## 2. Node Schema (Planned)

Every node carries a stable `id` matching or mapping deterministically to PostgreSQL UUIDs:
- `Book` (`id`, `title`, `language`, `visibility`)
- `Edition` (`id`, `book_id`, `isbn`, `publication_year`)
- `Author` (`id`, `name`)
- `Chapter` (`id`, `edition_id`, `chapter_number`, `title`)
- `Section` (`id`, `chapter_id`, `heading`)
- `Subject` (`id`, `name`, `taxonomy_source`)
- `Concept` (`id`, `canonical_name`, `aliases`, `description`)
- `LearningResource` (`id`, `resource_type`, `edition_id`)
- `Reader` (`id` — private projection for user-scoped queries only; never exposed publicly)

---

## 3. Relationship Schema & Provenance

Initial edge types:
- `(Book)-[:HAS_EDITION]->(Edition)`
- `(Book)-[:WRITTEN_BY]->(Author)`
- `(Book)-[:CONTAINS_CHAPTER]->(Chapter)`
- `(Chapter)-[:CONTAINS_SECTION]->(Section)`
- `(Chapter)-[:COVERS]->(Concept)`
- `(Concept)-[:RELATED_TO]->(Concept)`
- `(Concept)-[:PREREQUISITE_OF]->(Concept)`
- `(Book)-[:BELONGS_TO]->(Subject)`
- `(Reader)-[:EXPLORED]->(Concept)`
- `(Reader)-[:READ]->(Book)`

### Mandatory Edge Provenance Properties
Every extracted relationship (especially `COVERS`, `RELATED_TO`, `PREREQUISITE_OF`) must record:
- `source_edition_id` / `source_chunk_id`
- `extraction_method` (`manual_taxonomy`, `spacy_ner`, `llm_candidate`, etc.)
- `model_version`
- `confidence` (only when calibrated/meaningful; `null` for deterministic structural edges)
- `validation_status` (`authoritative`, `human_reviewed`, `ai_suggested`, `rejected`)
- `created_at`

**Policy:** AI-suggested `PREREQUISITE_OF` or `RELATED_TO` edges are never automatically promoted to authoritative curriculum facts without explicit review or documented validation policy.

---

## 4. Access Control & Rebuildability

- Graph queries exposed to users must filter book/chapter/passage results through the user's book authorization scope.
- Reader-specific `EXPLORED` / `READ` projections remain strictly scoped to the owning user.
- Because Neo4j is a derived store, a synchronization/rebuild pipeline will reconstruct the graph idempotently from PostgreSQL entities and `book_chunks`.
