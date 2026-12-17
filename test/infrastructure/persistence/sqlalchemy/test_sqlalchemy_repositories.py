from datetime import datetime
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateTable

from application.use_cases.folder.DeleteFolder import DeleteFolder
from application.use_cases.tag.DeleteTag import DeleteTag
from domain.Folder import Folder
from domain.Note import Note
from domain.Tag import Tag
from domain.interfaces.IFolderRepository import IFolderRepository
from domain.interfaces.INoteRepository import INoteRepository
from domain.interfaces.ITagRepository import ITagRepository
from infrastructure.persistence.sqlalchemy import (
    FolderModel,
    NoteModel,
    NoteTagModel,
    SQLAlchemyDatabase,
    SQLAlchemyFolderRepository,
    SQLAlchemyNoteRepository,
    SQLAlchemyTagRepository,
    TagModel,
)
from infrastructure.persistence.sqlalchemy.database import redact_database_url


@pytest.fixture
def database(tmp_path):
    database = SQLAlchemyDatabase(f"sqlite:///{tmp_path / 'notes.db'}")
    yield database
    database.close()


def test_database_file_is_created_if_it_does_not_exist(tmp_path):
    # Arrange
    path = tmp_path / "nested" / "notes.db"

    # Act
    database = SQLAlchemyDatabase(f"sqlite:///{path}")
    try:
        # Assert
        assert path.exists()
    finally:
        database.close()


def test_database_uses_database_url_environment_variable(tmp_path, monkeypatch):
    # Arrange
    path = tmp_path / "env-notes.db"
    url = f"sqlite:///{path}"
    monkeypatch.setenv("DATABASE_URL", url)

    # Act
    database = SQLAlchemyDatabase()
    try:
        # Assert
        assert database.url == url
        assert path.exists()
    finally:
        database.close()


def test_redact_database_url_hides_password():
    # Arrange
    url = "postgresql+psycopg://user:secret@localhost:5432/notes"

    # Act
    redacted = redact_database_url(url)

    # Assert
    assert "secret" not in redacted
    assert "user" in redacted


def test_sqlalchemy_repositories_implement_domain_interfaces(database):
    assert isinstance(SQLAlchemyFolderRepository(database), IFolderRepository)
    assert isinstance(SQLAlchemyNoteRepository(database), INoteRepository)
    assert isinstance(SQLAlchemyTagRepository(database), ITagRepository)


def test_models_compile_for_postgresql():
    for model in (FolderModel, NoteModel, NoteTagModel, TagModel):
        ddl = str(CreateTable(model.__table__).compile(dialect=postgresql.dialect()))
        assert "CREATE TABLE" in ddl


def test_session_context_rolls_back_on_exception(database):
    # Act
    with pytest.raises(RuntimeError):
        with database.session() as session:
            session.add(
                FolderModel(
                    id=str(uuid4()),
                    name="Rollback me",
                    created_at=datetime.now(),
                )
            )
            raise RuntimeError("boom")

    # Assert
    with database.read_session() as session:
        count = session.scalar(select(func.count()).select_from(FolderModel))
        assert count == 0


def test_folder_repository_round_trip(database):
    # Arrange
    repository = SQLAlchemyFolderRepository(database)
    folder = Folder.create("Work")

    # Act
    repository.save(folder)
    loaded = repository.get_by_uuid(folder.id)

    # Assert
    assert loaded is not None
    assert loaded.id == folder.id
    assert loaded.name == "Work"
    assert [f.id for f in repository.get_all()] == [folder.id]

    # Act
    folder.rename("Home")
    repository.save(folder)
    updated = repository.get_by_uuid(folder.id)

    # Assert
    assert updated is not None
    assert updated.name == "Home"

    # Act
    repository.delete(folder.id)

    # Assert
    assert repository.get_by_uuid(folder.id) is None
    assert repository.get_all() == []


def test_tag_repository_round_trip(database):
    # Arrange
    repository = SQLAlchemyTagRepository(database)
    tag = Tag.create("Work")

    # Act
    repository.save(tag)
    loaded = repository.get_by_uuid(tag.id)

    # Assert
    assert loaded is not None
    assert loaded.id == tag.id
    assert loaded.name == "work"
    assert [t.id for t in repository.get_all()] == [tag.id]

    # Act
    tag.rename("Personal")
    repository.save(tag)
    updated = repository.get_by_uuid(tag.id)

    # Assert
    assert updated is not None
    assert updated.name == "personal"

    # Act
    repository.delete(tag.id)

    # Assert
    assert repository.get_by_uuid(tag.id) is None
    assert repository.get_all() == []


