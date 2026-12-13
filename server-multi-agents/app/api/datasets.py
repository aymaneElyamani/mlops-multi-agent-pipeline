# Dataset routes to upload, list, and delete CSV files for the logged-in user.

from fastapi import APIRouter, Depends, File, Response, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencies import get_current_user
from app.api.schemas import DatasetResponse
from app.db.models import User
from app.db.session import get_db
from app.services.dataset_service import DatasetService

router = APIRouter(prefix="/datasets", tags=["datasets"])


@router.post("/upload", response_model=DatasetResponse, status_code=201)
async def upload_dataset(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> DatasetResponse:
    content = await file.read()
    dataset = DatasetService(db).upload_csv(current_user, file.filename or "", content)
    return DatasetResponse.model_validate(dataset)


@router.get("", response_model=list[DatasetResponse])
def list_datasets(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[DatasetResponse]:
    datasets = DatasetService(db).list_for_user(current_user)
    return [DatasetResponse.model_validate(item) for item in datasets]


@router.delete("/{dataset_id}", status_code=204)
def delete_dataset(
    dataset_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    DatasetService(db).delete_for_user(current_user, dataset_id)
    return Response(status_code=204)
