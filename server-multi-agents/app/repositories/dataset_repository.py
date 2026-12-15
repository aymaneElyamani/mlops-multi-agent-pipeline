# Database queries for user datasets.

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.db.models import Dataset


class DatasetRepository:
    def __init__(self, db: Session) -> None:
        self._db = db

    def create(
        self,
        *,
        dataset_id: str,
        user_id: int,
        filename: str,
        dataset_ref: str,
        size_bytes: int,
    ) -> Dataset:
        dataset = Dataset(
            id=dataset_id,
            user_id=user_id,
            filename=filename,
            dataset_ref=dataset_ref,
            size_bytes=size_bytes,
        )
        self._db.add(dataset)
        self._db.commit()
        self._db.refresh(dataset)
        return dataset

    def get_by_id_for_user(self, dataset_id: str, user_id: int) -> Dataset | None:
        return self._db.scalar(
            select(Dataset).where(Dataset.id == dataset_id, Dataset.user_id == user_id)
        )

    def get_by_ref_for_user(self, dataset_ref: str, user_id: int) -> Dataset | None:
        return self._db.scalar(
            select(Dataset).where(
                Dataset.dataset_ref == dataset_ref,
                Dataset.user_id == user_id,
            )
        )

    def list_by_user(self, user_id: int) -> list[Dataset]:
        return list(
            self._db.scalars(
                select(Dataset)
                .where(Dataset.user_id == user_id)
                .order_by(desc(Dataset.created_at))
            )
        )

    def delete(self, dataset: Dataset) -> None:
        self._db.delete(dataset)
        self._db.commit()
