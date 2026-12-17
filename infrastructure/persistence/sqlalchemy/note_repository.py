from typing import Optional
from uuid import UUID

from sqlalchemy import select

from domain.Note import Note
from infrastructure.persistence.sqlalchemy.database import SQLAlchemyDatabase
from infrastructure.persistence.sqlalchemy.models import NoteModel, NoteTagModel


class SQLAlchemyNoteRepository:
    """
    SQLAlchemy implementation of INoteRepository.
    """

    def __init__(self, database: SQLAlchemyDatabase) -> None:
        self._database = database

    def get_by_uuid(self, note_uuid: UUID) -> Optional[Note]:
        with self._database.read_session() as session:
            model = session.scalar(
                select(NoteModel).where(NoteModel.id == str(note_uuid))
            )
            return self._to_note(model) if model is not None else None

    def get_all(self) -> list[Note]:
        with self._database.read_session() as session:
            models = session.scalars(
                select(NoteModel).order_by(NoteModel.pk)
            ).all()
            return [self._to_note(model) for model in models]

    def get_by_folder_id(self, folder_uuid: UUID) -> list[Note]:
        with self._database.read_session() as session:
            models = session.scalars(
                select(NoteModel)
                .where(NoteModel.folder_id == str(folder_uuid))
                .order_by(NoteModel.pk)
            ).all()
            return [self._to_note(model) for model in models]

    def get_by_tag_id(self, tag_uuid: UUID) -> list[Note]:
        with self._database.read_session() as session:
            models = session.scalars(
                select(NoteModel)
                .where(NoteModel.tag_links.any(NoteTagModel.tag_id == str(tag_uuid)))
                .order_by(NoteModel.pk)
            ).all()
            return [self._to_note(model) for model in models]

    def save(self, note: Note) -> None:
        with self._database.session() as session:
            model = session.scalar(
                select(NoteModel).where(NoteModel.id == str(note.id))
            )
            if model is None:
                model = NoteModel(id=str(note.id))
                session.add(model)

            model.title = note.title
            model.content = note.content
            model.created_at = note.created_at
            model.folder_id = (
                str(note.folder_id) if note.folder_id is not None else None
            )
            model.is_favorite = note.is_favorite
            model.is_archived = note.is_archived
            self._sync_tag_links(model, note)

    @staticmethod
    def _sync_tag_links(model: NoteModel, note: Note) -> None:
        desired_tag_ids = [str(tag_id) for tag_id in note.tag_ids]
        desired_set = set(desired_tag_ids)
        existing_links = {link.tag_id: link for link in model.tag_links}

        for tag_id, link in list(existing_links.items()):
            if tag_id not in desired_set:
                model.tag_links.remove(link)

        for position, tag_id in enumerate(desired_tag_ids):
            link = existing_links.get(tag_id)
            if link is None:
                model.tag_links.append(
                    NoteTagModel(tag_id=tag_id, position=position)
                )
            else:
                link.position = position

    def delete(self, note_uuid: UUID) -> None:
        with self._database.session() as session:
            model = session.scalar(
                select(NoteModel).where(NoteModel.id == str(note_uuid))
            )
            if model is not None:
                session.delete(model)

    @staticmethod
    def _to_note(model: NoteModel) -> Note:
        return Note(
            _id=UUID(model.id),
            _title=model.title,
            _content=model.content,
            _created_at=model.created_at,
            _folder_id=(
                UUID(model.folder_id) if model.folder_id is not None else None
            ),
            _tag_ids=[UUID(link.tag_id) for link in model.tag_links],
            _is_favorite=bool(model.is_favorite),
            _is_archived=bool(model.is_archived),
        )
