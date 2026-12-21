"""
CIC-DDoS2019 Data Preprocessor
Converts raw CICFlowMeter CSVs into ML-ready features
"""

import pandas as pd
import numpy as np
from pathlib import Path
from typing import Tuple, Dict, List
import logging
import json
from datetime import datetime

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

DATA_DIR = Path(__file__).parent / "raw"
PROCESSED_DIR = Path(__file__).parent / "processed"

# CIC-DDoS2019 label mapping to our 4 classes
LABEL_MAPPING = {
    # UDP-based attacks → udp_flood (0)
    "DrDoS_UDP": 0,
    "DrDoS_DNS": 0,
    "DrDoS_NTP": 0,
    "DrDoS_SNMP": 0,
    "DrDoS_MSSQL": 0,
    "DrDoS_LDAP": 0,
    "TFTP": 0,
    "UDP-lag": 0,

    # SYN-based attacks → syn_flood (1)
    "SYN": 1,
    "NetBIOS": 1,

    # HTTP/App-layer attacks → http_flood (2)
    "MSSQL": 2,
    "LDAP": 2,
    "UDP": 2,
    "Portmap": 2,

    # Benign / Unknown → unknown (3)
    "BENIGN": 3,
    "Infiltration": 3,
    "Heartbleed": 3,
}

# Our 9 ML features (derived from CICFlowMeter columns)
FEATURE_COLUMNS = {
    # Feature name: (CICFlowMeter columns to use, transformation)
    "packet_rate": (["Flow Packets/s"], "direct"),
    "avg_packet_size": (["Avg Packet Size", "Packet Length Mean"], "direct_or_mean"),
    "syn_ack_ratio": (["SYN Flag Count", "ACK Flag Count"], "ratio"),
    "unique_ports": (["Destination Port"], "nunique_estimate"),
    "protocol_tcp": (["Protocol"], "is_tcp"),
    "protocol_udp": (["Protocol"], "is_udp"),
    "ip_reputation_score": (["Flow Duration", "Total Fwd Packets"], "derived_reputation"),
    "request_frequency": (["Flow Packets/s", "Total Fwd Packets"], "derived_frequency"),
    "user_agent_entropy": (["Fwd Packet Length Mean", "Bwd Packet Length Mean"], "derived_entropy"),
}

# Feature names in output
ML_FEATURE_NAMES = list(FEATURE_COLUMNS.keys())


