# Storage Contract

SQLite is the local source of truth for explicit memory and metadata.

Requirements:

- Database lives under the XDG data directory.
- WAL mode supports future daemon reads and writes.
- Schema changes use monotonic migrations.
- User memories retain source and timestamps.
- FTS indexes accelerate retrieval but never become the only copy.
- Training examples are append-only before curation.
- Deletion and export operations will be explicit user commands.
- Secrets and raw audio are not stored in SQLite.

Adapters expose domain methods, not arbitrary SQL connections.
