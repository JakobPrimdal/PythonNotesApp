from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from uuid import UUID, uuid4


@dataclass
class Note:
    _id: UUID
    _title: str
    _content: str
    _created_at: datetime
    _folder_id: Optional[UUID] = None
    _tag_ids: list[UUID] = field(default_factory=list)
    _is_favorite: bool = False
    _is_archived: bool = field(default=False, repr=False)

    def __post_init__(self) -> None:
        self._validate_title_and_content(self._title, self._content)

    @staticmethod
    def _validate_title_and_content(title: str, content: str) -> None:
        if not isinstance(title, str) or not isinstance(content, str):
            raise ValueError("Title and content must be strings")
        if title.strip() == "" and content.strip() == "":
            raise ValueError("Empty title and empty content is not allowed for any note")

    @classmethod
    def create(cls, title: str, content: str) -> "Note":
        return cls(
            _id=uuid4(),
            _title=title,
            _content=content,
            _created_at=datetime.now(),
        )

    @property
    def id(self) -> UUID:
        return self._id

    @property
    def title(self) -> str:
        return self._title

    def update_title(self, new_title: str) -> None:
        if self._is_archived:
            raise ValueError("Cannot change title of an archived note")
        self._validate_title_and_content(new_title, self._content)
        self._title = new_title

    @property
    def content(self) -> str:
        return self._content

    def update_content(self, new_content: str) -> None:
        if self._is_archived:
            raise ValueError("Cannot change content of an archived note")
        self._validate_title_and_content(self._title, new_content)
        self._content = new_content

    @property
    def created_at(self) -> datetime:
        return self._created_at

    @property
    def folder_id(self) -> Optional[UUID]:
        return self._folder_id

    def set_folder_id(self, folder_id: Optional[UUID]) -> None:
        if self._is_archived:
            raise ValueError("Cannot change folder of an archived note")
        self._folder_id = folder_id

    @property
    def tag_ids(self) -> list[UUID]:
        return list(self._tag_ids)

    def add_tag(self, tag_id: UUID) -> None:
        if self._is_archived:
            raise ValueError("Cannot add tag to an archived note")
        if tag_id in self._tag_ids:
            raise ValueError("Tag already exists")
        self._tag_ids.append(tag_id)

    def remove_tag(self, tag_id: UUID) -> None:
        if self._is_archived:
            raise ValueError("Cannot remove tag from an archived note")
        if tag_id not in self._tag_ids:
            raise ValueError("Tag not found")
        self._tag_ids.remove(tag_id)

    @property
    def is_favorite(self) -> bool:
        return self._is_favorite

    def mark_as_favorite(self) -> None:
        if self._is_archived:
            raise ValueError("Cannot mark an archived note as favorite")
        if self._is_favorite:
            raise ValueError("Note already marked as favorite")
        self._is_favorite = True

    def unmark_as_favorite(self) -> None:
        if self._is_archived:
            raise ValueError("Cannot unmark an archived note as favorite")
        if not self._is_favorite:
            raise ValueError("Note already unmarked as favorite")
        self._is_favorite = False

    @property
    def is_archived(self) -> bool:
        return self._is_archived

    def archive(self) -> None:
        if self._is_archived:
            raise ValueError("Note already archived")
        self._is_archived = True

    def unarchive(self) -> None:
        if not self._is_archived:
            raise ValueError("Note not archived")
        self._is_archived = False

    def discard_tag_reference(self, tag_id: UUID) -> None:
        """
        Removes a tag reference from this note, ignoring the archived-note state.

        This exists specifically for cascade cleanup when a Tag is deleted
        elsewhere in the system (see the DeleteTag use case). It is not a
        general-purpose edit method and should not be used as a way to modify a
        single archived note.
        """
        if tag_id not in self._tag_ids:
            raise ValueError("Tag not found")
        self._tag_ids.remove(tag_id)
