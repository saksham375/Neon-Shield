"""
ML API Routes
Endpoints for ML model status, training history, and predictions
"""

from fastapi import APIRouter, HTTPException
from typing import Dict, Any, List, Optional
from datetime import datetime
import json
from pathlib import Path

router = APIRouter(prefix="/api/ml", tags=["ml"])

# Paths
BASE_DIR = Path(__file__).parent.parent.parent
ML_DIR = BASE_DIR / "libs" / "ml"
MODEL_DIR = ML_DIR / "models"
MLRUNS_DIR = ML_DIR / "mlruns"


@router.get("/model-status")
async def get_model_status(model_manager=None):
    """Get current ML model status"""
    if model_manager:
        return model_manager.get_model_status()

    # Fallback: read from file
    report_path = MODEL_DIR / "training_report.json"
    if report_path.exists():
        with open(report_path) as f:
            report = json.load(f)
        return {
            "production": {
                "version": "v1",
                "last_trained": report.get("history", {}).get("timestamp"),
                "test_f1": report.get("test_results", {}).get("test_f1"),
                "test_accuracy": report.get("test_results", {}).get("test_accuracy")
            },
            "shadow": None,
            "promotion_history": []
        }

    return {
        "production": None,
        "shadow": None,
        "message": "No trained model found. Run training pipeline first."
    }


@router.get("/training-history")
async def get_training_history(max_results: int = 20):
    """Get list of all MLflow training runs"""
    try:
        import mlflow
        from libs.ml.mlflow_config import setup_mlflow, EXPERIMENT_NAME

        setup_mlflow()

        runs = mlflow.search_runs(
            experiment_names=[EXPERIMENT_NAME],
            order_by=["start_time DESC"],
            max_results=max_results
        )

        if runs.empty:
            return {"runs": [], "count": 0}

        # Convert to list of dicts
        run_list = []
        for _, row in runs.iterrows():
            run_list.append({
                "run_id": row.get("run_id"),
                "run_name": row.get("run_name"),
                "start_time": row.get("start_time").isoformat() if row.get("start_time") else None,
                "status": row.get("status"),
                "metrics": {
                    "val_f1": row.get("metrics.val_f1"),
                    "test_f1": row.get("metrics.test_f1"),
                    "test_accuracy": row.get("metrics.test_accuracy"),
                    "test_precision": row.get("metrics.test_precision"),
                    "test_recall": row.get("metrics.test_recall")
                },
                "params": {
                    "n_estimators": row.get("params.n_estimators"),
                    "max_depth": row.get("params.max_depth"),
                    "learning_rate": row.get("params.learning_rate")
                }
            })

        return {"runs": run_list, "count": len(run_list)}

    except Exception as e:
        return {"runs": [], "count": 0, "error": str(e)}


@router.get("/confusion-matrix/{run_id}")
async def get_confusion_matrix(run_id: str):
    """Get confusion matrix for a specific run"""
    # Try to load from artifacts
    artifact_path = MLRUNS_DIR / run_id / "artifacts" / "confusion_matrix.json"

    if artifact_path.exists():
        with open(artifact_path) as f:
            cm = json.load(f)
        return {
            "run_id": run_id,
            "confusion_matrix": cm,
            "class_names": ["udp_flood", "syn_flood", "http_flood", "unknown"]
        }

    # Generate from training report
    report_path = MODEL_DIR / "training_report.json"
    if report_path.exists():
        with open(report_path) as f:
            report = json.load(f)
        return {
            "run_id": run_id,
            "confusion_matrix": report.get("test_results", {}).get("confusion_matrix"),
            "class_names": ["udp_flood", "syn_flood", "http_flood", "unknown"]
        }

    raise HTTPException(status_code=404, detail="Confusion matrix not found")


@router.get("/feature-importance/{run_id}")
async def get_feature_importance(run_id: str):
    """Get feature importance for a specific run"""
    feature_names = [
        "packet_rate", "avg_packet_size", "syn_ack_ratio", "unique_ports",
        "protocol_tcp", "protocol_udp", "ip_reputation_score",
        "request_frequency", "user_agent_entropy"
    ]

    # Try to load from training report
    report_path = MODEL_DIR / "training_report.json"
    if report_path.exists():
        with open(report_path) as f:
            report = json.load(f)

        importance = report.get("history", {}).get("feature_importance", {})
        if importance:
            return {
                "run_id": run_id,
                "feature_importance": [
                    {"name": name, "importance": importance.get(name, 0)}
                    for name in feature_names
                ]
            }

    return {
        "run_id": run_id,
        "feature_importance": [
            {"name": name, "importance": 0.1}
            for name in feature_names
        ]
    }


@router.get("/prediction-comparison")
async def get_prediction_comparison(model_manager=None, last_n: int = 100):
    """Get production vs shadow prediction comparison"""
    if model_manager:
        return {
            "predictions": model_manager.get_prediction_comparison(last_n),
            "count": min(last_n, len(model_manager.prediction_log))
        }

    return {"predictions": [], "count": 0}


@router.post("/shadow/promote")
async def promote_shadow_model(model_manager=None):
    """Manually promote shadow model to production"""
    if not model_manager:
        raise HTTPException(status_code=503, detail="Model manager not available")

    if not model_manager.shadow_model:
        raise HTTPException(status_code=400, detail="No shadow model available")

    model_manager._promote_shadow()
    return {"status": "promoted", "model_status": model_manager.get_model_status()}


@router.get("/proxy-labeling/stats")
async def get_proxy_labeling_stats(proxy_labeler=None):
    """Get proxy labeling statistics"""
    if proxy_labeler:
        return proxy_labeler.get_stats()

    return {
        "running": False,
        "labeled_count": 0,
        "message": "Proxy labeler not initialized"
    }
