"""
消息处理器模块
处理picoclaw消息格式的转换和验证
"""

import json
import logging
from typing import Dict, Any, Optional, Union
from dataclasses import dataclass

from config import config

logger = logging.getLogger(__name__)


@dataclass
class MessageValidationResult:
    """消息验证结果"""
    is_valid: bool
    error_message: Optional[str] = None
    normalized_message: Optional[Dict[str, Any]] = None


class PicoclawMessageHandler:
    """picoclaw消息处理器"""
    
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.PicoclawMessageHandler")
    
    def validate_ui_to_picoclaw(self, message: Union[str, Dict]) -> MessageValidationResult:
        """
        验证从UI发送到picoclaw的消息
        """
        try:
            # 如果是字符串，尝试解析为JSON
            if isinstance(message, str):
                try:
                    message_dict = json.loads(message)
                except json.JSONDecodeError:
                    return MessageValidationResult(
                        is_valid=False,
                        error_message="消息不是有效的JSON格式"
                    )
            else:
                message_dict = message
            
            # 检查必需字段
            required_fields = ["type", "content"]
            missing_fields = []
            for field in required_fields:
                if field not in message_dict:
                    missing_fields.append(field)
            
            if missing_fields:
                return MessageValidationResult(
                    is_valid=False,
                    error_message=f"消息缺少必需字段: {', '.join(missing_fields)}"
                )
            
            # 验证消息类型
            message_type = message_dict.get("type")
            if message_type not in ["message", "send"]:
                self.logger.warning(f"未知的消息类型: {message_type}")
            
            # 创建标准化消息（适配picoclaw格式）
            # 关键修改：Go代码 handleIncomingMessage 中会读取 msg["chat"]
            normalized = {
                "type": "message",
                "from": config.SENDER_ID,  # 对应 Go config 中的 AllowFrom
                "chat": config.LOCAL_USER_ID,  
                "content": message_dict.get("content", ""),
                "timestamp": message_dict.get("timestamp") or self._get_timestamp(),
                "id": message_dict.get("id") or self._generate_message_id()
            }
            
            # 可选字段处理
            # 关键修改：Go代码 msg["media"].([]interface{}) 强转需要确保这是个列表
            if "media" in message_dict:
                media_data = message_dict["media"]
                if isinstance(media_data, list):
                    normalized["media"] = media_data
                else:
                    normalized["media"] = [] # 如果格式不对，传空列表保证安全
            
            for field in ["sender", "isGroup"]:
                if field in message_dict:
                    normalized[field] = message_dict[field]
            
            self.logger.debug(f"UI→Picoclaw消息验证通过: {normalized.get('id')}")
            return MessageValidationResult(
                is_valid=True,
                normalized_message=normalized
            )
            
        except Exception as e:
            self.logger.error(f"验证UI→Picoclaw消息时出错: {e}", exc_info=True)
            return MessageValidationResult(
                is_valid=False,
                error_message=f"验证消息时发生错误: {str(e)}"
            )
    
    def validate_picoclaw_to_ui(self, message: Union[str, Dict]) -> MessageValidationResult:
        """
        验证从picoclaw发送到UI的消息
        """
        try:
            if isinstance(message, str):
                try:
                    message_dict = json.loads(message)
                except json.JSONDecodeError:
                    return MessageValidationResult(
                        is_valid=False,
                        error_message="消息不是有效的JSON格式"
                    )
            else:
                message_dict = message
            
            required_fields = ["type", "content"]
            missing_fields = []
            for field in required_fields:
                if field not in message_dict:
                    missing_fields.append(field)
            
            if missing_fields:
                return MessageValidationResult(
                    is_valid=False,
                    error_message=f"消息缺少必需字段: {', '.join(missing_fields)}"
                )
            
            # 创建标准化消息（适配UI格式）
            # 注意：Go Agent 发送的消息通常不包含 "from"，所以这里默认 "picoclaw" 是正确的
            normalized = {
                "type": "message",
                "content": message_dict.get("content", ""),
                "from": message_dict.get("from", "picoclaw"),
                "sender": message_dict.get("sender", "picoclaw"),
                "timestamp": message_dict.get("timestamp") or self._get_timestamp(),
                "id": message_dict.get("id") or self._generate_message_id()
            }
            
            for field in ["media", "isGroup"]:
                if field in message_dict:
                    normalized[field] = message_dict[field]
            
            self.logger.debug(f"Picoclaw→UI消息验证通过: {normalized.get('id')}")
            return MessageValidationResult(
                is_valid=True,
                normalized_message=normalized
            )
            
        except Exception as e:
            self.logger.error(f"验证Picoclaw→UI消息时出错: {e}", exc_info=True)
            return MessageValidationResult(
                is_valid=False,
                error_message=f"验证消息时发生错误: {str(e)}"
            )
    
    def convert_ui_to_picoclaw_format(self, ui_message: Dict[str, Any]) -> str:
        validation = self.validate_ui_to_picoclaw(ui_message)
        if not validation.is_valid:
            raise ValueError(f"消息验证失败: {validation.error_message}")
        return json.dumps(validation.normalized_message, ensure_ascii=False)
    
    def convert_picoclaw_to_ui_format(self, picoclaw_message: Dict[str, Any]) -> str:
        validation = self.validate_picoclaw_to_ui(picoclaw_message)
        if not validation.is_valid:
            raise ValueError(f"消息验证失败: {validation.error_message}")
        return json.dumps(validation.normalized_message, ensure_ascii=False)
    
    def _get_timestamp(self) -> int:
        import time
        return int(time.time())
    
    def _generate_message_id(self) -> str:
        import time
        import random
        timestamp = int(time.time() * 1000)
        random_part = random.randint(1000, 9999)
        return f"msg_{timestamp}_{random_part}"


class SyncMessageHandler:
    def __init__(self):
        self.logger = logging.getLogger(f"{__name__}.SyncMessageHandler")
    
    def create_sync_message(self, original_message: Dict[str, Any], 
                           device_name: str) -> Dict[str, Any]:
        try:
            sync_message = {
                "type": "sync_sent",
                "from_device": device_name,
                "message": original_message,
                "timestamp": self._get_timestamp(),
                "id": self._generate_sync_id()
            }
            return sync_message
        except Exception as e:
            self.logger.error(f"创建同步消息时出错: {e}", exc_info=True)
            return {
                "type": "sync_sent",
                "from_device": device_name,
                "message": original_message,
                "error": str(e)
            }
    
    def _get_timestamp(self) -> int:
        import time
        return int(time.time())
    
    def _generate_sync_id(self) -> str:
        import time
        import random
        timestamp = int(time.time() * 1000)
        random_part = random.randint(1000, 9999)
        return f"sync_{timestamp}_{random_part}"


picoclaw_handler = PicoclawMessageHandler()
sync_handler = SyncMessageHandler()