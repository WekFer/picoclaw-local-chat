"""
配置模块
处理项目配置和常量定义
"""

import os
from dataclasses import dataclass
from typing import List, Tuple
import logging

logger = logging.getLogger(__name__)


@dataclass
class Config:
    """项目配置"""
    # WebSocket 服务器配置
    WS_HOST: str = "0.0.0.0"
    WS_PORT: int = 3002  # 区别于 nanobot 的 3001
    
    # Web 界面配置
    WEB_HOST: str = "0.0.0.0"
    WEB_PORT: int = 8081  # 区别于 nanobot 的 8080
    
    # 消息配置
    LOCAL_USER_ID: str = "localuser@s.whatsapp.net"
    SENDER_ID: str = "User"  # 发送消息时的身份标识，对应 picoclaw 配置中的 allowFrom
    
    # 日志配置
    LOG_LEVEL: str = "INFO"
    
    # 连接配置
    RECONNECT_INTERVAL: int = 5  # 重连间隔（秒）
    PING_INTERVAL: int = 30  # WebSocket ping 间隔（秒）
    
    def __post_init__(self):
        """初始化后处理"""
        self._load_from_env()
    
    def _load_from_env(self):
        """从环境变量加载配置"""
        env_vars = {
            "WS_PORT": os.getenv("WS_PORT"),
            "WEB_PORT": os.getenv("WEB_PORT"),
            "LOG_LEVEL": os.getenv("LOG_LEVEL"),
            "LOCAL_USER_ID": os.getenv("LOCAL_USER_ID"),
        }
        
        for key, value in env_vars.items():
            if value is not None:
                try:
                    if key in ["WS_PORT", "WEB_PORT"]:
                        setattr(self, key, int(value))
                    else:
                        setattr(self, key, value)
                    logger.debug(f"从环境变量加载配置: {key}={value}")
                except ValueError as e:
                    logger.warning(f"环境变量 {key}={value} 格式错误: {e}")


def get_local_ips() -> List[Tuple[str, str]]:
    """
    获取本机所有可能的 IP 地址，并智能过滤虚拟网卡
    """
    import socket
    
    ips = [("本机访问", "127.0.0.1")]
    lan_ips = []
    
    try:
        hostname = socket.gethostname()
        all_ips = socket.gethostbyname_ex(hostname)[2]
        
        for ip in all_ips:
            # 过滤掉回环和常见的虚拟网卡/代理 IP (比如 Clash 的 198.18.x.x)
            if not ip.startswith("127.") and not ip.startswith("198.18.") and not ip.startswith("169.254."):
                lan_ips.append(ip)
                
        # 尝试智能测探
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        primary_ip = None
        try:
            s.connect(("8.8.8.8", 80))
            detected_ip = s.getsockname()[0]
            if not detected_ip.startswith("127.") and not detected_ip.startswith("198.18."):
                primary_ip = detected_ip
        except Exception:
            pass
        finally:
            s.close()
            
        # 如果测探到的不是代理 IP，把它放首位
        if primary_ip and primary_ip in lan_ips:
            lan_ips.remove(primary_ip)
            lan_ips.insert(0, primary_ip)
        elif primary_ip:
            lan_ips.insert(0, primary_ip)
            
        # 再对私有网段提权 (192.168.x.x)
        lan_ips.sort(key=lambda ip: 0 if ip.startswith("192.168.") else 1)
        
        for ip in lan_ips:
            ips.append(("局域网", ip))
            
    except Exception as e:
        logger.error(f"获取本地 IP 地址失败: {e}")
        
    # 如果没找到，退回 127.0.0.1
    return ips


def print_startup_banner(config: Config):
    """打印启动横幅"""
    ips = get_local_ips()
    
    banner = f"""
{'═' * 50}
🚀 Picoclaw 本地轻量版聊天界面已启动

📡 WebSocket 桥接服务:
    Picoclaw 配置地址: ws://127.0.0.1:{config.WS_PORT}

🌐 Web 界面访问地址:
   Web界面可在: http://127.0.0.1:{config.WEB_PORT}
"""
    
    # 添加局域网地址
    lan_ip = None
    for desc, ip in ips:
        if desc == "局域网" and ip != "127.0.0.1":
            lan_ip = ip
            break
    
    if lan_ip:
        banner += f"   局域网  : http://{lan_ip}:{config.WEB_PORT}\n"
    
    banner += f"{'═' * 50}\n"
    
    print(banner)
    
    return lan_ip


# 全局配置实例
config = Config()