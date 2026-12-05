from pydantic import BaseModel


class ModelConfig(BaseModel):
    model_id: str
    algorithm: str
    hyperparameters: dict[str, object]


class TrainingPlan(BaseModel):
    selectedModels: list[ModelConfig]