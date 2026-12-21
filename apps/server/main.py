"""
Neon-Shield API Server
Real-Time Global DDoS Intelligence & Visualization Engine
"""

import socketio
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from config import settings
from datetime import datetime
import random
import asyncio
import logging
import json
from pathlib import Path

from services.pipeline import DataPipeline
from services.socket_manager import SocketManager
from services.redis_cache import MockRedisCache
from services.proxy_labeler import ProxyLabeler, MockProxyLabeler
from services.model_manager import ModelManager, FallbackPredictor
from services.incident_manager import IncidentManager

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Socket.io server
sio = socketio.AsyncServer(
    async_mode='asgi',
    cors_allowed_origins='*',
    logger=True,
    async_handlers=True
)

# Socket manager
socket_manager = SocketManager(sio)

# Data pipeline (initialized on startup)
pipeline: DataPipeline = None
model_manager: ModelManager = None
proxy_labeler = None
simulation_task = None
incident_manager: IncidentManager = None

# Paths
BASE_DIR = Path(__file__).parent.parent.parent
ML_MODELS_DIR = BASE_DIR / "libs" / "ml" / "models"

# ── DDoS Wave Simulator Constants ────────────────────────────────────────────

BOTNET_HOTSPOTS = {
    "EAST_ASIA":      {"lat_range": (20, 45),  "lng_range": (100, 140),  "countries": ["CN", "JP", "KR"],
                       "cities": ["Beijing", "Shanghai", "Tokyo", "Seoul", "Osaka"],
                       "isps": ["Alibaba Cloud", "Tencent Cloud", "NTT Communications", "SK Broadband"],
                       "asns": ["AS37963", "AS45102", "AS2914", "AS4766"],
                       "usage_types": ["Data Center", "Data Center", "ISP", "ISP"]},
    "EAST_EUROPE":    {"lat_range": (45, 60),  "lng_range": (20, 40),   "countries": ["RU", "UA", "BY"],
                       "cities": ["Moscow", "St Petersburg", "Kyiv", "Minsk"],
                       "isps": ["Rostelecom", "MTS", "Kyivstar", "Beltelecom"],
                       "asns": ["AS12389", "AS8359", "AS15742", "AS6697"],
                       "usage_types": ["ISP", "ISP", "ISP", "ISP"]},
    "NORTH_AMERICA":  {"lat_range": (30, 50),  "lng_range": (-125, -70),"countries": ["US", "CA"],
                       "cities": ["New York", "Los Angeles", "Chicago", "Toronto", "Dallas"],
                       "isps": ["Amazon AWS", "Microsoft Azure", "Google Cloud", "Cloudflare"],
                       "asns": ["AS16509", "AS8075", "AS15169", "AS13335"],
                       "usage_types": ["Data Center", "Data Center", "Data Center", "Data Center"]},
    "SOUTH_AMERICA":  {"lat_range": (-30, -10),"lng_range": (-70, -40), "countries": ["BR", "AR"],
                       "cities": ["Sao Paulo", "Buenos Aires", "Rio de Janeiro"],
                       "isps": ["Telefonica", "Claro", "FiberNet"],
                       "asns": ["AS28573", "AS22859", "AS53062"],
                       "usage_types": ["ISP", "ISP", "ISP"]},
    "SOUTH_ASIA":     {"lat_range": (8, 30),   "lng_range": (68, 90),   "countries": ["IN", "BD", "PK"],
                       "cities": ["Mumbai", "Delhi", "Dhaka", "Karachi", "Chennai"],
                       "isps": ["Jio", "Airtel", "BSNL", "Grameenphone"],
                       "asns": ["AS9829", "AS24560", "AS17813", "AS38193"],
                       "usage_types": ["ISP", "ISP", "ISP", "ISP"]},
    "AFRICA":         {"lat_range": (-35, 35), "lng_range": (-18, 52),  "countries": ["ZA", "NG", "KE"],
                       "cities": ["Johannesburg", "Lagos", "Nairobi", "Cape Town"],
                       "isps": ["Vodacom", "MTN", "Safaricom", "Telkom"],
                       "asns": ["AS36937", "AS37105", "AS37063", "AS5713"],
                       "usage_types": ["ISP", "ISP", "ISP", "ISP"]},
}

