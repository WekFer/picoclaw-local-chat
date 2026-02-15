#!/usr/bin/env python3
"""
Picoclaw本地聊天服务器
模块化设计的WebSocket服务器，连接picoclaw AI助手和Web界面
"""

import asyncio
import json
import websockets
import logging
import signal
import sys
from typing import Optional, Dict, Any

from config import config, print_startup_banner
from logging_config import setup_logging
from connection_manager import connection_manager, ConnectionType
from message_handler import picoclaw_handler, sync_handler

logger = logging.getLogger(__name__)


class PicoclawServer:
    """Picoclaw服务器主类"""
    
    def __init__(self):
        self.server: Optional[websockets.Server] = None
        self.shutdown_event = asyncio.Event()
        self.logger = logging.getLogger(f"{__name__}.PicoclawServer")
        
        self.logger.info("Picoclaw服务器已初始化")
    
    def _signal_handler(self, signum, frame):
        """处理退出信号"""
        self.logger.info(f"收到退出信号 {signum}，正在关闭服务器...")
        self.shutdown_event.set()
    
    async def handle_connection(self, websocket):
        """
        处理WebSocket连接
        
        Args:
            websocket: WebSocket连接对象
        """
        path = websocket.request.path  # 新增这一行
        connection_info = None
        
        try:
            # 根据路径确定连接类型
            if path == '/ui':
                # Web界面连接
                user_agent = websocket.request.headers.get('User-Agent', '')
                connection_info = await connection_manager.add_connection(
                    websocket, ConnectionType.UI, user_agent
                )
                
                # 发送初始状态
                await self._send_initial_ui_data(websocket, connection_info)
                
            else:
                # Picoclaw AI助手连接
                connection_info = await connection_manager.add_connection(
                    websocket, ConnectionType.PICOCLAW
                )
                
                # 通知所有UI客户端picoclaw已连接
                await connection_manager.send_status_update(True)
            
            # 处理消息循环
            async for message in websocket:
                await self._handle_message(message, websocket, connection_info)
                
        except websockets.exceptions.ConnectionClosed as e:
            self.logger.debug(f"连接正常关闭: {e}")
        except Exception as e:
            self.logger.error(f"处理连接时发生错误: {e}", exc_info=True)
        finally:
            # 清理连接
            if connection_info:
                removed_info = await connection_manager.remove_connection(websocket)
                
                # 如果是picoclaw断开，通知所有UI客户端
                if removed_info and removed_info.connection_type == ConnectionType.PICOCLAW:
                    await connection_manager.send_status_update(False)
    
    async def _send_initial_ui_data(self, websocket, connection_info: Any):
        """
        向UI客户端发送初始数据
        
        Args:
            websocket: WebSocket连接对象
            connection_info: 连接信息
        """
        try:
            # 发送连接状态
            status_msg = {
                "type": "status",
                "connected": connection_manager.is_picoclaw_connected()
            }
            await websocket.send(json.dumps(status_msg))
            
            # 发送地址信息
            await self._send_address_info(websocket)
            
            connection_info.connection_logger.message_sent("initial_data", 0)
            
        except Exception as e:
            self.logger.error(f"发送初始数据失败: {e}", exc_info=True)
    
    async def _send_address_info(self, websocket):
        """
        发送地址信息给UI客户端
        
        Args:
            websocket: WebSocket连接对象
        """
        try:
            from config import get_local_ips
            
            ips = get_local_ips()
            addresses = []
            primary_mobile_addr = None
            
            for name, ip in ips:
                if name == '推荐局域网':
                    primary_mobile_addr = f"http://{ip}:{config.WEB_PORT}"
                addresses.append({"name": name, "url": f"http://{ip}:{config.WEB_PORT}"})
            
            if not primary_mobile_addr:
                for name, ip in ips:
                    if ip != '127.0.0.1':
                        primary_mobile_addr = f"http://{ip}:{config.WEB_PORT}"
                        break
            
            if not primary_mobile_addr:
                primary_mobile_addr = f"http://127.0.0.1:{config.WEB_PORT}"
            
            addresses_msg = {
                "type": "addresses",
                "addresses": addresses,
                "primaryMobile": primary_mobile_addr
            }
            
            await websocket.send(json.dumps(addresses_msg))
            
        except Exception as e:
            self.logger.error(f"发送地址信息失败: {e}", exc_info=True)
    
    async def _handle_message(self, message: str, websocket, connection_info: Any):
        """
        处理收到的消息
        
        Args:
            message: 原始消息字符串
            websocket: WebSocket连接对象
            connection_info: 连接信息
        """
        try:
            # 记录收到的消息
            connection_info.connection_logger.message_received("raw", len(message))
            
            # 解析消息
            try:
                message_dict = json.loads(message)
            except json.JSONDecodeError as e:
                self.logger.error(f"消息JSON解析失败: {e}, 原始消息: {message[:100]}...")
                return
            
            # 根据连接类型处理消息
            if connection_info.connection_type == ConnectionType.UI:
                await self._handle_ui_message(message_dict, websocket, connection_info)
            elif connection_info.connection_type == ConnectionType.PICOCLAW:
                await self._handle_picoclaw_message(message_dict, websocket, connection_info)
                
        except Exception as e:
            self.logger.error(f"处理消息时发生错误: {e}", exc_info=True)
    
    async def _handle_ui_message(self, message_dict: Dict[str, Any], websocket, 
                               connection_info: Any):
        """
        处理来自UI的消息
        """
        try:
            # 验证并转换消息格式
            validation = picoclaw_handler.validate_ui_to_picoclaw(message_dict)
            
            if not validation.is_valid:
                self.logger.warning(f"UI消息验证失败: {validation.error_message}")
                # 发送错误回执给UI
                error_msg = {
                    "type": "error",
                    "content": f"消息格式错误: {validation.error_message}"
                }
                await websocket.send(json.dumps(error_msg))
                return
            
            # 发送给picoclaw
            if connection_manager.is_picoclaw_connected():
                success = await connection_manager.send_to_picoclaw(
                    validation.normalized_message
                )
                
                if success:
                    # 创建同步消息（用于多设备同步）
                    sync_msg = sync_handler.create_sync_message(
                        message_dict,
                        connection_info.device_name
                    )
                    
                    # 广播给其他UI客户端（除了发送者）
                    await connection_manager.broadcast_to_ui(
                        sync_msg,
                        exclude_websocket=websocket
                    )
                else:
                    self.logger.warning("向picoclaw发送消息失败")
                    # 发送失败通知给UI
                    await websocket.send(json.dumps({
                        "type": "error",
                        "content": "发送失败：与AI Agent的连接似乎断开了"
                    }))
            else:
                self.logger.warning("picoclaw未连接，无法发送消息")
                # 关键修改：明确告知UI Picoclaw未连接
                await websocket.send(json.dumps({
                    "type": "error",
                    "content": "发送失败：AI Agent (Picoclaw) 未连接"
                }))
                
        except Exception as e:
            self.logger.error(f"处理UI消息时发生错误: {e}", exc_info=True)
            # 异常情况也通知UI
            try:
                await websocket.send(json.dumps({
                    "type": "error",
                    "content": f"服务器内部错误: {str(e)}"
                }))
            except:
                pass
            
    async def _handle_picoclaw_message(self, message_dict: Dict[str, Any], websocket,
                                     connection_info: Any):
        """
        处理来自picoclaw的消息
        
        Args:
            message_dict: 消息字典
            websocket: WebSocket连接对象
            connection_info: 连接信息
        """
        try:
            # 验证并转换消息格式
            validation = picoclaw_handler.validate_picoclaw_to_ui(message_dict)
            
            if not validation.is_valid:
                self.logger.warning(f"Picoclaw消息验证失败: {validation.error_message}")
                return
            
            # 广播给所有UI客户端
            await connection_manager.broadcast_to_ui(validation.normalized_message)
            
        except Exception as e:
            self.logger.error(f"处理Picoclaw消息时发生错误: {e}", exc_info=True)
    
    async def start(self):
        """启动服务器"""
        try:
            # 打印启动横幅
            lan_ip = print_startup_banner(config)
            
            # 启动WebSocket服务器
            self.server = await websockets.serve(
                self.handle_connection,
                config.WS_HOST,
                config.WS_PORT,
                ping_interval=config.PING_INTERVAL
            )
            
            self.logger.info(f"WebSocket服务器已在 {config.WS_HOST}:{config.WS_PORT} 启动")
            self.logger.info(f"Web界面可在 http://127.0.0.1:{config.WEB_PORT} 访问")
            if lan_ip:
                self.logger.info(f"局域网访问: http://{lan_ip}:{config.WEB_PORT}")
            
            # 等待关闭信号
            await self.shutdown_event.wait()
            
            # 关闭服务器
            await self._shutdown()
            
        except Exception as e:
            self.logger.error(f"服务器启动失败: {e}", exc_info=True)
            raise
    
    async def _shutdown(self):
        """关闭服务器"""
        self.logger.info("正在关闭服务器...")
        
        # 关闭WebSocket服务器
        if self.server:
            self.server.close()
            await self.server.wait_closed()
            self.logger.info("WebSocket服务器已关闭")
        
        # 清理所有连接
        ui_connections = list(connection_manager.get_ui_connections().keys())
        for websocket in ui_connections:
            await connection_manager.remove_connection(websocket)
        
        if connection_manager.get_picoclaw_connection():
            await connection_manager.remove_connection(
                connection_manager.get_picoclaw_connection().websocket
            )
        
        self.logger.info("服务器关闭完成")


async def main():
    """主函数"""
    # 设置日志
    setup_logging()
    
    # 创建并启动服务器
    server = PicoclawServer()
    
    try:
        await server.start()
    except KeyboardInterrupt:
        logger.info("收到键盘中断，正在关闭...")
    except Exception as e:
        logger.error(f"服务器运行失败: {e}", exc_info=True)
        return 1
    
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))