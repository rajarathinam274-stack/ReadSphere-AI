# ReadSphere AI — System Architecture

> **Status:** Initial Baseline Architecture (Milestone 1 in progress)  
> **Pattern:** Modular Monolith + Asynchronous Worker + Derived AI Indexes

---

## 1. Architectural Philosophy

ReadSphere AI uses a **modular monolith** backend (`FastAPI`) paired with a React + TypeScript SPA frontend, an asynchronous worker (`Celery` + `Redis`) for long-running document and AI pipelines, and clearly separated authoritative vs. derived data stores:

1. **Authoritative Application Store (PostgreSQL):** Owns users, roles, preferences, books, editions, authors, `content_rights`, files, chunks, reading progress, bookmarks, notes, assessments, Personal Knowledge Twin state, learning paths, and audit logs.
2. **Vector Index (`pgvector` inside PostgreSQL):** Stores chunk embeddings along with `model_id`, `model_version`, `dimension`, `content_hash`, and `chunk_id`. No secondary vector database is used in v1.0.
3. **Derived Knowledge Graph (Neo4j):** Stores book/edition/chapter/concept/subject/reader relationships with stable IDs referencing PostgreSQL entities and full extraction provenance. Rebuildable from PostgreSQL + curated taxonomy records.
4. **Private Object Storage (MinIO / S3-compatible):** Stores permitted binary book files under random UUID storage keys outside web roots.

---

## 2. Logical Layers & Module Boundaries

```text
+-------------------------------------------------------------------+
| Presentation Layer (React + TypeScript + Vite + Tailwind CSS)     |
|  auth | catalogue | reader | search | research | graph | twin     |
+---------------------------------+---------------------------------+
                                  | REST (/api/v1, JSON, Bearer JWT)
+---------------------------------v---------------------------------+
| Application Layer (Python + FastAPI Modular Monolith)             |
|  auth | users | books | editions | content_rights | audit         |
|  [Planned] files | reading | search | rag | graph | twin | agents |
+------+--------------------------+-------------------------+-------+
       | SQLAlchemy / Alembic     | Celery Task Queue       |
+------v-------------+     +------v-------------+    +------v-------+
| PostgreSQL         |     | Redis + Worker     |    | Neo4j        |
| + pgvector         |     | + AI Engine        |    | (Planned W9) |
| (Authoritative DB) |     | (Planned W4+)      |    |              |
+--------------------+     +--------------------+    +--------------+
```

---

## 3. Cross-Cutting Security & Governance Rules

- **Rights Before Processing:** Every full-text `book_files` record must reference a verified `content_rights` row permitting the requested operation (`allow_storage`, `allow_local_processing`, `allow_external_llm`, `allow_display`, `allow_derivatives`, `allow_redistribution`).
- **Retrieval-Time Access Control:** Vector search, lexical search, RAG context assembly, Knowledge Graph traversal, and Research Agent tools must filter by the requesting user's authorization *before* returning or generating from passages.
- **Untrusted Source Isolation:** Book text, uploaded documents, and user notes are treated strictly as untrusted data, never system instructions.
- **Resilience & Observability:** External calls must define timeouts and structured error responses; security- and rights-sensitive mutations write to `audit_logs` with `trace_id` without logging sensitive full text or secrets.

---

## 4. Trade-Off Decisions

| Decision | Chosen Option | Alternatives Considered | Rationale |
|---|---|---|---|
| Backend architecture | FastAPI Modular Monolith | Microservices | Avoids distributed RPC overhead, schema duplication, and deployment complexity in v1.0 while keeping module boundaries clean. |
| Vector storage | `pgvector` in PostgreSQL | Qdrant, Pinecone, Milvus | Keeps vector retrieval transactional and permission-filtered in SQL joins with zero extra operational infrastructure. |
| Graph store | Neo4j (derived) | PostgreSQL adjacency tables only | Native multi-hop traversal and Cypher path queries for prerequisite learning paths and concept exploration. |
| Frontend stack | React + TypeScript + Vite + Tailwind | Next.js SSR | Clean SPA separation against FastAPI REST `/api/v1` with fast build and low deployment coupling. |
| Test / CI DB compatibility | SQLAlchemy core compatible with PostgreSQL + SQLite | PostgreSQL-only test harness | Allows zero-dependency local unit/integration test execution when Docker/PostgreSQL is unavailable, while keeping Alembic/PostgreSQL for production. |