VICTIM_SITES = [
    {"name": "Finance Hub",  "lat": 40.7128, "lng": -74.0060, "country": "US", "service": "HTTP", "port": 80, "criticality": "CRITICAL"},
    {"name": "Gov Portal",   "lat": 48.8566, "lng": 2.3522,   "country": "FR", "service": "HTTPS", "port": 443, "criticality": "HIGH"},
    {"name": "Data Center",  "lat": 52.5200, "lng": 13.4050,  "country": "DE", "service": "DNS", "port": 53, "criticality": "CRITICAL"},
    {"name": "CDN Edge",     "lat": 35.6762, "lng": 139.6503, "country": "JP", "service": "HTTP", "port": 80, "criticality": "HIGH"},
    {"name": "Cloud Region", "lat": -33.8688,"lng": 151.2093, "country": "AU", "service": "TCP", "port": 443, "criticality": "MEDIUM"},
]

# Threat persona types for mock classification
THREAT_PERSONAS = [
    {"type": "Data Center", "weight": 0.35, "tor": False},
    {"type": "ISP", "weight": 0.30, "tor": False},
    {"type": "VPN", "weight": 0.15, "tor": False},
    {"type": "Tor Exit Node", "weight": 0.05, "tor": True},
    {"type": "Residential", "weight": 0.15, "tor": False},
]


