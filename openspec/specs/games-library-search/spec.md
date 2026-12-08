# games-library-search Specification

## Purpose

Defines search behavior for finding games in the local library by their display name or platform-provided external identifier.

## Requirements

### Requirement: Search games by name or external ID
The game library search SHALL return records when the search term matches either the game name or external ID, while preserving other supplied list filters.

#### Scenario: Search by external ID
- **WHEN** a client requests the game list with a search term matching an external ID
- **THEN** the response includes that game even when its name does not match

#### Scenario: Preserve platform filter
- **WHEN** a client supplies both a search term and platform filter
- **THEN** the response includes only records matching the term and selected platform

#### Scenario: Preserve name search
- **WHEN** a client requests the game list with a search term matching a game name
- **THEN** the response continues to include that game