def test_repositories_delete_unknown_uuid_does_not_raise(database):
    SQLAlchemyFolderRepository(database).delete(uuid4())
    SQLAlchemyNoteRepository(database).delete(uuid4())
    SQLAlchemyTagRepository(database).delete(uuid4())


def test_note_repository_round_trip_and_queries(database):
    # Arrange
    folder_repository = SQLAlchemyFolderRepository(database)
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)

    folder = Folder.create("Work")
    tag = Tag.create("urgent")
    folder_repository.save(folder)
    tag_repository.save(tag)

    note = Note.create(title="Title", content="Content")
    note.set_folder_id(folder.id)
    note.add_tag(tag.id)
    note.mark_as_favorite()

    # Act
    note_repository.save(note)
    loaded = note_repository.get_by_uuid(note.id)

    # Assert
    assert loaded is not None
    assert loaded.id == note.id
    assert loaded.title == "Title"
    assert loaded.content == "Content"
    assert loaded.created_at == note.created_at
    assert loaded.folder_id == folder.id
    assert loaded.tag_ids == [tag.id]
    assert loaded.is_favorite is True
    assert loaded.is_archived is False
    assert [n.id for n in note_repository.get_all()] == [note.id]
    assert [n.id for n in note_repository.get_by_folder_id(folder.id)] == [note.id]
    assert [n.id for n in note_repository.get_by_tag_id(tag.id)] == [note.id]


def test_note_repository_updates_tags_and_deletes_note(database):
    # Arrange
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    tag = Tag.create("work")
    tag_repository.save(tag)
    note = Note.create(title="Title", content="Content")
    note.add_tag(tag.id)
    note_repository.save(note)

    # Act
    note.update_title("Updated title")
    note.remove_tag(tag.id)
    note_repository.save(note)
    loaded = note_repository.get_by_uuid(note.id)

    # Assert
    assert loaded is not None
    assert loaded.title == "Updated title"
    assert loaded.tag_ids == []

    # Act
    note_repository.delete(note.id)

    # Assert
    assert note_repository.get_by_uuid(note.id) is None
    assert note_repository.get_all() == []


def test_note_save_preserves_unchanged_tag_links_and_order(database):
    # Arrange
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    first_tag = Tag.create("first")
    second_tag = Tag.create("second")
    tag_repository.save(first_tag)
    tag_repository.save(second_tag)

    note = Note.create(title="Title", content="Content")
    note.add_tag(first_tag.id)
    note.add_tag(second_tag.id)
    note_repository.save(note)

    with database.read_session() as session:
        rows_before = session.scalars(
            select(NoteTagModel)
            .where(NoteTagModel.note_id == str(note.id))
            .order_by(NoteTagModel.position)
        ).all()
        links_before = [
            (row.tag_id, row.pk, row.position) for row in rows_before
        ]

    # Act: update note metadata without changing tags
    note.update_title("Updated title")
    note_repository.save(note)

    # Assert: unchanged tag links were updated in place, not recreated
    with database.read_session() as session:
        rows_after = session.scalars(
            select(NoteTagModel)
            .where(NoteTagModel.note_id == str(note.id))
            .order_by(NoteTagModel.position)
        ).all()
        links_after = [
            (row.tag_id, row.pk, row.position) for row in rows_after
        ]

    assert links_after == links_before
    loaded = note_repository.get_by_uuid(note.id)
    assert loaded is not None
    assert loaded.tag_ids == [first_tag.id, second_tag.id]


def test_note_save_removing_one_tag_keeps_remaining_tag(database):
    # Arrange
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    first_tag = Tag.create("first")
    second_tag = Tag.create("second")
    tag_repository.save(first_tag)
    tag_repository.save(second_tag)

    note = Note.create(title="Title", content="Content")
    note.add_tag(first_tag.id)
    note.add_tag(second_tag.id)
    note_repository.save(note)

    # Act
    note.remove_tag(first_tag.id)
    note_repository.save(note)

    # Assert
    loaded = note_repository.get_by_uuid(note.id)
    assert loaded is not None
    assert loaded.tag_ids == [second_tag.id]

    with database.read_session() as session:
        rows = session.scalars(
            select(NoteTagModel).where(NoteTagModel.note_id == str(note.id))
        ).all()
        assert [(row.tag_id, row.position) for row in rows] == [
            (str(second_tag.id), 0)
        ]