async def simulate_ddos_waves():
    """Coordinated DDoS wave simulator — bursts from botnet hotspots"""
    import hashlib
    from services.threshold_controller import ThreatLevel
    from services.explainer_service import AttackExplainer, FEATURE_DESCRIPTIONS
    
    logger.info("🌊 DDoS wave simulator started")
    
    # Initialize explainer for mock data
    feature_names = list(FEATURE_DESCRIPTIONS.keys())
    explainer = AttackExplainer(feature_names=feature_names)
    
    # Track attack rates for velocity computation
    attack_timestamps = []
    
    while True:
        victim = random.choice(VICTIM_SITES)
        region_name = random.choice(list(BOTNET_HOTSPOTS.keys()))
        region = BOTNET_HOTSPOTS[region_name]
        attack_type = random.choice(["udp_flood", "syn_flood", "http_flood"])
        num_bots = random.randint(10, 40)
        
        # Update threat level based on wave size
        if num_bots > 30:
            pipeline.threshold_controller.update_threat_level(ThreatLevel.CRITICAL)
        elif num_bots > 20:
            pipeline.threshold_controller.update_threat_level(ThreatLevel.HIGH)
        elif num_bots > 15:
            pipeline.threshold_controller.update_threat_level(ThreatLevel.MED)
        else:
            pipeline.threshold_controller.update_threat_level(ThreatLevel.LOW)
        
        logger.info(f"⚡ Wave: {region_name} → {victim['name']} ({num_bots} bots, {attack_type})")

        for i in range(num_bots):
            await asyncio.sleep(random.uniform(0.01, 0.1))
            
            # Generate realistic features based on attack type
            if attack_type == "udp_flood":
                features = {
                    "packet_rate": random.randint(5000, 50000),
                    "avg_packet_size": random.randint(64, 1500),
                    "syn_ack_ratio": random.uniform(0.0, 0.3),
                    "unique_ports": random.randint(1, 10),
                    "protocol_tcp": 0,
                    "protocol_udp": 1,
                    "ip_reputation_score": random.uniform(0.3, 0.9),
                    "request_frequency": random.randint(5000, 50000),
                    "user_agent_entropy": random.uniform(1.0, 3.0)
                }
                packet_size = random.randint(64, 1500)
                protocol = "UDP"
            elif attack_type == "syn_flood":
                features = {
                    "packet_rate": random.randint(1000, 20000),
                    "avg_packet_size": random.randint(40, 200),
                    "syn_ack_ratio": random.uniform(0.7, 0.99),
                    "unique_ports": random.randint(10, 200),
                    "protocol_tcp": 1,
                    "protocol_udp": 0,
                    "ip_reputation_score": random.uniform(0.2, 0.8),
                    "request_frequency": random.randint(1000, 20000),
                    "user_agent_entropy": random.uniform(1.5, 3.5)
                }
                packet_size = random.randint(40, 60)
                protocol = "TCP"
            else:  # http_flood
                features = {
                    "packet_rate": random.randint(500, 10000),
                    "avg_packet_size": random.randint(200, 2000),
                    "syn_ack_ratio": random.uniform(0.3, 0.6),
                    "unique_ports": random.randint(1, 5),
                    "protocol_tcp": 1,
                    "protocol_udp": 0,
                    "ip_reputation_score": random.uniform(0.4, 0.9),
                    "request_frequency": random.randint(200, 5000),
                    "user_agent_entropy": random.uniform(0.5, 2.0)
                }
                packet_size = random.randint(200, 2000)
                protocol = "HTTP"
            
            # Get confidence from threshold controller
            confidence = round(random.uniform(0.85, 0.99), 2)
            threshold = pipeline.threshold_controller.get_current_threshold()
            pipeline.threshold_controller.record_attack()
            
            # Generate explanation
            attack_types_list = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']
            prediction_idx = attack_types_list.index(attack_type)
            probabilities = {
                attack_type: confidence,
                "syn_flood": (1 - confidence) * 0.6,
                "http_flood": (1 - confidence) * 0.3,
                "unknown": (1 - confidence) * 0.1
            }
            probabilities[attack_type] = confidence
            
            explanation = explainer.explain_classification(
                features=features,
                prediction=prediction_idx,
                confidence=confidence,
                probabilities=probabilities
            )
            
            # Generate enriched source metadata
            source_lat = random.uniform(*region["lat_range"])
            source_lng = random.uniform(*region["lng_range"])
            source_country = random.choice(region["countries"])
            city_idx = random.randint(0, len(region["cities"]) - 1)
            source_city = region["cities"][city_idx]
            source_isp = random.choice(region["isps"])
            source_asn = random.choice(region["asns"])
            
            # Generate source IP hash for privacy
            fake_ip = f"{random.randint(1,255)}.{random.randint(0,255)}.{random.randint(0,255)}.{random.randint(1,254)}"
            source_ip_hash = hashlib.sha256(fake_ip.encode()).hexdigest()[:16]
            
            # Select threat persona
            persona = random.choices(
                THREAT_PERSONAS,
                weights=[p["weight"] for p in THREAT_PERSONAS],
                k=1
            )[0]
            
            # AbuseIPDB-style reputation data (mock)
            abuse_confidence = random.randint(10, 95) if persona["type"] in ["Data Center", "VPN", "Tor Exit Node"] else random.randint(0, 40)
            total_reports = random.randint(0, 500) if abuse_confidence > 50 else random.randint(0, 20)
            
            attack_timestamp = datetime.utcnow().isoformat() + "Z"
            attack_timestamps.append(datetime.utcnow().timestamp())
            
            # Keep only last 60 seconds of timestamps for velocity
            now = datetime.utcnow().timestamp()
            attack_timestamps = [t for t in attack_timestamps if now - t < 60]
            
            attack_data = {
                "id": f"atk_{random.getrandbits(32):08x}",
                "timestamp": attack_timestamp,
                "source": {
                    "lat": source_lat,
                    "lng": source_lng,
                    "country": source_country,
                    "city": source_city,
                    "ipHash": source_ip_hash,
                    "isp": source_isp,
                    "asn": source_asn,
                },
                "target": {
                    "lat": victim["lat"],
                    "lng": victim["lng"],
                    "country": victim["country"],
                    "city": victim.get("name", "Unknown"),
                },
                "type": attack_type,
                "confidence": confidence,
                "volume": random.randint(5000, 100000),
                "protocol": protocol,
                "packetSize": packet_size,
                
                # Explainability fields
                "probabilities": probabilities,
                "feature_contributions": explanation["feature_contributions"],
                "top_features": explanation["top_features"],
                "explanation_text": explanation["explanation_text"],
                "threshold_used": threshold,
                
                # Enriched metadata for SOC modules
                "metadata": {
                    "source_asn": source_asn,
                    "source_isp": source_isp,
                    "abuse_confidence": abuse_confidence,
                    "total_reports": total_reports,
                    "is_tor": persona["tor"],
                    "threat_type": "botnet" if random.random() > 0.3 else "proxy",
                    "usage_type": persona["type"],
                    "attack_velocity": len(attack_timestamps),  # attacks in last 60s
                    "raw_features": features,
                },
            }
            await sio.emit('attack', attack_data)

        logger.info(f"💤 Lull period before next wave...")
        await asyncio.sleep(random.uniform(5, 15))


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    global pipeline, model_manager, proxy_labeler

    # Startup
    logger.info("🚀 Starting Neon-Shield API Server...")

    # Initialize pipeline with mock services for development
    use_mock = not settings.cloudflare_api_token or not settings.abuseipdb_api_key
    if use_mock:
        logger.warning("⚠️  Running in MOCK MODE (no API keys configured)")
        # Lower confidence threshold in mock mode so attacks are broadcasted
        settings.ml_confidence_threshold = 0.3

    pipeline = DataPipeline(use_mock=use_mock)
    await pipeline.initialize()

    # Initialize model manager
    production_model = str(BASE_DIR / "libs" / "ml" / "models" / "xgboost_v1.pkl")
    logger.info(f"Loading production model from: {production_model}")
    model_manager = ModelManager(
        production_model_path=production_model,
        auto_promote=True,
        promote_threshold=0.02
    )
    await model_manager.initialize()

    # Initialize proxy labeler
    if not use_mock:
        proxy_labeler = ProxyLabeler(
            abuseipdb_connector=pipeline.abuseipdb,
            redis_cache=pipeline.redis,
            timescale_db=pipeline.db
        )
        asyncio.create_task(proxy_labeler.start())
    else:
        proxy_labeler = MockProxyLabeler()

    # Set broadcast callback
    pipeline.set_broadcast_callback(socket_manager.broadcast_attack)

    # Initialize incident manager
    global incident_manager
    incident_manager = IncidentManager(redis_client=pipeline.redis)

    # Start polling in background (if not mock mode)
    if not use_mock:
        asyncio.create_task(pipeline.start_polling(interval_seconds=5))
    else:
        # Start attack simulator in mock mode
        global simulation_task
        simulation_task = asyncio.create_task(simulate_ddos_waves())

    logger.info("✅ Neon-Shield API Server started")

    yield

    # Shutdown
    logger.info("Shutting down Neon-Shield API Server...")
    if simulation_task:
        simulation_task.cancel()
        try:
            await simulation_task
        except asyncio.CancelledError:
            pass
    if proxy_labeler:
        await proxy_labeler.stop()
    if pipeline:
        await pipeline.close()
    logger.info("Server shutdown complete")


