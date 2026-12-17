from uuid import UUID

from domain.interfaces.INoteRepository import INoteRepository
from domain.Note import Note


class GetNotesByTag:
    """
    Use case: To retrieve all notes that have a specific tag
    """

    def __init__(self, note_repository: INoteRepository) -> None:
        self._note_repository = note_repository

    def execute(self, tag_uuid: UUID) -> list[Note]:
        return self._note_repository.get_by_tag_id(tag_uuid)
