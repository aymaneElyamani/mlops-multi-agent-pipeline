# Public model serving routes for deployed pipeline templates and predictions.

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.schemas import PredictionRequest, PredictionResponse, ServedModelInfo
from app.db.session import get_db
from app.services.serving_service import ServingService

router = APIRouter(prefix="/serve", tags=["serving"])


@router.get("/{run_id}", response_model=ServedModelInfo)
def get_served_model_info(
    run_id: str,
    db: Session = Depends(get_db),
) -> ServedModelInfo:
    return ServingService(db).get_model_info(run_id)


@router.post("/{run_id}/predict", response_model=PredictionResponse)
def predict_with_served_model(
    run_id: str,
    request: PredictionRequest,
    db: Session = Depends(get_db),
) -> PredictionResponse:
    return ServingService(db).predict(run_id, request)
