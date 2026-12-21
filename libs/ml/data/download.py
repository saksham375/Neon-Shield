"""
CIC-DDoS2019 Dataset Downloader
Downloads and extracts the CIC-DDoS2019 dataset for training
"""

import os
import sys
import hashlib
import urllib.request
import zipfile
import gzip
import shutil
from pathlib import Path
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Dataset URLs (Canadian Institute for Cybersecurity)
# Note: These are direct links. If they expire, download manually from:
# https://www.unb.ca/cic/datasets/ddos-2019.html
DATASET_URLS = {
    "Friday-03-03-2018_TrafficForML_CICFlowMeter.csv.gz": (
        "https://stafford.cs.unb.ca/projects/dfw/ddos-2017/CICDDoS2017_dataset/"
        "Friday-03-03-2018_TrafficForML_CICFlowMeter.csv.gz"
    ),
    "Friday-16-02-2018_TrafficForML_CICFlowMeter.csv.gz": (
        "https://stafford.cs.unb.ca/projects/dfw/ddos-2017/CICDDoS2017_dataset/"
        "Friday-16-02-2018_TrafficForML_CICFlowMeter.csv.gz"
    ),
    "Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv.gz": (
        "https://stafford.cs.unb.ca/projects/dfw/ddos-2017/CICDDoS2017_dataset/"
        "Thursday-01-03-2018_TrafficForML_CICFlowMeter.csv.gz"
    ),
    "Wednesday-14-02-2018_TrafficForML_CICFlowMeter.csv.gz": (
        "https://stafford.cs.unb.ca/projects/dfw/ddos-2017/CICDDoS2017_dataset/"
        "Wednesday-14-02-2018_TrafficForML_CICFlowMeter.csv.gz"
    ),
}

# Alternative: Use a preprocessed smaller dataset for quick start
# This is a synthetic representation mimicking CIC-DDoS2019 features
QUICK_START_URL = None  # Set to URL if you have a pre-processed file

DATA_DIR = Path(__file__).parent / "raw"
PROCESSED_DIR = Path(__file__).parent / "processed"


def download_file(url: str, dest: Path, expected_hash: str = None) -> bool:
    """Download a file with progress indicator"""
    try:
        logger.info(f"Downloading: {url}")

        def progress_hook(block_num, block_size, total_size):
            downloaded = block_num * block_size
            if total_size > 0:
                percent = min(100, (downloaded / total_size) * 100)
                print(f"\rProgress: {percent:.1f}%", end="", flush=True)

        urllib.request.urlretrieve(url, str(dest), reporthook=progress_hook)
        print()  # New line after progress

        # Verify hash if provided
        if expected_hash:
            file_hash = hashlib.md5(open(dest, "rb").read()).hexdigest()
            if file_hash != expected_hash:
                logger.error(f"Hash mismatch: {file_hash} != {expected_hash}")
                return False

        logger.info(f"Downloaded: {dest}")
        return True

    except Exception as e:
        logger.error(f"Failed to download {url}: {e}")
        return False


def extract_gzip(gz_path: Path, output_path: Path) -> bool:
    """Extract a .gz file"""
    try:
        logger.info(f"Extracting: {gz_path}")
        with gzip.open(str(gz_path), "rb") as f_in:
            with open(str(output_path), "wb") as f_out:
                shutil.copyfileobj(f_in, f_out)
        logger.info(f"Extracted to: {output_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to extract {gz_path}: {e}")
        return False


