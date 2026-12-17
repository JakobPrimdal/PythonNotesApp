from typing import Optional
from uuid import UUID

from sqlalchemy import select

from domain.Folder import Folder
from infrastructure.persistence.sqlalchemy.database import SQLAlchemyDatabase
from infrastructure.persistence.sqlalchemy.models import FolderModel


class SQLAlchemyFolderRepository:
    """
    SQLAlchemy implementation of IFolderRepository.
    """

    def __init__(self, database: SQLAlchemyDatabase) -> None:
        self._database = database

    def get_by_uuid(self, folder_uuid: UUID) -> Optional[Folder]:
        with self._database.read_session() as session:
            model = session.scalar(
                select(FolderModel).where(FolderModel.id == str(folder_uuid))
            )
            return self._to_folder(model) if model is not None else None

    def get_all(self) -> list[Folder]:
        with self._database.read_session() as session:
            models = session.scalars(
                select(FolderModel).order_by(FolderModel.pk)
            ).all()
            return [self._to_folder(model) for model in models]

    def save(self, folder: Folder) -> None:
        with self._database.session() as session:
            model = session.scalar(
                select(FolderModel).where(FolderModel.id == str(folder.id))
            )
            if model is None:
                model = FolderModel(id=str(folder.id))
                session.add(model)

            model.name = folder.name
            model.created_at = folder.created_at

    def delete(self, folder_uuid: UUID) -> None:
        with self._database.session() as session:
            model = session.scalar(
                select(FolderModel).where(FolderModel.id == str(folder_uuid))
            )
            if model is not None:
                session.delete(model)

    @staticmethod
    def _to_folder(model: FolderModel) -> Folder:
        return Folder(
            _id=UUID(model.id),
            _name=model.name,
            _created_at=model.created_at,
        )
