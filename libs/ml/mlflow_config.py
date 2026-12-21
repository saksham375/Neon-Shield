"""
MLflow Configuration for Neon-Shield
Sets up experiment tracking and model registry
"""

import mlflow
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

# Paths
BASE_DIR = Path(__file__).parent
MLRUNS_DIR = BASE_DIR / "mlruns"

# MLflow settings
EXPERIMENT_NAME = "neon-shield-ddos-classifier"
TRACKING_URI = f"file:{MLRUNS_DIR}"


def setup_mlflow():
    """Configure MLflow tracking"""
    MLRUNS_DIR.mkdir(parents=True, exist_ok=True)

    mlflow.set_tracking_uri(TRACKING_URI)

    # Create or get experiment
    experiment = mlflow.get_experiment_by_name(EXPERIMENT_NAME)
    if experiment is None:
        experiment_id = mlflow.create_experiment(
            EXPERIMENT_NAME,
            artifact_location=str(MLRUNS_DIR / EXPERIMENT_NAME)
        )
        logger.info(f"Created MLflow experiment: {EXPERIMENT_NAME} (ID: {experiment_id})")
    else:
        logger.info(f"Using existing MLflow experiment: {EXPERIMENT_NAME}")

    mlflow.set_experiment(EXPERIMENT_NAME)


def get_experiment_id() -> str:
    """Get the current experiment ID"""
    experiment = mlflow.get_experiment(EXPERIMENT_NAME)
    return experiment.experiment_id if experiment else None


def list_runs(max_results: int = 10):
    """List recent MLflow runs"""
    setup_mlflow()
    runs = mlflow.search_runs(
        experiment_names=[EXPERIMENT_NAME],
        order_by=["start_time DESC"],
        max_results=max_results
    )
    return runs


if __name__ == "__main__":
    setup_mlflow()
    print(f"MLflow tracking URI: {mlflow.get_tracking_uri()}")
    print(f"Experiment: {EXPERIMENT_NAME}")
    print(f"Experiment ID: {get_experiment_id()}")
