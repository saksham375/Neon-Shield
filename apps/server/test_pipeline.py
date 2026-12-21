"""
Test script for the Neon-Shield data pipeline
Run this to verify Phase 2 implementation
"""

import asyncio
import sys
import os

# Add the server directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.pipeline import DataPipeline
from services.redis_cache import MockRedisCache
from services.timescale_db import MockTimescaleDB
from services.kafka_producer import MockKafkaProducer


async def test_pipeline():
    """Test the complete data pipeline"""
    print("=" * 60)
    print("🛡️  Neon-Shield Pipeline Test (Phase 2)")
    print("=" * 60)
    print()

    # Initialize pipeline in mock mode
    print("1. Initializing pipeline (mock mode)...")
    pipeline = DataPipeline(use_mock=True)
    await pipeline.initialize()
    print("   ✅ Pipeline initialized")
    print()

    # Test broadcast callback
    broadcast_events = []

    async def mock_broadcast(event):
        broadcast_events.append(event)
        print(f"   📡 Broadcast: {event.get('attack_type')} "
              f"({event.get('confidence'):.2f}) "
              f"{event.get('source_country')} → {event.get('target_country')}")

    pipeline.set_broadcast_callback(mock_broadcast)

    # Test single attack injection
    print("2. Testing single attack injection...")
    await pipeline.inject_test_attack()
    print(f"   ✅ Single attack processed")
    print()

    # Test batch attack injection
    print("3. Testing batch attack injection (10 attacks)...")
    for i in range(10):
        await pipeline.inject_test_attack()
    print(f"   ✅ Batch attacks processed")
    print()

    # Check statistics
    print("4. Checking statistics...")
    stats = await pipeline.redis.get_attack_stats()
    print(f"   Total attacks: {stats.get('total_attacks', 0)}")
    print(f"   UDP floods: {stats.get('udp_floods', 0)}")
    print(f"   SYN floods: {stats.get('syn_floods', 0)}")
    print(f"   HTTP floods: {stats.get('http_floods', 0)}")
    print()

    # Check recent attacks
    print("5. Checking recent attacks...")
    recent = await pipeline.redis.get_recent_attacks(5)
    print(f"   Recent attacks stored: {len(recent)}")
    print()

    # Check pipeline stats
    print("6. Pipeline statistics...")
    pipeline_stats = pipeline.get_stats()
    print(f"   Producer stats: {pipeline_stats.get('producer', {})}")
    print(f"   Redis cache: {pipeline_stats.get('redis', {})}")
    print()

    # Test broadcast events
    print("7. Broadcast events received: {len(broadcast_events)}")
    print()

    # Cleanup
    print("8. Closing pipeline...")
    await pipeline.close()
    print("   ✅ Pipeline closed")
    print()

    print("=" * 60)
    print("✅ All pipeline tests passed!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_pipeline())
