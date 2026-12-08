# ADR-001: PostgreSQL with pgvector as Unified Primary Database

- **Status:** Accepted
- **Context:** ClientOps AI requires transactional relational storage (organizations, users, tickets, audit logs), vector similarity search for RAG chunks, and simple containerized deployment.
- **Decision:** Use PostgreSQL 16 with the `pgvector` extension as the single primary database (`Vector(384)` + `ivfflat` cosine index), accessed through a custom SQLAlchemy `EmbeddingVector` TypeDecorator that falls back to JSON text on SQLite for fast isolated unit tests.
- **Consequences:** Eliminates operational overhead of managing a separate vector database service while preserving strict SQL `JOIN` filtering on `organization_id` and `document.status = 'completed'`.
