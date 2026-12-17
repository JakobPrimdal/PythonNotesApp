from uuid import uuid4

import pytest

from application.use_cases.folder.DeleteFolder import DeleteFolder
from domain.Folder import Folder
from domain.Note import Note
from domain.errors.FolderNotFoundError import FolderNotFoundError
from test.fakes.in_memory_note_repository import InMemoryNoteRepository
from test.fakes.in_memory_folder_repository import InMemoryFolderRepository


def test_delete_folder_by_uuid_succeeds() -> None:
    # Arrange
    folder_repository = InMemoryFolderRepository()
    note_repository = InMemoryNoteRepository()
    folder = Folder.create("folder")
    folder_repository.save(folder)
    use_case = DeleteFolder(folder_repository, note_repository)

    # Act
    use_case.execute(folder.id)

    # Assert
    assert folder_repository.get_all() == []

def test_delete_folder_by_unknown_uuid_raises() -> None:
    # Arrange
    folder_repository = InMemoryFolderRepository()
    note_repository = InMemoryNoteRepository()
    folder = Folder.create("folder")
    folder_repository.save(folder)
    use_case = DeleteFolder(folder_repository, note_repository)

    # Act
    with pytest.raises(FolderNotFoundError):
        use_case.execute(folder_uuid=uuid4())


def test_delete_folder_unassigns_active_notes_and_keeps_archived_note_folder():
    # Arrange
    folder_repository = InMemoryFolderRepository()
    note_repository = InMemoryNoteRepository()
    folder = Folder.create("Work")

    active_note = Note.create(title="active", content="content")
    active_note.set_folder_id(folder.id)

    archived_note = Note.create(title="archived", content="content")
    archived_note.set_folder_id(folder.id)
    archived_note.archive()

    folder_repository.save(folder)
    note_repository.save(active_note)
    note_repository.save(archived_note)

    use_case = DeleteFolder(folder_repository, note_repository)

    # Act
    use_case.execute(folder.id)

    # Assert
    assert folder_repository.get_by_uuid(folder.id) is None
    saved_active = note_repository.get_by_uuid(active_note.id)
    saved_archived = note_repository.get_by_uuid(archived_note.id)
    assert saved_active is not None
    assert saved_active.folder_id is None
    assert saved_archived is not None
    assert saved_archived.folder_id == folder.id