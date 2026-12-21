# 🛡️ Project Neon-Shield v2.1

**Enterprise Real-Time Global DDoS Intelligence & Visualization Engine**

A high-fidelity observability platform designed to detect, classify, and visualize DDoS attacks in real-time. Built with a distributed event-streaming architecture, it transforms raw network telemetry into a cinematic 3D experience.

---

## 🚀 Quick Start

### Prerequisites

- Node.js 20 LTS
- Python 3.11
- Docker & Docker Compose
- Git

### 1. Clone & Install

```bash
# Clone the repository
git clone https://github.com/saksham375/Neon-Shield.git
cd Neon-Shield

# Install web dependencies
cd apps/web && npm install && cd ../..

# Install server dependencies
cd apps/server && pip install -r requirements.txt && cd ../..

# Install ML dependencies
cd libs/ml && pip install -r requirements.txt && cd ../..
```

### 2. Configure Environment

```bash
# Copy the example env file
cp .env.example .env

# Edit .env with your API keys
# Required: CLOUDFLARE_API_TOKEN, ABUSEIPDB_API_KEY
```

### 3. Start Infrastructure

```bash
# Start Kafka, Redis, TimescaleDB
docker-compose up -d zookeeper kafka redis timescaledb

# Wait for services to be ready (about 30 seconds)
sleep 30

# Start the backend server
cd apps/server && uvicorn main:socket_app --reload --port 8000

# In a new terminal, start the frontend
cd apps/web && npm run dev
```

### 4. Access the Dashboard

- **Frontend:** http://localhost:3000
- **Backend API:** http://localhost:8000
- **Health Check:** http://localhost:8000/health

### 5. Train the ML Classifier (Optional)

Pre-trained model binaries (`libs/ml/models/*.pkl`) are gitignored to keep the repository small, so run the training pipeline if you want to reproduce `libs/ml/models/training_report.json`:

```bash
cd libs/ml
pip install -r requirements.txt
python data/download.py      # fetch raw CIC-DDoS2019 flow CSVs
python data/preprocess.py    # build processed train/val/test splits
python train.py              # Optuna tuning + XGBoost training + MLflow logging
```

Without a trained model file, the server falls back to its built-in fallback predictor.

---

## 📁 Project Structure

```
neon-shield/
├── apps/
│   ├── web/              # Next.js 14 Dashboard
│   ├── mobile/           # React Native/Expo skeleton (early stage)
│   └── server/           # FastAPI Backend
├── libs/
│   └── ml/               # ML Models & Training
├── infra/
│   ├── kubernetes/       # K8s Manifests
│   └── scripts/          # Setup Scripts
├── docker-compose.yml    # Infrastructure Orchestration
└── .env.example          # Environment Template
```

---

## 🛠️ Tech Stack

| Layer | Technology |
|-------|------------|
| **Frontend** | Next.js 14, React Three Fiber, Tailwind CSS, Zustand |
| **Backend** | FastAPI, Socket.io, Python 3.11 |
| **Event Stream** | Apache Kafka |
| **Database** | TimescaleDB (PostgreSQL) |
| **Cache** | Redis |
| **ML** | XGBoost, Isolation Forest, MLflow |

---

## 📊 Architecture

```
Cloudflare/AbuseIPDB → Kafka Producers → ML Classification → WebSocket Broadcast → 3D Globe
```

See the full PRD v2.1 for detailed architecture specifications.

---

## 🎯 Development Phases

| Phase | Focus | Status |
|-------|-------|--------|
| **Phase 1** | Core Dashboard + WebSocket | ✅ Implemented |
| **Phase 2** | Kafka Pipeline Integration | ✅ Implemented in code (needs Kafka, Redis, TimescaleDB running) |
| **Phase 3** | ML Classification Engine | ✅ Implemented (XGBoost + Optuna + MLflow training scripts, saved metrics report) |
| **Phase 4** | UI Polish & Mobile App | 🟡 Dashboard UI implemented; mobile app is an early Expo skeleton |
| **Phase 5** | Production Scale & K8s | 🟡 Kubernetes manifests included; not production-hardened |

---

## ⚠️ Project Status & Limitations

This repository is a development snapshot, not a production deployment:

- The full Docker stack (Kafka, Redis, TimescaleDB, server) has **not been verified end-to-end** in this repository's current state — bring your own infrastructure to run it.
- Live enrichment requires `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ZONE_ID`, and `ABUSEIPDB_API_KEY` in `.env`; without them those connectors cannot fetch live data.
- `apps/ml/` is an empty placeholder — the ML pipeline lives in `libs/ml/`.
- `apps/mobile/` is a minimal Expo skeleton (entry screen + push notification service), not a finished app.
- Large artifacts — trained `.pkl` models, raw/processed datasets, MLflow runs, and `.env` — are gitignored. Training code and the small `training_report.json` / `confusion_matrix.json` metric files are tracked.

---

## 📝 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.
