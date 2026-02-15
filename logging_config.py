"""
日志配置模块
提供统一的日志配置和管理
"""

import logging
import sys
from typing import Optional
from datetime import datetime

from config import config


class ColoredFormatter(logging.Formatter):
    """带颜色的日志格式化器"""
    
    COLORS = {
        'DEBUG': '\033[36m',      # 青色
        'INFO': '\033[32m',       # 绿色
        'WARNING': '\033[33m',    # 黄色
        'ERROR': '\033[31m',      # 红色
        'CRITICAL': '\033[35m',   # 紫色
        'RESET': '\033[0m'        # 重置颜色
    }
    
    def format(self, record):
        # 添加颜色
        color = self.COLORS.get(record.levelname, self.COLORS['RESET'])
        reset = self.COLORS['RESET']
        
        # 格式化时间
        record.asctime = datetime.fromtimestamp(record.created).strftime('%H:%M:%S')
        
        # 创建带颜色的消息
        message = super().format(record)
        colored_message = f"{color}{message}{reset}"
        
        return colored_message


def setup_logging(
    level: Optional[str] = None,
    log_file: Optional[str] = None,
    enable_console: bool = True
) -> logging.Logger:
    """
    设置日志配置
    
    Args:
        level: 日志级别 (DEBUG, INFO, WARNING, ERROR, CRITICAL)
        log_file: 日志文件路径，如果为None则不写入文件
        enable_console: 是否启用控制台输出
        
    Returns:
        根日志记录器
    """
    # 获取日志级别
    if level is None:
        level = config.LOG_LEVEL
    
    log_level = getattr(logging, level.upper(), logging.INFO)
    
    # 创建根日志记录器
    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    
    # 清除现有的处理器
    root_logger.handlers.clear()
    
    # 创建格式化器
    console_formatter = ColoredFormatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    file_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # 控制台处理器
    if enable_console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(log_level)
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)
    
    # 文件处理器
    if log_file:
        try:
            file_handler = logging.FileHandler(log_file, encoding='utf-8')
            file_handler.setLevel(log_level)
            file_handler.setFormatter(file_formatter)
            root_logger.addHandler(file_handler)
            logging.info(f"日志已启用文件输出: {log_file}")
        except Exception as e:
            logging.error(f"创建日志文件处理器失败: {e}")
    
    # 设置 websockets 库的日志级别
    logging.getLogger("websockets").setLevel(logging.WARNING)
    
    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    获取指定名称的日志记录器
    
    Args:
        name: 日志记录器名称
        
    Returns:
        日志记录器实例
    """
    return logging.getLogger(name)


# 模块级别的日志记录器
logger = get_logger(__name__)


class ConnectionLogger:
    """连接专用的日志记录器"""
    
    def __init__(self, connection_type: str, connection_id: str):
        """
        初始化连接日志记录器
        
        Args:
            connection_type: 连接类型 (ui, picoclaw)
            connection_id: 连接标识符
        """
        self.connection_type = connection_type
        self.connection_id = connection_id
        self.logger = get_logger(f"connection.{connection_type}.{connection_id}")
    
    def connected(self, extra_info: str = ""):
        """记录连接成功"""
        info = f"已连接 {extra_info}" if extra_info else "已连接"
        self.logger.info(f"✅ {info}")
    
    def disconnected(self, reason: str = ""):
        """记录断开连接"""
        reason_text = f" ({reason})" if reason else ""
        self.logger.info(f"❌ 已断开{reason_text}")
    
    def message_received(self, message_type: str, size: int):
        """记录收到消息"""
        self.logger.debug(f"📥 收到 {message_type} 消息 ({size} bytes)")
    
    def message_sent(self, message_type: str, size: int):
        """记录发送消息"""
        self.logger.debug(f"📤 发送 {message_type} 消息 ({size} bytes)")
    
    def error(self, error_msg: str, exc_info: bool = False):
        """记录错误"""
        self.logger.error(f"💥 {error_msg}", exc_info=exc_info)
    
    def warning(self, warning_msg: str):
        """记录警告"""
        self.logger.warning(f"⚠️ {warning_msg}")


# 初始化默认日志配置
setup_logging()