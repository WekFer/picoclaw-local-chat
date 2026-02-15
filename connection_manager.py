"""
连接管理器模块
管理WebSocket连接状态和连接池
"""

import asyncio
import json
import logging
from typing import Dict, Set, Optional, Any
from dataclasses import dataclass, field
from enum import Enum

from config import config
from logging_config import ConnectionLogger

logger = logging.getLogger(__name__)


class ConnectionType(Enum):
    """连接类型枚举"""
    UI = "ui"           # Web界面连接
    PICOCLAW = "picoclaw"  # Picoclaw AI助手连接


@dataclass
class ConnectionInfo:
    """连接信息"""
    websocket: Any
    connection_type: ConnectionType
    connection_id: str
    device_name: str = ""
    user_agent: str = ""
    connected_at: float = field(default_factory=lambda: asyncio.get_event_loop().time())
    
    def __post_init__(self):
        """初始化连接日志记录器"""
        self.connection_logger = ConnectionLogger(
            self.connection_type.value, 
            self.connection_id
        )


class ConnectionManager:
    """连接管理器"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.ConnectionManager")
        
        # 连接存储
        self.ui_connections: Dict[Any, ConnectionInfo] = {}  # WebSocket -> ConnectionInfo
        self.picoclaw_connection: Optional[ConnectionInfo] = None
        
        # 连接ID到WebSocket的映射
        self.connection_id_to_ws: Dict[str, Any] = {}
        
        # 连接状态锁
        self._lock = asyncio.Lock()
        
        self.logger.info("连接管理器已初始化")
    
    async def add_connection(self, websocket, connection_type: ConnectionType, 
                           user_agent: str = "", device_name: str = "") -> ConnectionInfo:
        """
        添加新连接
        
        Args:
            websocket: WebSocket连接对象
            connection_type: 连接类型
            user_agent: 用户代理字符串
            device_name: 设备名称
            
        Returns:
            连接信息对象
        """
        async with self._lock:
            # 生成连接ID
            connection_id = self._generate_connection_id(connection_type)
            
            # 创建连接信息
            conn_info = ConnectionInfo(
                websocket=websocket,
                connection_type=connection_type,
                connection_id=connection_id,
                device_name=device_name or self._parse_device_name(user_agent),
                user_agent=user_agent
            )
            
            # 存储连接
            if connection_type == ConnectionType.UI:
                self.ui_connections[websocket] = conn_info
            elif connection_type == ConnectionType.PICOCLAW:
                    if self.picoclaw_connection:
                        old_id = self.picoclaw_connection.connection_id
                        if old_id in self.connection_id_to_ws:
                            del self.connection_id_to_ws[old_id]
                        self.picoclaw_connection.connection_logger.disconnected("被新连接替换")
                    self.picoclaw_connection = conn_info
            
            # 更新映射
            self.connection_id_to_ws[connection_id] = websocket
            
            # 记录连接
            conn_info.connection_logger.connected(
                f"{device_name or conn_info.device_name} ({connection_type.value})"
            )
            
            self._log_connection_stats()
            
            return conn_info
    
    async def remove_connection(self, websocket) -> Optional[ConnectionInfo]:
        """
        移除连接
        
        Args:
            websocket: WebSocket连接对象
            
        Returns:
            被移除的连接信息，如果未找到则返回None
        """
        async with self._lock:
            conn_info = None
            
            # 查找连接
            if websocket in self.ui_connections:
                conn_info = self.ui_connections.pop(websocket)
            elif self.picoclaw_connection and self.picoclaw_connection.websocket == websocket:
                conn_info = self.picoclaw_connection
                self.picoclaw_connection = None
            
            if conn_info:
                # 从映射中移除
                if conn_info.connection_id in self.connection_id_to_ws:
                    del self.connection_id_to_ws[conn_info.connection_id]
                
                # 记录断开
                conn_info.connection_logger.disconnected()
                self._log_connection_stats()
            
            return conn_info
    
    def get_connection_info(self, websocket) -> Optional[ConnectionInfo]:
        """获取连接信息"""
        if websocket in self.ui_connections:
            return self.ui_connections[websocket]
        elif self.picoclaw_connection and self.picoclaw_connection.websocket == websocket:
            return self.picoclaw_connection
        return None
    
    def get_picoclaw_connection(self) -> Optional[ConnectionInfo]:
        """获取picoclaw连接"""
        return self.picoclaw_connection
    
    def get_ui_connections(self) -> Dict[Any, ConnectionInfo]:
        """获取所有UI连接"""
        return self.ui_connections.copy()
    
    def is_picoclaw_connected(self) -> bool:
        """检查picoclaw是否已连接"""
        return self.picoclaw_connection is not None
    
    def get_connection_count(self) -> Dict[str, int]:
        """获取连接统计"""
        return {
            "ui_connections": len(self.ui_connections),
            "picoclaw_connected": 1 if self.picoclaw_connection else 0,
            "total_connections": len(self.ui_connections) + (1 if self.picoclaw_connection else 0)
        }
    
    def get_connected_devices(self) -> list:
        """获取已连接的设备列表"""
        devices = []
        for conn_info in self.ui_connections.values():
            devices.append(conn_info.device_name)
        return devices
    
    async def broadcast_to_ui(self, message: Any, exclude_websocket: Any = None):
        """
        向所有UI连接广播消息
        
        Args:
            message: 要广播的消息（可以是字典或字符串）
            exclude_websocket: 要排除的WebSocket连接
        """
        if not self.ui_connections:
            return
        
        # 准备消息
        if isinstance(message, dict):
            message_str = json.dumps(message, ensure_ascii=False)
        else:
            message_str = str(message)
        
        failed_connections = []
        
        for websocket, conn_info in self.ui_connections.items():
            if websocket == exclude_websocket:
                continue
            
            try:
                await websocket.send(message_str)
                conn_info.connection_logger.message_sent("broadcast", len(message_str))
            except Exception as e:
                self.logger.warning(f"向 {conn_info.device_name} 广播消息失败: {e}")
                failed_connections.append(websocket)
        
        # 清理失败的连接
        for failed_ws in failed_connections:
            await self.remove_connection(failed_ws)
    
    async def send_to_picoclaw(self, message: Any):
        """
        向picoclaw发送消息
        
        Args:
            message: 要发送的消息（可以是字典或字符串）
            
        Returns:
            bool: 是否发送成功
        """
        if not self.picoclaw_connection:
            self.logger.warning("尝试向未连接的picoclaw发送消息")
            return False
        
        try:
            # 准备消息
            if isinstance(message, dict):
                message_str = json.dumps(message, ensure_ascii=False)
            else:
                message_str = str(message)
            
            await self.picoclaw_connection.websocket.send(message_str)
            self.picoclaw_connection.connection_logger.message_sent("direct", len(message_str))
            return True
            
        except Exception as e:
            self.logger.error(f"向picoclaw发送消息失败: {e}")
            return False
    
    async def send_status_update(self, connected: bool):
        """发送连接状态更新给所有UI客户端"""
        status_msg = {
            "type": "status",
            "connected": connected
        }
        await self.broadcast_to_ui(status_msg)
    
    def _generate_connection_id(self, connection_type: ConnectionType) -> str:
        """生成连接ID"""
        import time
        import random
        timestamp = int(time.time() * 1000)
        random_part = random.randint(1000, 9999)
        return f"{connection_type.value}_{timestamp}_{random_part}"
    
    def _parse_device_name(self, user_agent: str) -> str:
        """从User-Agent解析设备名称"""
        if not user_agent:
            return "未知设备"
        
        ua = user_agent.lower()
        
        device_map = [
            ('iphone', 'iPhone'),
            ('ipad', 'iPad'),
            ('android.*mobile', 'Android 手机'),
            ('android', 'Android 平板'),
            ('macintosh|mac os', 'Mac'),
            ('windows', 'Windows'),
            ('linux', 'Linux')
        ]
        
        browser_map = [
            ('edg/', 'Edge'),
            ('chrome.*safari', 'Chrome'),
            ('safari.*chrome', 'Safari'),
            ('firefox', 'Firefox')
        ]
        
        # 检测设备
        device = "未知设备"
        for pattern, name in device_map:
            import re
            if re.search(pattern, ua):
                device = name
                break
        
        # 检测浏览器
        browser = ""
        for pattern, name in browser_map:
            import re
            if re.search(pattern, ua):
                browser = name
                break
        
        return f"{device} ({browser})" if browser else device
    
    def _log_connection_stats(self):
        """记录连接统计"""
        stats = self.get_connection_count()
        device_list = self.get_connected_devices()
        
        if device_list:
            self.logger.info(f"连接统计: UI={stats['ui_connections']}, "
                           f"Picoclaw={'是' if stats['picoclaw_connected'] else '否'}, "
                           f"设备={', '.join(device_list)}")
        else:
            self.logger.info(f"连接统计: UI={stats['ui_connections']}, "
                           f"Picoclaw={'是' if stats['picoclaw_connected'] else '否'}")


# 全局连接管理器实例
connection_manager = ConnectionManager()