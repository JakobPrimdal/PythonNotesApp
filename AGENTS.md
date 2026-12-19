# AGENTS.md

Guidance for AI agents and contributors working in this repository.

## Non-negotiable rules

1. **Adhere strictly to Clean Architecture.** Keep the dependency rule intact:
   source code dependencies must point inward only.

   ```
   infrastructure  →  application  →  domain
   ```

   - `domain/` must not import from `application/`, `infrastructure/`, or any
     third-party framework. It contains only entities, domain errors, and
     repository interfaces.
   - `application/` may import from `domain/`, but must not import from
     `infrastructure/` and must not know about SQLAlchemy, databases, HTTP,
     frameworks, or other I/O details.
   - `infrastructure/` may import from `domain/` (and from `application/` only
     when wiring composition roots), but the inner layers must never depend on
     it.
   - Cross layer boundaries only through the abstractions defined in
     `domain/interfaces/`.
   - Business rules belong in the domain layer. Use cases orchestrate; they do
     not contain business logic.
   - If a change would require an inward-pointing dependency, introduce or
     extend an interface instead.

2. **Everything must be written in English.** This applies to all source code,
   identifiers, docstrings, comments, exception classes and messages, log
   messages, test names and assertions, commit messages, documentation, and any
   other text added to the repository. Do not introduce Danish or any other
   language.

## Git workflow

- **Never commit directly to `main`.** The `main` branch is protected.
- **Always create and work on a feature branch**, branched from the latest
  `main`, for every change — no matter how small.
- **Merging to `main` requires a pull request (PR).** Do not merge locally into
  `main`; open a PR and let it go through review and required checks.
- **Force pushing is protected.** Never force-push `main`. Avoid force-pushing
  shared branches as well.
- Follow the existing branch naming style, for example:
  - `feature/<short-description>` for new functionality
  - `tech-debt/<short-description>` for refactors and cleanup
- Keep commits small and focused, with clear English commit messages.
- Before opening a PR, make sure the test suite passes (`python -m pytest`) and
  the workflow in `.github/workflows/tests.yml` can run successfully.

## Project overview

PythonNotesApp is a small notes application built with a layered
(clean/hexagonal) architecture:

- **Domain** — entities, domain errors, and repository interfaces.
- **Application** — use cases that orchestrate domain objects and repositories.
- **Infrastructure** — SQLAlchemy persistence implementations of the repository
  interfaces.
- **Tests** — pytest suite mirroring the source layout, with in-memory fakes.

There is no web or UI layer yet. `main.py` is a small composition-root script
that wires the SQLAlchemy repositories and prints a summary.

Requires Python >= 3.11 (see `pyproject.toml`).

## Setup and commands

```bash
# Install the package and its dependencies
pip install -e .

# Optional: PostgreSQL driver
pip install -e ".[postgres]"

# Run the test suite (pytest is not declared as a dependency yet)
pip install pytest
python -m pytest

# Run the composition-root script
python main.py
```

- `pytest` is configured in `pyproject.toml` with `testpaths = ["test"]` and
  `pythonpath = ["."]`, so tests import modules from the repository root.
- The default database is `sqlite:///notes.db` (ignored by git). Override it with
  the `DATABASE_URL` environment variable or by passing a URL to
  `SQLAlchemyDatabase`.
- SQLite foreign keys are enabled explicitly; do not remove that behavior.

## Repository layout

```
application/use_cases/
  note/       # CreateNote, DeleteNote, ArchiveNote, MoveNoteToFolder, ...
  folder/     # CreateFolder, RenameFolder, DeleteFolder, ...
  tag/        # CreateTag, RenameTag, DeleteTag, ...
domain/
  Note.py, Folder.py, Tag.py
  errors/     # One exception class per file
  interfaces/ # INoteRepository, IFolderRepository, ITagRepository (Protocols)
infrastructure/persistence/sqlalchemy/
  database.py      # Engine, session factories, schema creation
  models.py        # SQLAlchemy ORM models
  *_repository.py  # Repository implementations
test/
  domain/ application/ infrastructure/
  fakes/      # In-memory repository implementations
```

## Architectural rules

### Domain

- Entities are `@dataclass` classes with private fields (`_id`, `_name`, ...)
  exposed through read-only `@property` accessors.
- Use the `create(...)` classmethod to construct new entities; it generates the
  UUID and timestamps.
- Validation lives in the entity (`__post_init__` / `_validate_*`) and raises
  `ValueError`. Use cases must not duplicate those rules.
- Entities return defensive copies where relevant (for example
  `Note.tag_ids` returns a new list).
