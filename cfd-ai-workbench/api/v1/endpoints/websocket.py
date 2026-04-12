"""
WebSocket 实时监控端点

提供作业状态、进度更新的实时 WebSocket 推送。
"""

from __future__ import annotations

import json
import logging
import asyncio
from typing import Dict, Set, Optional, Any
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends
from fastapi.responses import HTMLResponse

from core.parallel import MPIJobScheduler
from core.async_processing import NotificationManager, get_notification_manager
from core.permissions import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/monitoring", tags=["Real-time Monitoring"])


# =============================================================================
# Connection Management
# =============================================================================

class ConnectionManager:
    """WebSocket 连接管理器"""

    def __init__(self):
        # job_id -> {connection_id -> WebSocket}
        self.job_connections: Dict[str, Dict[str, WebSocket]] = {}
        # user_id -> {connection_id -> WebSocket}
        self.user_connections: Dict[str, Dict[str, WebSocket]] = {}
        self._connection_to_user: Dict[str, str] = {}
        self._connection_to_job: Dict[str, str] = {}

    async def connect_to_job(
        self,
        websocket: WebSocket,
        job_id: str,
        connection_id: str = None,
    ) -> str:
        """连接到特定作业的监控"""
        if connection_id is None:
            connection_id = f"conn-{id(websocket)}"

        if job_id not in self.job_connections:
            self.job_connections[job_id] = {}

        self.job_connections[job_id][connection_id] = websocket
        self._connection_to_job[connection_id] = job_id

        logger.info(f"WebSocket connected to job {job_id}: {connection_id}")
        return connection_id

    async def connect_to_user(
        self,
        websocket: WebSocket,
        user_id: str,
        connection_id: str = None,
    ) -> str:
        """连接到用户频道"""
        if connection_id is None:
            connection_id = f"conn-{id(websocket)}"

        if user_id not in self.user_connections:
            self.user_connections[user_id] = {}

        self.user_connections[user_id][connection_id] = websocket
        self._connection_to_user[connection_id] = user_id

        logger.info(f"WebSocket connected to user {user_id}: {connection_id}")
        return connection_id

    def disconnect(self, connection_id: str) -> None:
        """断开连接"""
        # 从作业连接中移除
        if connection_id in self._connection_to_job:
            job_id = self._connection_to_job[connection_id]
            if job_id in self.job_connections:
                self.job_connections[job_id].pop(connection_id, None)
                if not self.job_connections[job_id]:
                    del self.job_connections[job_id]
            del self._connection_to_job[connection_id]

        # 从用户连接中移除
        if connection_id in self._connection_to_user:
            user_id = self._connection_to_user[connection_id]
            if user_id in self.user_connections:
                self.user_connections[user_id].pop(connection_id, None)
                if not self.user_connections[user_id]:
                    del self.user_connections[user_id]
            del self._connection_to_user[connection_id]

        logger.debug(f"WebSocket disconnected: {connection_id}")

    async def send_to_job(
        self,
        job_id: str,
        message: Dict[str, Any],
    ) -> None:
        """向作业的所有订阅者发送消息"""
        if job_id not in self.job_connections:
            return

        for connection_id, websocket in self.job_connections[job_id].items():
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send to {connection_id}: {e}")
                self.disconnect(connection_id)

    async def send_to_user(
        self,
        user_id: str,
        message: Dict[str, Any],
    ) -> None:
        """向用户的所有连接发送消息"""
        if user_id not in self.user_connections:
            return

        for connection_id, websocket in self.user_connections[user_id].items():
            try:
                await websocket.send_json(message)
            except Exception as e:
                logger.warning(f"Failed to send to {connection_id}: {e}")
                self.disconnect(connection_id)

    async def broadcast(self, message: Dict[str, Any]) -> None:
        """广播消息给所有连接"""
        for user_id in list(self.user_connections.keys()):
            await self.send_to_user(user_id, message)


# 全局连接管理器
_manager = ConnectionManager()


def get_connection_manager() -> ConnectionManager:
    """获取连接管理器"""
    return _manager


# =============================================================================
# WebSocket Endpoints
# =============================================================================

