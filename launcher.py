#!/usr/bin/env python3
"""
启动器脚本
启动WebSocket服务器和Web界面服务器
"""

import asyncio
import subprocess
import sys
import os
import signal
import logging
import webbrowser
from pathlib import Path

from config import config, print_startup_banner
from logging_config import setup_logging

logger = logging.getLogger(__name__)


class Launcher:
    """应用启动器"""
    
    def __init__(self):
        self.processes = []
        self.shutdown_event = asyncio.Event()
        self.logger = logging.getLogger(f"{__name__}.Launcher")
        self.server = None
        
        # 设置信号处理
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """处理退出信号"""
        self.logger.info(f"收到退出信号 {signum}，正在关闭应用...")
        self.shutdown_event.set()
        if hasattr(self, 'server') and self.server:
            self.server.shutdown_event.set()
    
    async def start_websocket_server(self):
        """启动WebSocket服务器"""
        self.logger.info("启动WebSocket服务器...")
        
        # 导入并启动WebSocket服务器
        from server import PicoclawServer
        self.server = PicoclawServer()
        return await self.server.start()
    
    async def start_web_server(self):
        """启动Web界面服务器（使用Python内置HTTP服务器）"""
        self.logger.info("启动Web界面服务器...")
        
        try:
            import http.server
            import socketserver
            
            # 设置当前目录为项目根目录
            os.chdir(Path(__file__).parent)
            
            # 创建HTTP服务器
            handler = http.server.SimpleHTTPRequestHandler
            
            # 创建服务器
            with socketserver.TCPServer((config.WEB_HOST, config.WEB_PORT), handler) as httpd:
                self.logger.info(f"Web界面服务器已在 {config.WEB_HOST}:{config.WEB_PORT} 启动")
                self.logger.info(f"请访问 http://127.0.0.1:{config.WEB_PORT}")
                
                # 在后台运行服务器
                server_thread = asyncio.to_thread(httpd.serve_forever)
                server_task = asyncio.create_task(server_thread)
                
                # 等待关闭信号
                await self.shutdown_event.wait()
                
                # 关闭HTTP服务器
                httpd.shutdown()
                server_task.cancel()
                
                try:
                    await server_task
                except asyncio.CancelledError:
                    pass
                
                self.logger.info("Web界面服务器已关闭")
                
        except Exception as e:
            self.logger.error(f"启动Web界面服务器失败: {e}", exc_info=True)
            raise
            
    async def open_browser(self):
        """延迟后自动打开浏览器"""
        await asyncio.sleep(1.0)
        url = f"http://127.0.0.1:{config.WEB_PORT}"
        self.logger.info(f"正在自动打开浏览器访问: {url}")
        webbrowser.open(url)
    
    async def check_dependencies(self):
        """检查依赖"""
        self.logger.info("检查依赖...")
        
        required_packages = ["websockets"]
        missing_packages = []
        
        for package in required_packages:
            try:
                __import__(package)
                self.logger.debug(f"✓ {package} 已安装")
            except ImportError:
                missing_packages.append(package)
                self.logger.warning(f"✗ {package} 未安装")
        
        if missing_packages:
            self.logger.error(f"缺少依赖包: {', '.join(missing_packages)}")
            self.logger.info("请运行: pip install -r requirements.txt")
            return False
        
        return True
    
    async def run(self):
        """运行启动器"""
        self.logger.info("=" * 50)
        self.logger.info("🚀 Picoclaw Local Chat 启动器")
        self.logger.info("=" * 50)
        
        # 检查依赖
        if not await self.check_dependencies():
            return 1
            
        # 打印启动信息
        print_startup_banner(config)
        
        # 创建任务
        websocket_task = asyncio.create_task(self.start_websocket_server())
        web_task = asyncio.create_task(self.start_web_server())
        
        # 自动打开浏览器
        asyncio.create_task(self.open_browser())
        
        try:
            # 等待任意任务完成或收到关闭信号
            done, pending = await asyncio.wait(
                [websocket_task, web_task],
                return_when=asyncio.FIRST_COMPLETED
            )
            
            # 如果收到关闭信号，取消所有任务
            if self.shutdown_event.is_set():
                for task in pending:
                    task.cancel()
                
                # 等待任务取消完成
                await asyncio.gather(*pending, return_exceptions=True)
            
            # 检查是否有任务异常
            for task in done:
                if task.exception():
                    self.logger.error(f"任务异常: {task.exception()}", exc_info=True)
                    return 1
            
            return 0
            
        except KeyboardInterrupt:
            self.logger.info("收到键盘中断")
            return 0
        except Exception as e:
            self.logger.error(f"启动器运行失败: {e}", exc_info=True)
            return 1
        finally:
            # 清理进程
            for process in self.processes:
                if process.poll() is None:
                    process.terminate()
            
            self.logger.info("启动器关闭完成")


def main():
    """主函数"""
    # 设置日志
    setup_logging()
    
    # 创建并运行启动器
    launcher = Launcher()
    
    try:
        exit_code = asyncio.run(launcher.run())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.info("应用已关闭")
        sys.exit(0)
    except Exception as e:
        logger.error(f"应用启动失败: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()