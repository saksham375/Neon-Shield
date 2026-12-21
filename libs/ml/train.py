"""
Neon-Shield ML Training Pipeline
XGBoost Multi-class Classifier with Optuna Hyperparameter Tuning
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import (
    classification_report, confusion_matrix, f1_score,
    precision_score, recall_score, accuracy_score
)
from sklearn.preprocessing import StandardScaler
import xgboost as xgb
import joblib
import optuna
from optuna.samplers import TPESampler
import mlflow
import mlflow.xgboost
import mlflow.sklearn
from pathlib import Path
import logging
import json
import yaml
from datetime import datetime
from typing import Dict, Any, Optional, Tuple

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Paths
BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data" / "processed"
MODEL_DIR = BASE_DIR / "models"
CONFIG_DIR = BASE_DIR / "config"

# Default training config
DEFAULT_CONFIG = {
    "n_trials": 50,           # Optuna trials for hyperparameter search
    "cv_folds": 5,            # Cross-validation folds
    "early_stopping_rounds": 20,
    "test_size": 0.15,
    "random_state": 42,
    "target_f1": 0.95,
    "xgboost_params": {
        "objective": "multi:softprob",
        "eval_metric": "mlogloss",
        "use_label_encoder": False,
        "random_state": 42,
        "tree_method": "hist",
        "n_jobs": -1,
    }
}

CLASS_NAMES = ["udp_flood", "syn_flood", "http_flood", "unknown"]
FEATURE_NAMES = [
    "packet_rate", "avg_packet_size", "syn_ack_ratio", "unique_ports",
    "protocol_tcp", "protocol_udp", "ip_reputation_score",
    "request_frequency", "user_agent_entropy"
]


class AttackClassifier:
    """XGBoost classifier for DDoS attack classification"""

    def __init__(self, n_classes: int = 4, config: Dict = None):
        self.n_classes = n_classes
        self.config = config or DEFAULT_CONFIG
        self.model = None
        self.scaler = StandardScaler()
        self.best_params = None
        self.training_history = []

    def load_processed_data(self) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """Load preprocessed data from parquet files"""
        train_path = DATA_DIR / "train.parquet"
        val_path = DATA_DIR / "val.parquet"
        test_path = DATA_DIR / "test.parquet"

        if not all(p.exists() for p in [train_path, val_path, test_path]):
            logger.error("Processed data not found. Run preprocess.py first.")
            raise FileNotFoundError("Processed data files missing")

        train = pd.read_parquet(train_path)
        val = pd.read_parquet(val_path)
        test = pd.read_parquet(test_path)

        logger.info(f"Loaded data: train={len(train)}, val={len(val)}, test={len(test)}")
        return train, val, test

    def prepare_features(self, df: pd.DataFrame) -> Tuple[np.ndarray, np.ndarray]:
        """Extract features and labels from dataframe"""
        X = df[FEATURE_NAMES].values
        y = df["label"].values.astype(int)
        return X, y

    def objective(self, trial: optuna.Trial, X: np.ndarray, y: np.ndarray) -> float:
        """Optuna objective function for hyperparameter search"""
        params = {
            "n_estimators": trial.suggest_int("n_estimators", 50, 500),
            "max_depth": trial.suggest_int("max_depth", 3, 12),
            "learning_rate": trial.suggest_float("learning_rate", 0.01, 0.3, log=True),
            "subsample": trial.suggest_float("subsample", 0.6, 1.0),
            "colsample_bytree": trial.suggest_float("colsample_bytree", 0.6, 1.0),
            "min_child_weight": trial.suggest_int("min_child_weight", 1, 10),
            "gamma": trial.suggest_float("gamma", 0, 5),
            "reg_alpha": trial.suggest_float("reg_alpha", 0, 10),
            "reg_lambda": trial.suggest_float("reg_lambda", 0, 10),
            **self.config["xgboost_params"]
        }

        model = xgb.XGBClassifier(**params)

        # Scale features
        X_scaled = self.scaler.fit_transform(X)

        # Cross-validation
        cv_scores = cross_val_score(
            model, X_scaled, y,
            cv=self.config["cv_folds"],
            scoring="f1_weighted",
            n_jobs=-1
        )

        return cv_scores.mean()

    def hyperparameter_search(
        self,
        X_train: np.ndarray,
        y_train: np.ndarray
    ) -> Dict[str, Any]:
        """Run Optuna hyperparameter search"""
        logger.info(f"Starting hyperparameter search ({self.config['n_trials']} trials)...")

        study = optuna.create_study(
            direction="maximize",
            sampler=TPESampler(seed=self.config["random_state"])
        )

        study.optimize(
            lambda trial: self.objective(trial, X_train, y_train),
            n_trials=self.config["n_trials"],
            show_progress_bar=True
        )

        self.best_params = study.best_params
        logger.info(f"Best CV F1: {study.best_value:.4f}")
        logger.info(f"Best params: {self.best_params}")

        return self.best_params

    def train(self, train_df: pd.DataFrame, val_df: pd.DataFrame) -> Dict[str, Any]:
        """Train the XGBoost classifier"""
        logger.info("Starting model training...")

        # Prepare data
        X_train, y_train = self.prepare_features(train_df)
        X_val, y_val = self.prepare_features(val_df)

        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)

        # Run hyperparameter search
        best_params = self.hyperparameter_search(X_train_scaled, y_train)

        # Train final model with best params
        logger.info("Training final model with best parameters...")
        self.model = xgb.XGBClassifier(
            **best_params,
            **self.config["xgboost_params"]
        )

        self.model.fit(
            X_train_scaled,
            y_train,
            eval_set=[(X_val_scaled, y_val)],
            verbose=False
        )

        # Evaluate on validation set
        y_val_pred = self.model.predict(X_val_scaled)
        val_report = classification_report(
            y_val, y_val_pred,
            target_names=CLASS_NAMES,
            output_dict=True
        )

        val_f1 = f1_score(y_val, y_val_pred, average="weighted")
        logger.info(f"Validation F1-Score: {val_f1:.4f}")

        # Training history
        history = {
            "timestamp": datetime.utcnow().isoformat(),
            "best_params": best_params,
            "val_f1": float(val_f1),
            "val_report": val_report,
            "n_train_samples": len(X_train),
            "n_val_samples": len(X_val),
            "feature_importance": dict(zip(
                FEATURE_NAMES,
                self.model.feature_importances_.tolist()
            ))
        }

        self.training_history.append(history)
        return history

    def evaluate(self, test_df: pd.DataFrame) -> Dict[str, Any]:
        """Evaluate model on test set"""
        if self.model is None:
            raise RuntimeError("Model not trained. Call train() first.")

        logger.info("Evaluating on test set...")

        X_test, y_test = self.prepare_features(test_df)
        X_test_scaled = self.scaler.transform(X_test)

        y_pred = self.model.predict(X_test_scaled)

        # Metrics
        test_f1 = f1_score(y_test, y_pred, average="weighted")
        test_precision = precision_score(y_test, y_pred, average="weighted")
        test_recall = recall_score(y_test, y_pred, average="weighted")
        test_accuracy = accuracy_score(y_test, y_pred)

        report = classification_report(
            y_test, y_pred,
            target_names=CLASS_NAMES,
            output_dict=True
        )

        cm = confusion_matrix(y_test, y_pred)

        results = {
            "test_f1": float(test_f1),
            "test_precision": float(test_precision),
            "test_recall": float(test_recall),
            "test_accuracy": float(test_accuracy),
            "classification_report": report,
            "confusion_matrix": cm.tolist(),
            "per_class_f1": {
                CLASS_NAMES[i]: float(f1_score(y_test, y_pred, average=None)[i])
                for i in range(self.n_classes)
            }
        }

        logger.info(f"Test F1-Score: {test_f1:.4f}")
        logger.info(f"Test Accuracy: {test_accuracy:.4f}")

        return results

    def save(self, model_path: str = None, scaler_path: str = None):
        """Save model and scaler to disk"""
        MODEL_DIR.mkdir(parents=True, exist_ok=True)

        model_path = model_path or str(MODEL_DIR / "xgboost_v1.pkl")
        scaler_path = scaler_path or str(MODEL_DIR / "scaler.pkl")

        joblib.dump(self.model, model_path)
        logger.info(f"Model saved to {model_path}")

        joblib.dump(self.scaler, scaler_path)
        logger.info(f"Scaler saved to {scaler_path}")

    def log_to_mlflow(self, history: Dict, test_results: Dict, run_name: str = None):
        """Log training metrics and model to MLflow"""
        run_name = run_name or f"run_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"

        # Save training report to disk
        report_path = MODEL_DIR / "training_report.json"
        full_report = {
            "history": history,
            "test_results": test_results,
            "run_name": run_name
        }
        with open(report_path, "w") as f:
            json.dump(full_report, f, indent=2)
        logger.info(f"Training report saved to {report_path}")

        # Save confusion matrix
        cm_path = MODEL_DIR / "confusion_matrix.json"
        with open(cm_path, "w") as f:
            json.dump(test_results["confusion_matrix"], f)

        # Try MLflow logging (non-critical)
        try:
            mlruns_dir = BASE_DIR / "mlruns"
            mlruns_dir.mkdir(parents=True, exist_ok=True)
            mlflow.set_tracking_uri(f"file:{mlruns_dir}")

            experiment_name = "neon-shield-ddos-classifier"
            experiment = mlflow.get_experiment_by_name(experiment_name)
            if experiment is None:
                experiment_id = mlflow.create_experiment(
                    experiment_name,
                    artifact_location=str(mlruns_dir / experiment_name)
                )
            else:
                experiment_id = experiment.experiment_id

            mlflow.set_experiment(experiment_name)

            run = mlflow.start_run(run_name=run_name)
            try:
                mlflow.log_params(history["best_params"])
                mlflow.log_param("model_type", "XGBoost")
                mlflow.log_param("n_classes", self.n_classes)
                mlflow.log_param("n_features", len(FEATURE_NAMES))
                mlflow.log_param("n_train_samples", history["n_train_samples"])
                mlflow.log_param("n_val_samples", history["n_val_samples"])

                mlflow.log_metric("val_f1", history["val_f1"])
                mlflow.log_metric("test_f1", test_results["test_f1"])
                mlflow.log_metric("test_precision", test_results["test_precision"])
                mlflow.log_metric("test_recall", test_results["test_recall"])
                mlflow.log_metric("test_accuracy", test_results["test_accuracy"])

                for feat, imp in history["feature_importance"].items():
                    mlflow.log_metric(f"importance_{feat}", imp)

                mlflow.log_artifact(str(cm_path))
                mlflow.xgboost.log_model(self.model, "model")
                mlflow.log_artifact(str(MODEL_DIR / "scaler.pkl"))

                run_id = run.info.run_id
                logger.info(f"MLflow run logged: {run_id}")
            finally:
                mlflow.end_run()

            return run_id

        except Exception as e:
            logger.warning(f"MLflow logging failed (non-critical): {e}")
            return "local-only"


def main():
    """Main training pipeline"""
    logger.info("=" * 60)
    logger.info("Neon-Shield ML Training Pipeline v3.0")
    logger.info("=" * 60)

    # Load config
    config_path = CONFIG_DIR / "training_config.yaml"
    if config_path.exists():
        with open(config_path) as f:
            raw_config = yaml.safe_load(f)
        # Flatten nested config for AttackClassifier
        config = {
            "n_trials": raw_config.get("training", {}).get("n_trials", 50),
            "cv_folds": raw_config.get("training", {}).get("cv_folds", 5),
            "early_stopping_rounds": raw_config.get("training", {}).get("early_stopping_rounds", 20),
            "test_size": raw_config.get("training", {}).get("test_size", 0.15),
            "random_state": raw_config.get("training", {}).get("random_state", 42),
            "target_f1": raw_config.get("training", {}).get("target_f1", 0.95),
            "xgboost_params": raw_config.get("xgboost", {}),
        }
        logger.info(f"Loaded config from {config_path}")
    else:
        config = DEFAULT_CONFIG
        logger.info("Using default config")

    # Initialize classifier
    classifier = AttackClassifier(config=config)

    # Load processed data
    train_df, val_df, test_df = classifier.load_processed_data()

    # Train model
    history = classifier.train(train_df, val_df)

    # Evaluate on test set
    test_results = classifier.evaluate(test_df)

    # Save model
    classifier.save()

    # Log to MLflow
    run_id = classifier.log_to_mlflow(history, test_results)

    # Print summary
    logger.info("=" * 60)
    logger.info("Training Summary")
    logger.info("=" * 60)
    logger.info(f"Validation F1: {history['val_f1']:.4f}")
    logger.info(f"Test F1: {test_results['test_f1']:.4f}")
    logger.info(f"Test Accuracy: {test_results['test_accuracy']:.4f}")
    logger.info(f"MLflow Run ID: {run_id}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
