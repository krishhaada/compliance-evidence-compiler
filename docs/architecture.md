# Local architecture

Browser (React + Fluent UI + TanStack Query) → same-origin FastAPI → signed dev session / RBAC → SQLite records + durable job queue → single background worker → parser / safety screen → scoped chunk retrieval → offline evaluator or Microsoft Agent Framework adapter → deterministic validity/conflict/citation checks → held report → human Reviewer publication → JSON and Markdown in local var/packages.

The API process also serves compiled static frontend assets. Job state and findings survive a process restart. Raw uploads and quarantine stay in local var; indexed chunks contain redacted text. Published findings are immutable through the UI; a new assessment is needed for changes after publication. Prior-to-publication metadata edits mark findings stale. Audit events include hashes and IDs rather than passages. Audit chain integrity checks the global chain even when displaying a filtered view. Role selector is only a local demo identity mechanism.

Trust boundary: documents are untrusted input; model output cannot approve a package. Viewer cannot create, mutate, upload or approve; Contributor can create and run; Reviewer can review, publish and approve. Local host/origin checks restrict web writes. No general production security claims.