- Domain errors live in `domain/errors/` as one class per file:
  - `*NotFoundError` extends `LookupError`
  - `Duplicate*NameError` extends `ValueError`
- Repository interfaces are `@runtime_checkable` `Protocol`s in
  `domain/interfaces/` and must stay free of infrastructure imports.

### Note invariants

- A note must have a non-blank title or non-blank content; both blank is
  invalid.
- Archived notes are locked: title/content/folder/tag/favorite changes raise
  `ValueError`.
- `Note.discard_tag_reference()` is the deliberate exception. It exists only
  for cascade cleanup when a tag is deleted and must not be used as a general
  edit method.
- Preserve the existing cascade behavior:
  - Deleting a tag removes the tag reference from both active and archived
    notes.
  - Deleting a folder unassigns active notes but leaves archived notes pointing
    at the deleted folder (they are locked).

### Application use cases

- One use case per class, one public `execute()` method.
- Name files and classes with PascalCase verb phrases (e.g. `CreateNote.py`,
  `MoveNoteToFolder.py`).
- Inject repository protocols through `__init__`; do not instantiate
  infrastructure inside use cases.
- Use cases orchestrate only. Business rules belong in the domain entities.
- Raise domain errors for missing entities (`NoteNotFoundError`, ...) and
  duplicates (`DuplicateTagNameError`, ...). Error messages follow the existing
  style: `"<Entity> with uuid <uuid> not found"`.
- Return the affected entity where the existing API does so; mutation use cases
  return `None` only when that is already the established pattern
  (`DeleteNote`, `DeleteFolder`, `DeleteTag`).
- `GetAllTags` and `GetTagByUUID` currently lack type annotations. If you touch
  them, add annotations consistent with the other use cases.

### Infrastructure

- `SQLAlchemyDatabase` owns the engine and session factory and creates the
  schema on startup.
- Use `database.read_session()` for reads and `database.session()` for writes.
  The write context manager commits on success and rolls back on exceptions.
- Repositories translate between ORM models and domain entities; never leak
  ORM models into application or domain code.
- UUIDs are stored as 36-character strings. Convert with `str(uuid)` when
  writing and `UUID(value)` when reading.
- `Note.tag_ids` ordering is persisted through `NoteTagModel.position`; keep
  link synchronization in `SQLAlchemyNoteRepository._sync_tag_links`.
- Never print or log a raw database URL; use `database.safe_url` /
  `redact_database_url()` so passwords stay hidden.
- Export new infrastructure classes from
  `infrastructure/persistence/sqlalchemy/__init__.py`.

## Testing conventions

- Tests live under `test/` and mirror the source path (e.g.
  `test/application/note/test_create_note.py`).
- Prefer the Arrange / Act / Assert structure already used throughout the
  suite, with comments for each section.
- Application use-case tests use the in-memory fakes in `test/fakes/`, not a
  real database. Add or extend a fake when a repository method is needed.
- Infrastructure tests use a temporary SQLite database via the `database`
  fixture (`tmp_path`), so they never touch `notes.db`.
- Name tests descriptively: `test_<behavior>_<expected_result>`.
- Every new use case should have tests for:
  - the happy path,
  - missing entity / duplicate name errors,
  - invalid input not being persisted.
- Run the full suite before finishing: `python -m pytest`.

## Adding a feature (checklist)

1. Put new business rules in the domain entity and add a domain error if needed.
2. Add or extend the repository protocol in `domain/interfaces/` when new
   persistence operations are required.
3. Implement the use case in the matching `application/use_cases/<area>/` folder.
4. Implement the method in each repository (SQLAlchemy and, if needed, the
   in-memory fakes used by tests).
5. Add tests mirroring the source layout, including the error cases.
6. Export new infrastructure classes from the package `__init__.py`.
7. Run `python -m pytest` and `python main.py` to confirm wiring still works.

## Style notes

- All code, comments, docstrings, exception messages, log messages, tests, and
  documentation must be in English. This is mandatory.
- Preserve the Clean Architecture dependency rule described above; never import
  `infrastructure` from `domain` or `application`.
- Use absolute imports rooted at the project (`from domain.Note import Note`),
  not relative imports.
- Keep the existing naming: modules and classes are PascalCase, functions and
  variables are snake_case.
- Use type hints on new code; `Optional[X]` and `list[X]` styles are already in
  use.
- Keep changes small and consistent with surrounding code. Do not reformat
  unrelated files.
- Do not commit generated artifacts: `__pycache__/`, `.pytest_cache/`, `.idea/`,
  and `*.db` files are ignored.
