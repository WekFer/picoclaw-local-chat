# Picoclaw 本地聊天 Web 界面

一个完全在本地运行的**Web聊天界面**，伪装成 Whatsapp 用于连接 [Picoclaw AI助手](https://github.com/sipeed/picoclaw) 并进行实时对话。

## 🌟 核心功能

- **实时对话**：通过 WebSocket 与 AI 助手实时聊天
- **多设备同步**：可在手机、电脑等多台设备上同时使用，消息自动同步
- **美观界面**：暗色主题，支持 Markdown 渲染（代码块、列表等）
- **一键分享**：生成二维码，手机扫码即可在局域网内访问
- **完全本地**：数据不离开您的设备，隐私安全

## 🚀 快速开始

### 1. 准备环境
```bash
# 确保有 Python 3.7+ 环境
python --version

# 安装依赖（仅需 websockets 库）
pip install websockets
```

在 Picoclaw 的 config.json 中修改配置：
```json
"whatsapp": {
   "enabled": true,
   "bridge_url": "ws://127.0.0.1:3002",
   "allow_from": ["User","localuser@s.whatsapp.net"]
   }
```

（默认端口可在 `config.py` 中修改，如果有需要）

### 2. 启动服务

#### 方式一：使用启动器（推荐）
```bash
python launcher.py
```
启动后会**自动打开默认浏览器**访问 `http://localhost:8081`。

#### 方式二：Windows 用户快速启动
直接双击 **`run_script.bat`** 文件。

（注意 picoclaw 也要用 `picoclaw gateway` 命令启动网关）

### 3. 开始聊天

- Picoclaw 连接成功后，页面右上角状态点变**绿色**，显示"Picoclaw 已连接"
- 在输入框输入消息，按 **Ctrl+Enter**（默认）发送。可切换「发送」和「换行」的快捷键。
- 点击"点击生成二维码"按钮，可用手机扫码访问

## ⚠️ 重要注意事项

1. **这不是 AI 服务本身**  
   本项目只是"聊天窗口"，AI 大脑需要您另外运行 [Picoclaw Go 项目](https://github.com/picoclaw/go-picoclaw)。

2. **配置必须匹配**  
   确保 Picoclaw 配置中的 `ws://localhost:3002` 地址与本项目的 `config.py` 中 `WS_PORT` 设置一致。

3. **首次连接问题排查**
   - 状态一直是红色 → 检查 Picoclaw 是否成功启动并连接到正确端口
   - 无法访问 → 检查防火墙是否允许端口 `3002` 和 `8081` 的通信

4. **安全警告**  
   服务默认绑定 `0.0.0.0`，会暴露在局域网。**请勿将端口直接暴露到公网**，以免安全风险。

## 🛠️ 配置文件

主要配置项（`config.py`）：
```python
WS_PORT = 3002      # WebSocket 端口（Picoclaw 连接用）
WEB_PORT = 8081     # 网页访问端口
LOG_LEVEL = "INFO"  # 日志级别
```

可通过环境变量覆盖：
```bash
export WS_PORT=4000
export WEB_PORT=9090
export LOG_LEVEL=DEBUG
```