# AGENTS.md

Guidance for AI agents and contributors working on **PythonNotesApp**.

## Project Overview

PythonNotesApp is a Python (`>=3.11`) notes application structured around **Clean Architecture** (Onion Architecture), with SQLAlchemy (`>=2.0,<3`) persistence supporting SQLite by default and PostgreSQL optionally via `psycopg`.

### Setup, Run, and Test Commands

```bash
# Install in editable mode (core dependencies)
pip install -e .

# Optional: install PostgreSQL support
pip install -e ".[postgres]"

# Run the entry point (defaults to sqlite:///notes.db, or set DATABASE_URL)
python main.py

# Run the test suite (configured in pyproject.toml: testpaths = ["test"], pythonpath = ["."])
pytest
```

## Repository Layout

```text
PythonNotesApp/
├── main.py                         # Composition root / CLI entry point
├── pyproject.toml                  # Project metadata, dependencies, pytest config
├── domain/                         # Enterprise business rules (innermost layer)
│   ├── Note.py                     # Note entity & invariants
│   ├── Folder.py                   # Folder entity & invariants
│   ├── Tag.py                      # Tag entity & normalization/equality
│   ├── errors/                     # Domain exceptions (e.g., *NotFoundError, Duplicate*NameError)
│   └── interfaces/                 # Repository Protocols (INoteRepository, IFolderRepository, ITagRepository)
├── application/                    # Application business rules
│   └── use_cases/
│       ├── note/                   # Note use cases (one class per file)
│       ├── folder/                 # Folder use cases (one class per file)
│       └── tag/                    # Tag use cases (one class per file)
├── infrastructure/                 # Frameworks, drivers, and persistence (outermost layer)
│   └── persistence/sqlalchemy/
│       ├── database.py             # SQLAlchemyDatabase engine/session management & DATABASE_URL
│       ├── models.py               # ORM table mappings (Base)
│       ├── note_repository.py      # SQLAlchemyNoteRepository
│       ├── folder_repository.py    # SQLAlchemyFolderRepository
│       └── tag_repository.py       # SQLAlchemyTagRepository
└── test/                           # Test suite (mirrors layer structure)
    ├── domain/                     # Entity & invariant unit tests
    ├── application/                # Use case unit tests (using test/fakes/)
    ├── fakes/                      # In-memory repository implementations & fake tests
    └── infrastructure/             # SQLAlchemy repository integration tests
```

## Clean Architecture Dependency Rule

Dependencies must only point **inward**:

```text
infrastructure  ──▶  application  ──▶  domain
```

- **`domain`**: Must have **zero** dependencies on `application`, `infrastructure`, SQLAlchemy, or any framework/IO library. It defines entities, domain errors, and repository `Protocol` interfaces (`@runtime_checkable`).
- **`application`**: Depends **only** on `domain` (entities, interfaces, errors). Use cases orchestrate domain entities and repository protocols without knowing which persistence backend is used. Never import from `infrastructure` here.
- **`infrastructure`**: Implements the `domain/interfaces/` protocols (e.g., `SQLAlchemyNoteRepository`) and manages database engines/sessions (`SQLAlchemyDatabase`).
- **`main.py`**: Acts as the composition root wiring `infrastructure` implementations together.

## English-Only Requirement

All repository artifacts must be written strictly in **English**:

- Code, type names, variable/function/class identifiers
- Comments and docstrings
- Exception messages and log output
- Tests and test descriptions
- Commit messages and documentation

## Domain Invariants & Cascade Behavior

### `Note` (`domain/Note.py`)

- **Title & Content**: Both must be `str`, and they cannot both be empty or whitespace-only (`ValueError`).
- **Archived-Note Locking**: Once `_is_archived` is `True`, all mutating operations (`update_title`, `update_content`, `set_folder_id`, `add_tag`, `remove_tag`, `mark_as_favorite`, `unmark_as_favorite`) must raise `ValueError`.
- **Cascade Exception**: `Note.discard_tag_reference(tag_id)` intentionally bypasses the archived-note lock solely for cascade cleanup when a `Tag` is deleted (`DeleteTag`). Do not use it as a general-purpose edit method.
- **Immutability of Returned Collections**: `Note.tag_ids` returns a defensive copy (`list(self._tag_ids)`).

### `Folder` (`domain/Folder.py`) & `Tag` (`domain/Tag.py`)

- **`Folder`**: Name cannot be empty/whitespace and has `MAX_NAME_LENGTH = 100`.
- **`Tag`**: Name is normalized via `strip().lower()`, cannot be empty, and has `MAX_LENGTH = 30`. Equality and hashing are identity-based on `_id` (`@dataclass(eq=False)`).

### Cascade Behavior in Use Cases

- **`DeleteFolder`** (`application/use_cases/folder/DeleteFolder.py`): Sets `folder_id` to `None` on non-archived notes in the folder. **Archived notes are skipped** because they are locked—their `folder_id` remains pointing to the deleted folder ID.
- **`DeleteTag`** (`application/use_cases/tag/DeleteTag.py`): Removes the tag reference from **all** notes carrying it (including archived notes) via `note.discard_tag_reference(tag_uuid)`.

## Conventions

### Use Cases (`application/use_cases/`)

- One use case class per file, named in PascalCase (e.g., `CreateNote.py` defines `class CreateNote`).
- Accept repository `Protocol` dependencies in `__init__` and expose a single `execute(...)` method.
- Keep business rules inside domain entities; use cases should only orchestrate entities, repository calls, and domain errors (`NoteNotFoundError`, `FolderNotFoundError`, `TagNotFoundError`, `DuplicateFolderNameError`, `DuplicateTagNameError`).

### Infrastructure (`infrastructure/persistence/sqlalchemy/`)

- `SQLAlchemyDatabase` reads `DATABASE_URL` from the environment when `url` is not passed, defaulting to `sqlite:///notes.db`, and enables `PRAGMA foreign_keys=ON` for SQLite connections.
- Always map between ORM models (`models.py`) and domain entities inside repositories so ORM models never leak into `application` or `domain`.

### Testing (`test/`)

- Unit tests for `domain` and `application` use cases run against `test/fakes/` in-memory repositories (no database required).
- Follow the `# Arrange`, `# Act`, `# Assert` comment structure used across existing tests.
- Infrastructure persistence changes should be covered in `test/infrastructure/persistence/sqlalchemy/`.

## Feature Checklist & Style Notes

- Use Python `>=3.11` type annotations throughout (`from typing import Optional`, `list[...]`, `X | Y`).
- Domain entities use `@dataclass` with `_`-prefixed private attributes and `@property` accessors.
- File naming: `PascalCase.py` for domain entities, errors, interfaces, and use cases; `snake_case.py` for infrastructure modules and tests.
- When adding a new feature:
  1. Update or add domain entities, invariants, or errors in `domain/`.
  2. Update repository `Protocol`s in `domain/interfaces/` if new persistence queries are needed.
  3. Implement the use case in `application/use_cases/`.
  4. Update `test/fakes/` and `infrastructure/persistence/sqlalchemy/` repositories (and `models.py` if schema changes).
  5. Add unit tests in `test/domain/`, `test/application/`, and integration tests in `test/infrastructure/`.
  6. Run `pytest` and verify all tests pass.