# FastAPI app
app = FastAPI(
    title="Neon-Shield API",
    description="Real-Time Global DDoS Intelligence Engine",
    version="3.0.0",
    lifespan=lifespan
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount Socket.io
socket_app = socketio.ASGIApp(sio, other_asgi_app=app)


# === Socket.io Events ===

@sio.event
async def connect(sid, environ):
    await socket_manager.handle_connect(sid, environ)


@sio.event
async def disconnect(sid):
    await socket_manager.handle_disconnect(sid)


@sio.event
async def subscribe(sid, data):
    """Handle client subscription to specific attack types"""
    logger.info(f"Client {sid} subscribed to: {data}")
    await sio.emit('subscribed', {'topics': data}, room=sid)


# === REST API Endpoints ===

@app.get("/")
async def root():
    return {
        "name": "Neon-Shield API",
        "version": "3.0.0",
        "status": "operational",
        "connected_clients": socket_manager.get_client_count(),
        "pipeline_stats": pipeline.get_stats() if pipeline else {},
        "model_status": model_manager.get_model_status() if model_manager else {}
    }


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "version": "3.0.0",
        "timestamp": datetime.utcnow().isoformat(),
        "connected_clients": socket_manager.get_client_count(),
        "pipeline_running": pipeline._running if pipeline else False,
        "model_loaded": model_manager.production_model is not None if model_manager else False
    }


