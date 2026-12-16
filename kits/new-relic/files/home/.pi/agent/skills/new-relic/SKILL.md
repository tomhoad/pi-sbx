---
name: new-relic
description: Query New Relic telemetry, APM entities, errors, logs and performance via the sandbox nr command and NerdGraph. Use for read-only observability investigations.
---

Use the installed `nr` command, not MCP. Never print credentials or environment variables. Start with `nr accounts` and confirm the target account and environment if ambiguous. Use `nr entities --domain APM` for the first page of applications (check nextCursor).

Replace ID with the numeric account ID:

    nr query --account ID 'SELECT count(*) FROM Transaction FACET appName SINCE 30 minutes ago LIMIT 20'
    nr query --account ID 'SELECT percentile(duration, 95, 99) FROM Transaction FACET appName SINCE 1 hour ago LIMIT 10'
    nr query --account ID 'SELECT count(*) FROM TransactionError FACET appName, error.class SINCE 1 hour ago LIMIT 10'

Prefer short windows and aggregates. Avoid raw logs, personal data and request payloads. For other read-only queries use `nr graphql --file query.graphql`. Never submit mutations. On rate limits pause and narrow the query. Report account, time range, units and any missing data.
