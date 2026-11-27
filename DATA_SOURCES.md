# Data Sources Overview

This is the entry point for provider status, not a claim of successful live collection. Source capabilities, terms, quotas, and retention rules can change; the dated research must be rechecked against official documentation before implementation or renewed claims.

## Current adapters

- **Roblox:** adapter exists. Metadata requests and keyword discovery are present; discovery relies on an undocumented/unstable omni-search surface and is best-effort. Live behavior and endpoint suitability are unverified.
- **Fortnite:** adapter exists for public island metadata and a 24-hour metrics path; discovery requests only the first page and normalizes recognized fields. Epic's public API authentication statement was documented on 2026-11-26; endpoint schemas and exact limits remain unverified.

Code presence does not establish live availability, successful collection, provider approval, or an endpoint contract. For exact current behavior, see [platform adapter notes](knowledge/architecture/platform-adapters.md). For dated provider research, candidate sources, and limitations, see [provider access research](knowledge/research/provider-access.md).

## Required provenance

Record provider/source, observation time, units, quality, freshness, and collection outcome where supported. Keep missing/unverified values unknown; separate public market observations from authorized private creator analytics. See the [proposed data contract](knowledge/architecture/data-contract.md) and [engineering policy](AGENTS.md).