@app.get("/api/attacks/stats")
async def get_stats():
    """Get current attack statistics"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    stats = await pipeline.redis.get_attack_stats()
    return stats


@app.get("/api/attacks/recent")
async def get_recent_attacks(limit: int = 50):
    """Get recent attack events"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    attacks = await pipeline.redis.get_recent_attacks(limit)
    return {"attacks": attacks, "count": len(attacks)}


@app.get("/api/attacks/stats/detailed")
async def get_detailed_stats(hours: int = 24):
    """Get detailed attack statistics"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    stats = await pipeline.db.get_attack_stats(hours)
    return stats


@app.get("/api/pipeline/stats")
async def get_pipeline_stats():
    """Get pipeline statistics"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    return pipeline.get_stats()


@app.post("/api/attacks/emit-test")
async def emit_test_attack():
    """Emit a test attack event for development"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    await pipeline.inject_test_attack()
    return {"status": "test attack emitted"}


@app.post("/api/attacks/emit-batch")
async def emit_batch_attacks(count: int = 10):
    """Emit multiple test attacks"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    for _ in range(count):
        await pipeline.inject_test_attack()
        await asyncio.sleep(0.1)

    return {"status": f"emitted {count} test attacks"}


@app.get("/api/cache/stats")
async def get_cache_stats():
    """Get cache statistics"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    return {
        "redis": pipeline.redis.get_cache_stats(),
        "geo_cache": pipeline.geo_resolver.get_cache_stats(),
        "kafka": pipeline.producer.get_stats()
    }


@app.get("/api/countries/top")
async def get_top_countries(count: int = 10):
    """Get top attacking countries"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")

    countries = await pipeline.redis.get_top_countries(count)
    return {"countries": countries}


@app.post("/api/ml/predict")
async def ml_predict(features: dict):
    """Make prediction using the ML model"""
    if not model_manager:
        raise HTTPException(status_code=503, detail="Model manager not initialized")

    try:
        result = model_manager.predict(features)
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/ml/model-status")
async def get_model_status():
    """Get ML model status"""
    if not model_manager:
        return {"production": None, "shadow": None}
    return model_manager.get_model_status()


@app.get("/api/ml/training-history")
async def get_training_history():
    """Get training history from report file"""
    report_path = ML_MODELS_DIR / "training_report.json"
    if report_path.exists():
        with open(report_path) as f:
            return json.load(f)
    return {"history": None, "test_results": None}


@app.get("/api/ml/confusion-matrix")
async def get_confusion_matrix():
    """Get confusion matrix"""
    cm_path = ML_MODELS_DIR / "confusion_matrix.json"
    if cm_path.exists():
        with open(cm_path) as f:
            return {"confusion_matrix": json.load(f), "class_names": ["udp_flood", "syn_flood", "http_flood", "unknown"]}
    return {"confusion_matrix": None}


@app.get("/api/ml/prediction-comparison")
async def get_prediction_comparison(last_n: int = 100):
    """Get production vs shadow prediction comparison"""
    if not model_manager:
        return {"predictions": [], "count": 0}
    return {
        "predictions": model_manager.get_prediction_comparison(last_n),
        "count": min(last_n, len(model_manager.prediction_log))
    }