def create_sample_dataset(n_samples: int = 50000) -> Path:
    """
    Create a sample dataset mimicking CIC-DDoS2019 structure
    Used when the full dataset cannot be downloaded
    """
    import pandas as pd
    import numpy as np

    logger.info(f"Creating sample dataset with {n_samples} samples...")
    np.random.seed(42)

    # Simulate CIC-DDoS2019 features
    data = {
        # Flow features from CICFlowMeter
        "Flow Duration": np.random.exponential(100000, n_samples),
        "Total Fwd Packets": np.random.poisson(50, n_samples),
        "Total Bwd Packets": np.random.poisson(30, n_samples),
        "Fwd Packet Length Mean": np.random.normal(500, 200, n_samples),
        "Bwd Packet Length Mean": np.random.normal(300, 150, n_samples),
        "Flow Bytes/s": np.random.exponential(5000, n_samples),
        "Flow Packets/s": np.random.exponential(100, n_samples),
        "Flow IAT Mean": np.random.exponential(1000, n_samples),
        "Fwd IAT Mean": np.random.exponential(500, n_samples),
        "Bwd IAT Mean": np.random.exponential(800, n_samples),
        "Fwd Header Length": np.random.poisson(20, n_samples),
        "Bwd Header Length": np.random.poisson(20, n_samples),
        "Packet Length Mean": np.random.normal(400, 180, n_samples),
        "Packet Length Std": np.random.normal(200, 100, n_samples),
        "ACK Flag Count": np.random.poisson(10, n_samples),
        "SYN Flag Count": np.random.poisson(5, n_samples),
        "RST Flag Count": np.random.poisson(2, n_samples),
        "PSH Flag Count": np.random.poisson(3, n_samples),
        "URG Flag Count": np.random.poisson(0.5, n_samples),
        "CWE Flag Count": np.random.poisson(1, n_samples),
        "ECE Flag Count": np.random.poisson(0.5, n_samples),
        "Down/Up Ratio": np.random.uniform(0, 2, n_samples),
        "Avg Packet Size": np.random.normal(512, 200, n_samples),
        "Init Win Bytes forward": np.random.poisson(1000, n_samples),
        "Init Win Bytes backward": np.random.poisson(1000, n_samples),
        "act_data_pkt_fwd": np.random.poisson(20, n_samples),
        "min_seg_size_forward": np.random.poisson(20, n_samples),
    }

    df = pd.DataFrame(data)

    # Generate labels based on CIC-DDoS2019 attack patterns
    labels = []
    for i in range(n_samples):
        r = np.random.random()
        if r < 0.35:
            labels.append("DrDoS_UDP")  # UDP Flood
        elif r < 0.55:
            labels.append("DrDoS_DNS")  # DNS amplification
        elif r < 0.70:
            labels.append("TFTP")  # Another UDP-based
        elif r < 0.82:
            labels.append("SYN")  # SYN Flood
        elif r < 0.92:
            labels.append("MSSQL")  # Application layer
        elif r < 0.97:
            labels.append("NetBIOS")  # Application layer
        else:
            labels.append("BENIGN")  # Normal traffic

    df["Label"] = labels

    # Save raw sample
    output_path = DATA_DIR / "sample_cicddos2019.csv"
    df.to_csv(output_path, index=False)
    logger.info(f"Sample dataset saved to: {output_path}")

    return output_path


def download_dataset() -> bool:
    """Download the CIC-DDoS2019 dataset"""
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # Check if data already exists
    existing_files = list(DATA_DIR.glob("*.csv")) + list(DATA_DIR.glob("*.csv.gz"))
    if existing_files:
        logger.info(f"Dataset already exists: {existing_files}")
        return True

    # Try downloading from URLs
    success_count = 0
    for filename, url in DATASET_URLS.items():
        dest = DATA_DIR / filename
        if dest.exists():
            logger.info(f"Already downloaded: {filename}")
            success_count += 1
            continue

        if download_file(url, dest):
            # Extract if gzipped
            if filename.endswith(".gz"):
                csv_path = dest.with_suffix("")  # Remove .gz
                if extract_gzip(dest, csv_path):
                    success_count += 1
            else:
                success_count += 1

    if success_count > 0:
        return True

    # Fallback to sample dataset
    logger.warning("Could not download full dataset. Creating sample dataset...")
    create_sample_dataset()
    return True


if __name__ == "__main__":
    logger.info("=" * 60)
    logger.info("CIC-DDoS2019 Dataset Downloader")
    logger.info("=" * 60)

    if download_dataset():
        logger.info("Dataset ready!")
    else:
        logger.error("Failed to prepare dataset")
        sys.exit(1)
