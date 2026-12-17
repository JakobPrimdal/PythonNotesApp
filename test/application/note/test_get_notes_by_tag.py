from uuid import uuid4

from application.use_cases.note.GetNotesByTag import GetNotesByTag
from domain.Note import Note
from domain.Tag import Tag
from test.fakes.in_memory_note_repository import InMemoryNoteRepository


def test_get_notes_by_tag_succeeds():
    # Arrange
    repository = InMemoryNoteRepository()

    tag = Tag.create(name="work")

    note1 = Note.create(title="title1", content="content1")
    note2 = Note.create(title="title2", content="content2")

    note1.add_tag(tag.id)
    note2.add_tag(tag.id)

    repository.save(note1)
    repository.save(note2)

    use_case = GetNotesByTag(note_repository=repository)

    # Act
    notes = use_case.execute(tag_uuid=tag.id)

    # Assert
    assert notes == [note1, note2]


def test_get_notes_by_tag_when_no_notes_exist_succeeds():
    # Arrange
    repository = InMemoryNoteRepository()
    use_case = GetNotesByTag(note_repository=repository)

    tag_uuid = uuid4()

    # Act
    notes = use_case.execute(tag_uuid=tag_uuid)

    # Assert
    assert notes == []


def test_get_notes_by_tag_only_returns_notes_with_requested_tag():
    # Arrange
    repository = InMemoryNoteRepository()

    tag1 = Tag.create(name="work")
    tag2 = Tag.create(name="personal")

    note1 = Note.create(title="title1", content="content1")
    note2 = Note.create(title="title2", content="content2")
    note3 = Note.create(title="title3", content="content3")

    note1.add_tag(tag1.id)
    note2.add_tag(tag1.id)
    note3.add_tag(tag2.id)

    repository.save(note1)
    repository.save(note2)
    repository.save(note3)

    use_case = GetNotesByTag(note_repository=repository)

    # Act
    notes = use_case.execute(tag_uuid=tag1.id)

    # Assert
    assert notes == [note1, note2]
    assert note3 not in notes


def test_get_notes_by_tag_does_not_return_notes_without_the_tag():
    # Arrange
    repository = InMemoryNoteRepository()

    tag = Tag.create(name="work")

    note_with_tag = Note.create(title="tagged note", content="content")
    note_without_tag = Note.create(title="untagged note", content="content")

    note_with_tag.add_tag(tag.id)

    repository.save(note_with_tag)
    repository.save(note_without_tag)

    use_case = GetNotesByTag(note_repository=repository)

    # Act
    notes = use_case.execute(tag_uuid=tag.id)

    # Assert
    assert notes == [note_with_tag]
    assert note_without_tag not in notes
