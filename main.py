from infrastructure.persistence.sqlalchemy import (
    SQLAlchemyDatabase,
    SQLAlchemyFolderRepository,
    SQLAlchemyNoteRepository,
    SQLAlchemyTagRepository,
)


def build_repositories(database_url=None):
    database = SQLAlchemyDatabase(database_url)
    return (
        database,
        SQLAlchemyNoteRepository(database),
        SQLAlchemyFolderRepository(database),
        SQLAlchemyTagRepository(database),
    )


def main() -> None:
    database, note_repository, folder_repository, tag_repository = build_repositories()
    try:
        print(f"Using database at {database.safe_url}")
        print(f"Notes: {len(note_repository.get_all())}")
        print(f"Folders: {len(folder_repository.get_all())}")
        print(f"Tags: {len(tag_repository.get_all())}")
    finally:
        database.close()


if __name__ == "__main__":
    main()
