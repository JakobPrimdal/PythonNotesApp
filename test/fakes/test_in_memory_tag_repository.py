from uuid import uuid4

from domain.Tag import Tag
from test.fakes.in_memory_tag_repository import InMemoryTagRepository


def test_save_get_get_all_and_delete_tag():
    # Arrange
    repository = InMemoryTagRepository()
    tag = Tag.create("work")

    # Act
    repository.save(tag)

    # Assert
    assert repository.get_by_uuid(tag.id) is tag
    assert repository.get_all() == [tag]

    # Act
    repository.delete(tag.id)

    # Assert
    assert repository.get_by_uuid(tag.id) is None
    assert repository.get_all() == []


def test_delete_unknown_tag_id_does_not_raise():
    # Arrange
    repository = InMemoryTagRepository()

    # Act & Assert
    repository.delete(uuid4())
