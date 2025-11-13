import asyncio
from collections import defaultdict
from typing import Dict, List, Any

class SSEConnectionManager:
    def __init__(self):
        self.active_connections: Dict[int, List[asyncio.Queue]] = defaultdict(list)

    async def connect(self, room_id: int) -> asyncio.Queue:
        queue = asyncio.Queue()
        self.active_connections[room_id].append(queue)
        print(f"SSE: New connection for room {room_id}. Total: {len(self.active_connections[room_id])}")
        return queue

    def disconnect(self, room_id: int, queue: asyncio.Queue):
        try:
            self.active_connections[room_id].remove(queue)
            print(f"SSE: Disconnected from room {room_id}. Remaining: {len(self.active_connections[room_id])}")
        except ValueError:
            pass # 큐가 이미 제거된 경우

    async def broadcast(self, room_id: int, message: Any):
        tasks = [
            queue.put(message) 
            for queue in self.active_connections[room_id]
        ]
        await asyncio.gather(*tasks)

sse_manager = SSEConnectionManager()