def load_raw_data(data_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Load all CSV files from the raw data directory"""
    csv_files = list(data_dir.glob("*.csv"))

    if not csv_files:
        logger.error(f"No CSV files found in {data_dir}")
        return pd.DataFrame()

    logger.info(f"Found {len(csv_files)} CSV files")

    dfs = []
    for csv_file in csv_files:
        try:
            logger.info(f"Loading: {csv_file.name}")
            df = pd.read_csv(csv_file, low_memory=False, nrows=500000)  # Limit for memory
            dfs.append(df)
        except Exception as e:
            logger.error(f"Failed to load {csv_file}: {e}")

    if not dfs:
        return pd.DataFrame()

    combined = pd.concat(dfs, ignore_index=True)
    logger.info(f"Loaded {len(combined)} total records")
    return combined


def clean_data(df: pd.DataFrame) -> pd.DataFrame:
    """Clean the raw CICFlowMeter data"""
    logger.info("Cleaning data...")

    # Remove rows with NaN/Inf in critical columns
    critical_cols = ["Flow Duration", "Flow Packets/s", "Flow Bytes/s",
                     "Total Fwd Packets", "Total Bwd Packets"]
    existing_cols = [c for c in critical_cols if c in df.columns]

    df = df.replace([np.inf, -np.inf], np.nan)
    df = df.dropna(subset=existing_cols)

    # Remove negative values where impossible
    for col in ["Flow Duration", "Total Fwd Packets", "Total Bwd Packets",
                "Flow Packets/s", "Flow Bytes/s"]:
        if col in df.columns:
            df[col] = df[col].clip(lower=0)

    # Cap extreme outliers (99.9th percentile)
    for col in ["Flow Duration", "Flow Packets/s", "Flow Bytes/s"]:
        if col in df.columns:
            cap = df[col].quantile(0.999)
            df[col] = df[col].clip(upper=cap)

    logger.info(f"After cleaning: {len(df)} records")
    return df


def extract_ml_features(df: pd.DataFrame) -> pd.DataFrame:
    """Extract our 9 ML features from CICFlowMeter columns"""
    logger.info("Extracting ML features...")

    ml_df = pd.DataFrame(index=df.index)

    # Feature 1: packet_rate
    if "Flow Packets/s" in df.columns:
        ml_df["packet_rate"] = df["Flow Packets/s"].clip(lower=0)
    else:
        ml_df["packet_rate"] = 0

    # Feature 2: avg_packet_size
    if "Avg Packet Size" in df.columns:
        ml_df["avg_packet_size"] = df["Avg Packet Size"]
    elif "Packet Length Mean" in df.columns:
        ml_df["avg_packet_size"] = df["Packet Length Mean"]
    else:
        ml_df["avg_packet_size"] = 0

    # Feature 3: syn_ack_ratio
    if "SYN Flag Count" in df.columns and "ACK Flag Count" in df.columns:
        total_flags = df["SYN Flag Count"] + df["ACK Flag Count"]
        ml_df["syn_ack_ratio"] = np.where(
            total_flags > 0,
            df["SYN Flag Count"] / total_flags,
            0.5
        )
    else:
        ml_df["syn_ack_ratio"] = 0.5

    # Feature 4: unique_ports (approximate from Destination Port)
    if "Destination Port" in df.columns:
        # Group by source IP to count unique destination ports
        ml_df["unique_ports"] = 1  # Will be refined with grouping
    else:
        ml_df["unique_ports"] = 1

    # Feature 5: protocol_tcp
    if "Protocol" in df.columns:
        ml_df["protocol_tcp"] = (df["Protocol"] == 6).astype(int)  # TCP = 6
    else:
        ml_df["protocol_tcp"] = 1

    # Feature 6: protocol_udp
    if "Protocol" in df.columns:
        ml_df["protocol_udp"] = (df["Protocol"] == 17).astype(int)  # UDP = 17
    else:
        ml_df["protocol_udp"] = 0

    # Feature 7: ip_reputation_score (derived from flow behavior)
    if all(c in df.columns for c in ["Flow Duration", "Total Fwd Packets"]):
        duration = df["Flow Duration"].clip(lower=1)
        packets = df["Total Fwd Packets"].clip(lower=1)
        # High packet rate with short duration = suspicious
        ml_df["ip_reputation_score"] = np.clip(
            (packets / duration * 1000) / 100, 0, 1
        )
    else:
        ml_df["ip_reputation_score"] = 0.5

    # Feature 8: request_frequency
    if "Flow Packets/s" in df.columns and "Total Fwd Packets" in df.columns:
        ml_df["request_frequency"] = df["Total Fwd Packets"]
    else:
        ml_df["request_frequency"] = 0

    # Feature 9: user_agent_entropy (derived from packet size distribution)
    if all(c in df.columns for c in ["Fwd Packet Length Mean", "Bwd Packet Length Mean"]):
        fwd_mean = df["Fwd Packet Length Mean"].fillna(0)
        bwd_mean = df["Bwd Packet Length Mean"].fillna(0)
        # Entropy-like measure from bidirectional traffic
        total = fwd_mean + bwd_mean + 1
        ratio = fwd_mean / total
        ml_df["user_agent_entropy"] = -(
            ratio * np.log2(ratio + 1e-10) +
            (1 - ratio) * np.log2(1 - ratio + 1e-10)
        )
    else:
        ml_df["user_agent_entropy"] = 2.0

    return ml_df


def map_labels(df: pd.DataFrame) -> pd.DataFrame:
    """Map CIC-DDoS2019 labels to our 4-class system"""
    logger.info("Mapping labels...")

    if "Label" in df.columns:
        df["label"] = df["Label"].map(LABEL_MAPPING)
        # Handle unmapped labels
        df["label"] = df["label"].fillna(3)  # Default to unknown
    else:
        df["label"] = 3  # All unknown

    # Log label distribution
    label_counts = df["label"].value_counts()
    label_names = {0: "udp_flood", 1: "syn_flood", 2: "http_flood", 3: "unknown"}
    logger.info("Label distribution:")
    for label, count in label_counts.items():
        logger.info(f"  {label_names.get(label, label)}: {count}")

    return df


def split_data(
    ml_df: pd.DataFrame,
    train_ratio: float = 0.7,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split data into train/val/test sets"""
    logger.info("Splitting data...")

    # Shuffle
    ml_df = ml_df.sample(frac=1, random_state=42).reset_index(drop=True)

    n = len(ml_df)
    train_end = int(n * train_ratio)
    val_end = int(n * (train_ratio + val_ratio))

    train = ml_df.iloc[:train_end]
    val = ml_df.iloc[train_end:val_end]
    test = ml_df.iloc[val_end:]

    logger.info(f"Train: {len(train)}, Val: {len(val)}, Test: {len(test)}")
    return train, val, test


def save_processed(
    train: pd.DataFrame,
    val: pd.DataFrame,
    test: pd.DataFrame,
    output_dir: Path = PROCESSED_DIR
):
    """Save processed data as parquet files"""
    output_dir.mkdir(parents=True, exist_ok=True)

    train_path = output_dir / "train.parquet"
    val_path = output_dir / "val.parquet"
    test_path = output_dir / "test.parquet"

    train.to_parquet(train_path, index=False)
    val.to_parquet(val_path, index=False)
    test.to_parquet(test_path, index=False)

    # Save metadata
    metadata = {
        "timestamp": datetime.utcnow().isoformat(),
        "n_features": len(ML_FEATURE_NAMES),
        "feature_names": ML_FEATURE_NAMES,
        "n_classes": 4,
        "class_names": ["udp_flood", "syn_flood", "http_flood", "unknown"],
        "train_samples": len(train),
        "val_samples": len(val),
        "test_samples": len(test),
        "label_distribution": {
            "train": train["label"].value_counts().to_dict(),
            "val": val["label"].value_counts().to_dict(),
            "test": test["label"].value_counts().to_dict(),
        }
    }

    metadata_path = output_dir / "metadata.json"
    with open(metadata_path, "w") as f:
        json.dump(metadata, f, indent=2)

    logger.info(f"Saved processed data to {output_dir}")
    logger.info(f"  Train: {train_path}")
    logger.info(f"  Val: {val_path}")
    logger.info(f"  Test: {test_path}")
    logger.info(f"  Metadata: {metadata_path}")


def preprocess_pipeline():
    """Complete preprocessing pipeline"""
    logger.info("=" * 60)
    logger.info("CIC-DDoS2019 Preprocessing Pipeline")
    logger.info("=" * 60)

    # Step 1: Load raw data
    raw_df = load_raw_data()
    if raw_df.empty:
        logger.error("No data loaded. Run download.py first.")
        return

    # Step 2: Clean data
    clean_df = clean_data(raw_df)

    # Step 3: Extract ML features
    ml_features = extract_ml_features(clean_df)

    # Step 4: Add labels
    clean_df = map_labels(clean_df)
    ml_features["label"] = clean_df["label"]
    ml_features[ML_FEATURE_NAMES] = ml_features[ML_FEATURE_NAMES].fillna(0)

    # Step 5: Split data
    train, val, test = split_data(ml_features)

    # Step 6: Save processed data
    save_processed(train, val, test)

    logger.info("=" * 60)
    logger.info("Preprocessing complete!")
    logger.info("=" * 60)


if __name__ == "__main__":
    preprocess_pipeline()