@router.websocket("/ws/jobs/{job_id}")
async def monitor_job(
    websocket: WebSocket,
    job_id: str,
):
    """
    监控作业状态

    实时接收作业状态更新、进度和完成通知。

    消息格式:
    ```json
    {
        "type": "job_update",
        "job_id": "...",
        "status": "running",
        "data": {...}
    }
    ```
    """
    await websocket.accept()

    # 注册连接
    connection_id = await _manager.connect_to_job(websocket, job_id)

    try:
        # 发送初始状态
        from api.v1.endpoints.parallel import get_scheduler
        scheduler = get_scheduler()
        job_status = scheduler.get_job_status(job_id)

        if job_status:
            await websocket.send_json({
                "type": "job_update",
                "job_id": job_id,
                "status": job_status.status,
                "submit_time": job_status.submit_time.isoformat(),
                "num_processes": job_status.num_processes,
                "nodes": job_status.nodes,
            })

        # 保持连接并处理心跳
        heartbeat_interval = 30
        while True:
            try:
                # 等待客户端消息（心跳或指令）
                data = await asyncio.wait_for(websocket.receive_text(), timeout=heartbeat_interval)

                # 处理客户端消息
                try:
                    message = json.loads(data)

                    if message.get("type") == "ping":
                        await websocket.send_json({"type": "pong", "timestamp": datetime.utcnow().isoformat()})
                    elif message.get("type") == "get_status":
                        # 刷新状态
                        scheduler = get_scheduler()
                        job_status = scheduler.get_job_status(job_id)
                        if job_status:
                            await websocket.send_json({
                                "type": "job_update",
                                "job_id": job_id,
                                "status": job_status.status,
                                "start_time": job_status.start_time.isoformat() if job_status.start_time else None,
                                "end_time": job_status.end_time.isoformat() if job_status.end_time else None,
                            })

                except json.JSONDecodeError:
                    # 忽略非 JSON 消息
                    pass

            except asyncio.TimeoutError:
                # 发送心跳
                await websocket.send_json({
                    "type": "heartbeat",
                    "timestamp": datetime.utcnow().isoformat(),
                    "job_id": job_id,
                })

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected: {connection_id}")
    finally:
        _manager.disconnect(connection_id)


@router.websocket("/ws/studies/{study_id}")
async def monitor_study(
    websocket: WebSocket,
    study_id: str,
):
    """
    监控参数化研究进度

    实时接收研究进度、样本完成和结果更新。

    消息格式:
    ```json
    {
        "type": "study_update",
        "study_id": "...",
        "progress": {"current": 50, "total": 100},
        "samples_completed": 50,
        "samples_total": 100
    }
    ```
    """
    await websocket.accept()

    connection_id = await _manager.connect_to_job(websocket, study_id)

    try:
        # 发送初始状态
        await websocket.send_json({
            "type": "study_update",
            "study_id": study_id,
            "status": "connected",
            "timestamp": datetime.utcnow().isoformat(),
        })

        # 保持连接
        heartbeat_interval = 30
        while True:
            try:
                # 等待客户端消息
                data = await asyncio.wait_for(websocket.receive_text(), timeout=heartbeat_interval)

                try:
                    message = json.loads(data)

                    if message.get("type") == "ping":
                        await websocket.send_json({
                            "type": "pong",
                            "timestamp": datetime.utcnow().isoformat(),
                        })

                except json.JSONDecodeError:
                    pass

            except asyncio.TimeoutError:
                await websocket.send_json({
                    "type": "heartbeat",
                    "timestamp": datetime.utcnow().isoformat(),
                    "study_id": study_id,
                })

    except WebSocketDisconnect:
        logger.info(f"Study WebSocket disconnected: {connection_id}")
    finally:
        _manager.disconnect(connection_id)


@router.websocket("/ws/user/{user_id}")
async def monitor_user(
    websocket: WebSocket,
    user_id: str,
):
    """
    用户专用 WebSocket 通道

    接收用户的所有通知，包括作业状态、研究进度、系统消息等。

    消息类型:
    - `job_update`: 作业状态更新
    - `study_progress`: 研究进度更新
    - `notification`: 系统通知
    - `heartbeat`: 心跳响应
    """
    await websocket.accept()

    connection_id = await _manager.connect_to_user(websocket, user_id)

    try:
        # 发送欢迎消息
        await websocket.send_json({
            "type": "connected",
            "user_id": user_id,
            "connection_id": connection_id,
            "timestamp": datetime.utcnow().isoformat(),
            "message": f"Connected to CFD-AI monitoring for user {user_id}",
        })

        # 保持连接
        heartbeat_interval = 30
        while True:
            try:
                data = await asyncio.wait_for(websocket.receive_text(), timeout=heartbeat_interval)

                try:
                    message = json.loads(data)

                    if message.get("type") == "ping":
                        await websocket.send_json({
                            "type": "pong",
                            "timestamp": datetime.utcnow().isoformat(),
                        })

                except json.JSONDecodeError:
                    pass

            except asyncio.TimeoutError:
                await websocket.send_json({
                    "type": "heartbeat",
                    "timestamp": datetime.utcnow().isoformat(),
                })

    except WebSocketDisconnect:
        logger.info(f"User WebSocket disconnected: {connection_id}")
    finally:
        _manager.disconnect(connection_id)


# =============================================================================
# Helper Functions
# =============================================================================

async def notify_job_update(
    job_id: str,
    status: str,
    data: Optional[Dict[str, Any]] = None,
):
    """
    通知作业状态更新

    通过 WebSocket 向所有订阅者发送作业更新。
    """
    message = {
        "type": "job_update",
        "job_id": job_id,
        "status": status,
        "timestamp": datetime.utcnow().isoformat(),
    }

    if data:
        message["data"] = data

    await _manager.send_to_job(job_id, message)


