import socketio
from typing import Set, Optional
import logging

logger = logging.getLogger(__name__)


class SocketManager:
    def __init__(self, sio: socketio.AsyncServer):
        self.sio = sio
        self.connected_clients: Set[str] = set()

    async def handle_connect(self, sid: str, environ: dict):
        """Handle new client connection"""
        self.connected_clients.add(sid)
        logger.info(f"Client connected: {sid} (Total: {len(self.connected_clients)})")

        await self.sio.emit('connected', {
            'status': 'Neon-Shield Online',
            'sid': sid,
            'clients': len(self.connected_clients)
        }, room=sid)

    async def handle_disconnect(self, sid: str):
        """Handle client disconnection"""
        self.connected_clients.discard(sid)
        logger.info(f"Client disconnected: {sid} (Total: {len(self.connected_clients)})")

    async def broadcast_attack(self, attack_data: dict):
        """Broadcast attack event to all connected clients"""
        if self.connected_clients:
            await self.sio.emit('attack', attack_data)
            logger.debug(f"Broadcasted attack to {len(self.connected_clients)} clients")

    async def broadcast_stats(self, stats_data: dict):
        """Broadcast stats update to all connected clients"""
        if self.connected_clients:
            await self.sio.emit('stats', stats_data)

    async def send_to_client(self, sid: str, event: str, data: dict):
        """Send message to a specific client"""
        await self.sio.emit(event, data, room=sid)

    def get_client_count(self) -> int:
        """Get number of connected clients"""
        return len(self.connected_clients)

    def is_connected(self, sid: str) -> bool:
        """Check if a client is connected"""
        return sid in self.connected_clients