def test_deleting_note_removes_tag_links(database):
    # Arrange
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    tag = Tag.create("work")
    tag_repository.save(tag)
    note = Note.create(title="Title", content="Content")
    note.add_tag(tag.id)
    note_repository.save(note)

    # Act
    note_repository.delete(note.id)

    # Assert
    with database.read_session() as session:
        count = session.scalar(select(func.count()).select_from(NoteTagModel))
        assert count == 0


def test_deleting_tag_cascades_to_tag_links(database):
    # Arrange
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    tag = Tag.create("work")
    tag_repository.save(tag)
    note = Note.create(title="Title", content="Content")
    note.add_tag(tag.id)
    note_repository.save(note)

    # Act
    tag_repository.delete(tag.id)

    # Assert
    with database.read_session() as session:
        count = session.scalar(select(func.count()).select_from(NoteTagModel))
        assert count == 0

    loaded = note_repository.get_by_uuid(note.id)
    assert loaded is not None
    assert loaded.tag_ids == []


def test_delete_tag_use_case_updates_active_and_archived_notes(database):
    # Arrange
    tag_repository = SQLAlchemyTagRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    tag_to_delete = Tag.create("work")
    remaining_tag = Tag.create("personal")
    tag_repository.save(tag_to_delete)
    tag_repository.save(remaining_tag)

    active_note = Note.create(title="active", content="content")
    active_note.add_tag(tag_to_delete.id)
    active_note.add_tag(remaining_tag.id)
    archived_note = Note.create(title="archived", content="content")
    archived_note.add_tag(tag_to_delete.id)
    archived_note.archive()
    note_repository.save(active_note)
    note_repository.save(archived_note)

    use_case = DeleteTag(tag_repository, note_repository)

    # Act
    use_case.execute(tag_to_delete.id)

    # Assert
    assert tag_repository.get_by_uuid(tag_to_delete.id) is None
    loaded_active = note_repository.get_by_uuid(active_note.id)
    loaded_archived = note_repository.get_by_uuid(archived_note.id)
    assert loaded_active is not None
    assert loaded_active.tag_ids == [remaining_tag.id]
    assert loaded_archived is not None
    assert loaded_archived.tag_ids == []
    assert loaded_archived.is_archived is True


def test_note_persists_between_database_connections(tmp_path):
    # Arrange
    url = f"sqlite:///{tmp_path / 'notes.db'}"
    database = SQLAlchemyDatabase(url)
    note = Note.create(title="Persisted", content="Content")
    SQLAlchemyNoteRepository(database).save(note)
    database.close()

    # Act
    reopened_database = SQLAlchemyDatabase(url)
    loaded = SQLAlchemyNoteRepository(reopened_database).get_by_uuid(note.id)
    reopened_database.close()

    # Assert
    assert loaded is not None
    assert loaded.id == note.id
    assert loaded.title == "Persisted"


def test_delete_folder_with_sqlalchemy_keeps_archived_note_folder_reference(database):
    # Arrange
    folder_repository = SQLAlchemyFolderRepository(database)
    note_repository = SQLAlchemyNoteRepository(database)
    folder = Folder.create("Work")
    folder_repository.save(folder)

    active_note = Note.create(title="active", content="content")
    active_note.set_folder_id(folder.id)
    archived_note = Note.create(title="archived", content="content")
    archived_note.set_folder_id(folder.id)
    archived_note.archive()

    note_repository.save(active_note)
    note_repository.save(archived_note)

    use_case = DeleteFolder(folder_repository, note_repository)

    # Act
    use_case.execute(folder.id)

    # Assert
    saved_active = note_repository.get_by_uuid(active_note.id)
    saved_archived = note_repository.get_by_uuid(archived_note.id)
    assert saved_active is not None
    assert saved_active.folder_id is None
    assert saved_archived is not None
    assert saved_archived.folder_id == folder.id
    assert saved_archived.is_archived is True
    assert folder_repository.get_by_uuid(folder.id) is None