async def notify_study_progress(
    study_id: str,
    progress: Optional[float] = None,
    current: Optional[int] = None,
    total: Optional[int] = None,
    message: str = "",
):
    """
    通知研究进度更新
    """
    update_msg = {
        "type": "study_progress",
        "study_id": study_id,
        "timestamp": datetime.utcnow().isoformat(),
    }

    if progress is not None:
        update_msg["progress"] = progress

    if current is not None and total is not None:
        update_msg["samples_completed"] = current
        update_msg["samples_total"] = total
        update_msg["progress_percent"] = (current / total * 100) if total > 0 else 0

    if message:
        update_msg["message"] = message

    await _manager.send_to_job(study_id, update_msg)


async def notify_user(
    user_id: str,
    notification_type: str,
    data: Dict[str, Any],
):
    """
    向用户发送通知
    """
    message = {
        "type": "notification",
        "notification_type": notification_type,
        "user_id": user_id,
        "timestamp": datetime.utcnow().isoformat(),
        "data": data,
    }

    await _manager.send_to_user(user_id, message)


# =============================================================================
# HTTP Endpoints for connection info
# =============================================================================

@router.get("/ws/connections")
async def get_connection_info(
    current_user: User = Depends(lambda: None),
):
    """
    获取活跃连接信息

    返回当前连接的 WebSocket 客户端统计。
    """
    job_connections = {
        job_id: len(connections)
        for job_id, connections in _manager.job_connections.items()
    }

    user_connections = {
        user_id: len(connections)
        for user_id, connections in _manager.user_connections.items()
    }

    return {
        "job_connections": job_connections,
        "user_connections": user_connections,
        "total_connections": sum(job_connections.values()) + sum(user_connections.values()),
    }


@router.get("/ws/test-page", response_class=HTMLResponse)
async def websocket_test_page():
    """
    WebSocket 测试页面

    提供一个简单的 HTML 页面用于测试 WebSocket 连接。
    """
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>WebSocket Test - CFD-AI Workbench</title>
        <style>
            body { font-family: Arial, sans-serif; margin: 40px; }
            .container { max-width: 800px; margin: 0 auto; }
            .box { border: 1px solid #ccc; padding: 20px; margin: 20px 0; border-radius: 8px; }
            input, select { padding: 8px; margin: 5px; }
            button { padding: 10px 20px; background: #007bff; color: white; border: none; border-radius: 4px; cursor: pointer; }
            button:hover { background: #0056b3; }
            #messages { height: 400px; overflow-y: auto; border: 1px solid #ddd; padding: 10px; margin-top: 20px; }
            .message { padding: 8px; margin: 4px 0; border-left: 3px solid #007bff; background: #f8f9fa; }
            .message.error { border-left-color: #dc3545; }
            .message.warning { border-left-color: #ffc107; }
        </style>
    </head>
    <body>
        <div class="container">
            <h1>WebSocket Test Page</h1>

            <div class="box">
                <h3>Job Monitoring</h3>
                <input type="text" id="jobId" placeholder="Job ID (e.g., mpi-xxx)" style="width: 300px;">
                <button onclick="connectToJob()">Connect to Job</button>
                <button onclick="disconnect()">Disconnect</button>
            </div>

            <div class="box">
                <h3>Messages</h3>
                <div id="messages"></div>
            </div>
        </div>

        <script>
            let ws = null;

            function connectToJob() {
                const jobId = document.getElementById('jobId').value;
                if (!jobId) {
                    addMessage('error', 'Please enter a Job ID');
                    return;
                }

                const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
                const host = window.location.host;
                const wsUrl = `${protocol}//${host}/api/v1/monitoring/ws/jobs/${jobId}`;

                addMessage('info', `Connecting to ${wsUrl}...`);

                ws = new WebSocket(wsUrl);

                ws.onopen = () => {
                    addMessage('success', 'Connected to job monitoring');
                };

                ws.onmessage = (event) => {
                    const data = JSON.parse(event.data);
                    addMessage('info', `[${data.type}] ${JSON.stringify(data, null, 2)}`);
                };

                ws.onerror = (error) => {
                    addMessage('error', 'WebSocket error');
                };

                ws.onclose = () => {
                    addMessage('warning', 'Connection closed');
                };
            }

            function disconnect() {
                if (ws) {
                    ws.close();
                    ws = null;
                    addMessage('info', 'Disconnected');
                }
            }

            function addMessage(type, text) {
                const messages = document.getElementById('messages');
                const msg = document.createElement('div');
                msg.className = `message ${type}`;
                msg.textContent = `[${new Date().toLocaleTimeString()}] ${text}`;
                messages.appendChild(msg);
                messages.scrollTop = messages.scrollHeight;
            }

            // Heartbeat
            setInterval(() => {
                if (ws && ws.readyState === WebSocket.OPEN) {
                    ws.send(JSON.stringify({type: 'ping'}));
                }
            }, 30000);
        </script>
    </body>
    </html>
    """
