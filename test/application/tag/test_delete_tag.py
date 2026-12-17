from uuid import uuid4

import pytest

from application.use_cases.tag.DeleteTag import DeleteTag
from domain.Note import Note
from domain.Tag import Tag
from domain.errors.TagNotFoundError import TagNotFoundError
from domain.interfaces.INoteRepository import INoteRepository
from domain.interfaces.ITagRepository import ITagRepository
from test.fakes.in_memory_note_repository import InMemoryNoteRepository
from test.fakes.in_memory_tag_repository import InMemoryTagRepository


def test_delete_tag_removes_from_notes_including_archived_ones():
    # Arrange
    note_repository: INoteRepository = InMemoryNoteRepository()
    tag_repository: ITagRepository = InMemoryTagRepository()

    note = Note.create(title="title", content="content")
    note2 = Note.create(title="title2", content="content2")
    tag = Tag.create(name="tag")

    note.add_tag(tag.id)
    note2.add_tag(tag.id)
    note.archive()
    note2.archive()

    note_repository.save(note=note)
    note_repository.save(note=note2)
    tag_repository.save(tag)

    use_case_delete = DeleteTag(note_repository=note_repository, tag_repository=tag_repository)

    # Act
    use_case_delete.execute(tag.id)

    # Assert
    assert note.tag_ids == [] and note2.tag_ids == []


def test_delete_tag_deletes_tag_and_preserves_other_tags_on_note():
    # Arrange
    tag_repository = InMemoryTagRepository()
    note_repository = InMemoryNoteRepository()
    tag_to_delete = Tag.create("work")
    other_tag = Tag.create("personal")
    tag_repository.save(tag_to_delete)
    tag_repository.save(other_tag)

    note = Note.create(title="title", content="content")
    note.add_tag(tag_to_delete.id)
    note.add_tag(other_tag.id)
    note_repository.save(note)

    use_case = DeleteTag(
        tag_repository=tag_repository,
        note_repository=note_repository
    )

    # Act
    use_case.execute(tag_to_delete.id)

    # Assert
    assert tag_repository.get_by_uuid(tag_to_delete.id) is None
    saved_note = note_repository.get_by_uuid(note.id)
    assert saved_note is not None
    assert saved_note.tag_ids == [other_tag.id]


def test_delete_unknown_tag_raises_tag_not_found():
    # Arrange
    tag_repository = InMemoryTagRepository()
    note_repository = InMemoryNoteRepository()
    use_case = DeleteTag(
        tag_repository=tag_repository,
        note_repository=note_repository
    )

    # Act & Assert
    with pytest.raises(TagNotFoundError):
        use_case.execute(uuid4())