@app.get("/api/proxy-labeling/stats")
async def get_proxy_labeling_stats():
    """Get proxy labeling statistics"""
    if not proxy_labeler:
        return {"running": False, "labeled_count": 0}
    return proxy_labeler.get_stats()


# === Explainable AI & Adaptive Threshold Endpoints (NEW) ===

@app.get("/api/threshold/status")
async def get_threshold_status():
    """Get current adaptive threshold status"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")
    
    return pipeline.threshold_controller.get_status()


@app.post("/api/threshold/update")
async def update_threshold_level(level: str):
    """Update the threat level for adaptive thresholding"""
    from services.threshold_controller import ThreatLevel
    
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")
    
    try:
        threat_level = ThreatLevel(level.upper())
        pipeline.threshold_controller.update_threat_level(threat_level)
        return {
            "status": "updated",
            "level": threat_level.value,
            "new_threshold": pipeline.threshold_controller.get_current_threshold()
        }
    except ValueError:
        raise HTTPException(400, f"Invalid threat level: {level}. Use: LOW, MED, HIGH, CRITICAL")


@app.get("/api/ml/explain")
async def explain_prediction(features: dict):
    """Get explanation for a prediction given features"""
    if not pipeline or not pipeline.explainer:
        raise HTTPException(status_code=503, detail="Explainer not initialized")
    
    # Make prediction using fallback predictor
    predictor = FallbackPredictor()
    attack_type, confidence, probabilities = predictor.predict(features)
    
    # Get explanation
    attack_types = ['udp_flood', 'syn_flood', 'http_flood', 'unknown']
    prediction_idx = attack_types.index(attack_type) if attack_type in attack_types else 3
    
    explanation = pipeline.explainer.explain_classification(
        features=features,
        prediction=prediction_idx,
        confidence=confidence,
        probabilities=probabilities
    )
    
    return explanation


@app.get("/api/ml/feature-importance")
async def get_feature_importance():
    """Get global feature importance from the ML model"""
    if not pipeline:
        raise HTTPException(status_code=503, detail="Pipeline not initialized")
    
    # Return the feature descriptions from the explainer
    from services.explainer_service import FEATURE_DESCRIPTIONS
    
    return {
        "features": FEATURE_DESCRIPTIONS,
        "attack_types": {
            "udp_flood": {
                "name": "UDP Flood",
                "key_indicators": ["packet_rate", "protocol_udp"]
            },
            "syn_flood": {
                "name": "SYN Flood",
                "key_indicators": ["syn_ack_ratio", "unique_ports"]
            },
            "http_flood": {
                "name": "HTTP Flood",
                "key_indicators": ["request_frequency", "user_agent_entropy"]
            }
        }
    }


# === Mitigation & Incident Endpoints (SOC Console) ===

@app.post("/api/mitigate/block-ip")
async def block_ip_endpoint(
    ip: str,
    attack_id: str = None,
    notes: str = "Blocked via Neon-Shield SOC",
    mock: bool = True,
):
    """Block an IP via Cloudflare WAF (or simulate in mock mode)"""
    import time as _time

    action_id = f"mit_{int(_time.time() * 1000):013d}"
    timestamp = datetime.utcnow().isoformat() + "Z"

    if mock or not settings.cloudflare_api_token:
        result = {
            "success": True,
            "mock": True,
            "rule_id": f"mock_rule_{random.randint(10000, 99999)}",
            "message": f"Mock Mode: IP {ip} successfully blocked (Simulated)",
        }
        action_type = "block_ip_mock"
    else:
        cf_result = await pipeline.cloudflare.create_ip_access_rule(ip, "block", notes)
        result = cf_result
        action_type = "block_ip"

    audit_entry = {
        "id": action_id,
        "timestamp": timestamp,
        "action": action_type,
        "ip": ip,
        "attack_id": attack_id,
        "notes": notes,
        "result": result,
        "actor": "system",
    }

    # Persist to Redis audit trail
    if pipeline.redis and hasattr(pipeline.redis, "client") and pipeline.redis.client:
        try:
            await pipeline.redis.client.zadd(
                "mitigation:audit", {json.dumps(audit_entry): _time.time()}
            )
            await pipeline.redis.client.zremrangebyrank("mitigation:audit", 0, -1001)
        except Exception as e:
            logger.warning(f"Failed to persist mitigation audit: {e}")

    await sio.emit("mitigation", audit_entry)
    return {"success": result.get("success", False), "action": audit_entry}


@app.get("/api/mitigate/audit-log")
async def get_mitigation_audit(limit: int = 50):
    """Get recent mitigation actions"""
    if not pipeline or not pipeline.redis:
        return {"actions": []}

    if hasattr(pipeline.redis, "client") and pipeline.redis.client:
        try:
            entries = await pipeline.redis.client.zrevrange(
                "mitigation:audit", 0, limit - 1
            )
            actions = [json.loads(e) for e in entries]
            return {"actions": actions}
        except Exception:
            pass

    return {"actions": []}


# === Incident Endpoints ===

@app.post("/api/incidents")
async def create_incident_endpoint(
    title: str,
    severity: str = "MEDIUM",
    attack_id: str = None,
    description: str = "",
):
    """Create a new incident"""
    attack_ids = [attack_id] if attack_id else []
    source_countries = []
    attack_types = []
    volume_peak = 0

    if attack_id and pipeline.redis:
        try:
            attack_data = await pipeline.redis.client.get(f"attack:{attack_id}")
            if attack_data:
                attack = json.loads(attack_data)
                source_countries = [attack.get("source_country", "")]
                attack_types = [attack.get("attack_type", "")]
                volume_peak = attack.get("volume_rps", 0)
        except Exception:
            pass

    incident = await incident_manager.create_incident(
        title=title,
        severity=severity,
        created_by="analyst",
        attack_ids=attack_ids,
        source_countries=source_countries,
        attack_types=attack_types,
        volume_peak=volume_peak,
        description=description,
    )

    await sio.emit("incident", {"action": "created", "incident": incident})
    return incident


@app.get("/api/incidents")
async def list_incidents_endpoint(
    status: str = None, severity: str = None, limit: int = 50
):
    """List all incidents"""
    incidents = await incident_manager.list_incidents(
        status=status, severity=severity, limit=limit
    )
    return {"incidents": incidents, "count": len(incidents)}


@app.get("/api/incidents/{incident_id}")
async def get_incident_endpoint(incident_id: str):
    """Get incident detail"""
    incident = await incident_manager.get_incident(incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    return incident


@app.put("/api/incidents/{incident_id}")
async def update_incident_endpoint(incident_id: str, updates: dict):
    """Update incident"""
    incident = await incident_manager.update_incident(incident_id, updates)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    await sio.emit("incident", {"action": "updated", "incident": incident})
    return incident


@app.post("/api/incidents/{incident_id}/events")
async def add_incident_event_endpoint(
    incident_id: str,
    actor: str = "analyst",
    action: str = "comment",
    detail: str = "",
):
    """Add timeline event to incident"""
    incident = await incident_manager.add_event(
        incident_id, actor=actor, action=action, detail=detail
    )
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    await sio.emit("incident", {"action": "event_added", "incident": incident})
    return incident


@app.delete("/api/incidents/{incident_id}")
async def delete_incident_endpoint(incident_id: str):
    """Archive incident"""
    success = await incident_manager.delete_incident(incident_id)
    if not success:
        raise HTTPException(status_code=404, detail="Incident not found")
    await sio.emit("incident", {"action": "deleted", "incident_id": incident_id})
    return {"status": "deleted"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:socket_app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
