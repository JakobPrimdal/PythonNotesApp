from typing import Optional
from uuid import UUID

from sqlalchemy import select

from domain.Tag import Tag
from infrastructure.persistence.sqlalchemy.database import SQLAlchemyDatabase
from infrastructure.persistence.sqlalchemy.models import TagModel


class SQLAlchemyTagRepository:
    """
    SQLAlchemy implementation of ITagRepository.
    """

    def __init__(self, database: SQLAlchemyDatabase) -> None:
        self._database = database

    def get_by_uuid(self, tag_uuid: UUID) -> Optional[Tag]:
        with self._database.read_session() as session:
            model = session.scalar(
                select(TagModel).where(TagModel.id == str(tag_uuid))
            )
            return self._to_tag(model) if model is not None else None

    def get_all(self) -> list[Tag]:
        with self._database.read_session() as session:
            models = session.scalars(
                select(TagModel).order_by(TagModel.pk)
            ).all()
            return [self._to_tag(model) for model in models]

    def save(self, tag: Tag) -> Optional[Tag]:
        with self._database.session() as session:
            model = session.scalar(
                select(TagModel).where(TagModel.id == str(tag.id))
            )
            if model is None:
                model = TagModel(id=str(tag.id))
                session.add(model)

            model.name = tag.name
        return None

    def delete(self, tag_uuid: UUID) -> Optional[Tag]:
        with self._database.session() as session:
            model = session.scalar(
                select(TagModel).where(TagModel.id == str(tag_uuid))
            )
            if model is not None:
                session.delete(model)
        return None

    @staticmethod
    def _to_tag(model: TagModel) -> Tag:
        return Tag(
            _id=UUID(model.id),
            _name=model.name,
        )
