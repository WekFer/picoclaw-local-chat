/**
 * Picoclaw 本地聊天 - 前端 JavaScript
 * 处理 WebSocket 连接、消息收发和 UI 交互
 */

class PicoclawChat {
    constructor() {
        this.ws = null;
        this.reconnectAttempts = 0;
        this.maxReconnectAttempts = 10;
        this.reconnectDelay = 1000;
        this.messageCounter = 0;
        this.deviceName = this.getDeviceName();
        this.isConnected = false;
        this.picoclawConnected = false;

        // DOM 元素
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.messagesContainer = document.getElementById('messagesContainer');
        this.statusDot = document.getElementById('statusDot');
        this.statusText = document.getElementById('statusText');
        this.picoclawStatus = document.getElementById('picoclawStatus');
        this.connectedDevices = document.getElementById('connectedDevices');
        this.currentDevice = document.getElementById('currentDevice');
        this.addressList = document.getElementById('addressList');
        this.messageForm = document.getElementById('messageForm');
        this.notification = document.getElementById('notification');
        this.sendModeToggle = document.getElementById('sendModeToggle');
        this.sendTip = document.getElementById('sendTip');

        // 发送模式：false 为 Enter 换行，true 为 Enter 发送
        this.enterToSend = localStorage.getItem('enterToSend') === 'true';

        // 初始化
        this.init();
    }

    /**
     * 初始化应用
     */
    init() {
        this.initSendMode();
        this.setupEventListeners();
        this.updateDeviceInfo();
        this.connectWebSocket();
        this.showNotification('应用已启动', 'info');
    }

    /**
     * 设置事件监听器
     */
    setupEventListeners() {
        // 阻止表单的默认提交行为（安全措施）
        this.messageForm.addEventListener('submit', (e) => {
            e.preventDefault();
        });

        // 将发送按钮的类型改为 button，防止按回车键时触发表单提交
        this.sendBtn.type = 'button';

        // 为发送按钮添加点击事件
        this.sendBtn.addEventListener('click', (e) => {
            e.preventDefault();
            this.sendMessage();
        });

        // 发送模式切换
        this.sendModeToggle.addEventListener('change', (e) => {
            this.enterToSend = e.target.checked;
            localStorage.setItem('enterToSend', this.enterToSend);
            this.updateSendTip();
        });

        // 处理文本区域的按键事件
        this.messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') {
                const isModifierPressed = e.ctrlKey || e.metaKey || e.shiftKey;

                if (this.enterToSend) {
                    // 默认 Enter 发送模式
                    if (isModifierPressed) {
                        // 组合键换行
                        this.insertNewLine(e);
                    } else {
                        // 纯 Enter 发送
                        e.preventDefault();
                        this.sendMessage();
                    }
                } else {
                    // 默认 Enter 换行模式 (用户原始需求)
                    if (isModifierPressed) {
                        // 组合键发送
                        e.preventDefault();
                        this.sendMessage();
                    } else {
                        // 纯 Enter 换行
                        this.insertNewLine(e);
                    }
                }
            }
        });

        // 窗口关闭时断开连接
        window.addEventListener('beforeunload', () => {
            if (this.ws) {
                this.ws.close();
            }
        });
    }

    /**
     * 初始化发送模式 UI
     */
    initSendMode() {
        this.sendModeToggle.checked = this.enterToSend;
        this.updateSendTip();
    }

    /**
     * 更新发送模式提示文案
     */
    updateSendTip() {
        if (this.enterToSend) {
            this.sendTip.textContent = '当前: Enter 发送, Ctrl+Enter 换行';
        } else {
            this.sendTip.textContent = '当前: Enter 换行, Ctrl+Enter 发送';
        }
    }

    /**
     * 在光标处插入换行
     */
    insertNewLine(e) {
        e.preventDefault();
        const start = this.messageInput.selectionStart;
        const end = this.messageInput.selectionEnd;
        const text = this.messageInput.value;
        this.messageInput.value = text.substring(0, start) + '\n' + text.substring(end);
        this.messageInput.selectionStart = this.messageInput.selectionEnd = start + 1;
        this.messageInput.dispatchEvent(new Event('input', { bubbles: true }));
    }

    /**
     * 获取设备名称
     */
    getDeviceName() {
        const userAgent = navigator.userAgent;
        let deviceName = '';

        // 检测设备类型
        if (/iPhone|iPad|iPod/.test(userAgent)) {
            deviceName = 'iOS 设备';
        } else if (/Android/.test(userAgent)) {
            deviceName = 'Android 设备';
        } else if (/Mac/.test(userAgent)) {
            deviceName = 'Mac 设备';
        } else if (/Windows/.test(userAgent)) {
            deviceName = 'Windows 设备';
        } else if (/Linux/.test(userAgent)) {
            deviceName = 'Linux 设备';
        } else {
            deviceName = '未知设备';
        }

        // 检测浏览器
        let browser = '';
        if (/Edg\//.test(userAgent)) {
            browser = 'Edge';
        } else if (/Chrome\//.test(userAgent)) {
            browser = 'Chrome';
        } else if (/Safari\//.test(userAgent) && !/Chrome\//.test(userAgent)) {
            browser = 'Safari';
        } else if (/Firefox\//.test(userAgent)) {
            browser = 'Firefox';
        }

        return browser ? `${deviceName} (${browser})` : deviceName;
    }

    /**
     * 更新设备信息
     */
    updateDeviceInfo() {
        this.currentDevice.textContent = this.deviceName;
    }

    /**
     * 连接 WebSocket
     */
    connectWebSocket() {
        const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
        const wsUrl = `${protocol}//${window.location.host.replace(/:.*/, '')}:3002/ui`;

        console.log(`正在连接到 WebSocket: ${wsUrl}`);
        this.updateConnectionUI(false);

        try {
            this.ws = new WebSocket(wsUrl);

            this.ws.onopen = () => {
                console.log('WebSocket 连接成功');
                this.isConnected = true;
                this.reconnectAttempts = 0;
                this.showNotification('已连接到服务器', 'info');
            };

            this.ws.onmessage = (event) => {
                this.handleMessage(event.data);
            };

            this.ws.onclose = (event) => {
                console.log('WebSocket 连接关闭', event.code, event.reason);
                this.isConnected = false;
                this.updateConnectionUI(false);

                // 尝试重连
                if (this.reconnectAttempts < this.maxReconnectAttempts) {
                    this.reconnectAttempts++;
                    const delay = this.reconnectDelay * Math.min(this.reconnectAttempts, 5);
                    console.log(`将在 ${delay}ms 后尝试重连 (尝试 ${this.reconnectAttempts}/${this.maxReconnectAttempts})`);

                    setTimeout(() => {
                        this.connectWebSocket();
                    }, delay);
                } else {
                    this.showNotification('连接失败', 'error');
                }
            };

            this.ws.onerror = (error) => {
                console.error('WebSocket 错误:', error);
                this.showNotification('连接错误', 'error');
            };

        } catch (error) {
            console.error('创建 WebSocket 连接失败:', error);
            this.showNotification('创建连接失败', 'error');
        }
    }

    /**
     * 处理收到的消息
     */
    handleMessage(data) {
        try {
            const message = JSON.parse(data);
            console.log('收到消息:', message);

            switch (message.type) {
                case 'status':
                    this.handleStatusMessage(message);
                    break;

                case 'addresses':
                    this.handleAddressesMessage(message);
                    break;

                case 'message':
                    this.handleChatMessage(message);
                    break;

                case 'sync_sent':
                    this.handleSyncMessage(message);
                    break;

                // 新增：处理错误消息
                case 'error':
                    this.showNotification(message.content, 'error');
                    // 可选：在这里移除最后一条用户发送的消息，或者标记为红色
                    break;

                default:
                    console.warn('未知消息类型:', message.type);
            }

        } catch (error) {
            console.error('解析消息失败:', error, '原始数据:', data);
        }
    }

    /**
     * 处理状态消息
     */
    handleStatusMessage(message) {
        this.updateConnectionUI(message.connected);

        // 更新连接设备数量
        if (message.connectedDevices !== undefined) {
            this.connectedDevices.textContent = message.connectedDevices;
        }
    }

    /**
     * 处理地址消息
     */
    handleAddressesMessage(message) {
        this.addressList.innerHTML = '';

        // 存储服务端推荐的最佳局域网地址供二维码使用
        if (message.primaryMobile) {
            window.primaryMobileAddress = message.primaryMobile;
        }

        if (message.addresses && message.addresses.length > 0) {
            message.addresses.forEach(addr => {
                const li = document.createElement('li');

                const nameSpan = document.createElement('span');
                nameSpan.textContent = addr.name + ': ';

                // 关键点：必须在文本节点中包含 URL，以便 index.html 的 getAddr() 能找到它
                const urlSpan = document.createElement('span');
                urlSpan.textContent = addr.url;
                urlSpan.style.marginRight = '10px';

                const button = document.createElement('button');
                button.className = 'copy-btn';
                button.textContent = '复制';
                button.onclick = () => this.copyToClipboard(addr.url);

                li.appendChild(nameSpan);
                li.appendChild(urlSpan);
                li.appendChild(button);
                this.addressList.appendChild(li);
            });
        } else {
            const li = document.createElement('li');
            li.textContent = '无可用地址';
            li.style.color = '#999';
            this.addressList.appendChild(li);
        }
    }

    /**
     * 处理聊天消息
     */
    handleChatMessage(message) {
        // 隐藏空状态
        const emptyState = this.messagesContainer.querySelector('.empty-state');
        if (emptyState) {
            emptyState.style.display = 'none';
        }

        // 创建消息元素
        const messageElement = this.createMessageElement(message);
        this.messagesContainer.appendChild(messageElement);

        // 滚动到底部
        this.scrollToBottom();

        // 播放通知音（可选）
        if (message.from !== 'user' && !document.hidden) {
            this.playNotificationSound();
        }
    }

    /**
     * 处理同步消息
     */
    handleSyncMessage(message) {
        if (message.from_device !== this.deviceName) {
            const syncElement = document.createElement('div');
            syncElement.className = 'sync-message';
            syncElement.innerHTML = `<i class="fas fa-sync-alt"></i> ${message.from_device} 发送了一条消息`;
            this.messagesContainer.appendChild(syncElement);

            // 滚动到底部
            this.scrollToBottom();
        }
    }

    /**
     * 创建消息元素
     */
    createMessageElement(message) {
        const isUser = message.from === 'user';

        const row = document.createElement('div');
        row.className = `msg-row ${isUser ? 'user' : 'picoclaw'}`;

        const avatar = document.createElement('div');
        avatar.className = 'avatar';
        if (!isUser) {
            avatar.innerText = "🤖";
        }

        const bubbleContainer = document.createElement('div');
        bubbleContainer.className = 'bubble-container';

        const headerRow = document.createElement('div');
        headerRow.className = 'header-row';

        const sender = document.createElement('div');
        sender.className = 'sender-name';
        sender.textContent = isUser ? '你' : (message.sender || message.from || 'Picoclaw');

        const btnHeader = document.createElement('div');
        btnHeader.className = 'bubble-header';

        const copyBtn = document.createElement('button');
        copyBtn.className = 'copy-btn';
        copyBtn.innerText = '复制内容';
        const rawText = message.content || '';
        copyBtn.onclick = () => {
            navigator.clipboard.writeText(rawText).then(() => {
                const originalText = copyBtn.innerText;
                copyBtn.innerText = '已复制!';
                copyBtn.style.background = "#3ba55c";
                setTimeout(() => {
                    copyBtn.innerText = originalText;
                    copyBtn.style.background = "";
                }, 1500);
            }).catch(err => {
                console.error('复制失败:', err);
                if (this.showNotification) this.showNotification('复制失败', 'error');
            });
        };

        btnHeader.appendChild(copyBtn);

        headerRow.appendChild(sender);
        headerRow.appendChild(btnHeader);

        const bubble = document.createElement('div');
        bubble.className = 'bubble markdown-content';

        try {
            if (window.marked) {
                bubble.innerHTML = window.marked.parse(message.content || '');
            } else {
                bubble.textContent = message.content || '';
            }
        } catch (error) {
            console.error('解析 Markdown 失败:', error);
            bubble.textContent = message.content || '';
        }

        bubbleContainer.appendChild(headerRow);
        bubbleContainer.appendChild(bubble);

        if (isUser) {
            row.appendChild(bubbleContainer);
            row.appendChild(avatar); // 如果要在右边显示用户头像可以在此去掉样式隐藏
        } else {
            row.appendChild(avatar);
            row.appendChild(bubbleContainer);
        }

        return row;
    }

    /**
     * 发送消息
     */
    sendMessage() {
        const content = this.messageInput.value.trim();

        if (!content) {
            return;
        }

        if (!this.isConnected) {
            this.showNotification('未连接到服务器', 'error');
            return;
        }

        if (!this.picoclawConnected) {
            this.showNotification('Picoclaw 未连接', 'warning');
            return;
        }

        // 创建消息对象
        const message = {
            type: 'message',
            content: content,
            timestamp: Math.floor(Date.now() / 1000),
            id: `msg_${Date.now()}_${this.messageCounter++}`
        };

        // 发送消息
        try {
            this.ws.send(JSON.stringify(message));

            // 立即在本地显示消息
            const localMessage = {
                type: 'message',
                from: 'user',
                content: content,
                timestamp: message.timestamp,
                id: message.id
            };
            this.handleChatMessage(localMessage);

            // 清空输入框
            this.messageInput.value = '';
            this.messageInput.focus();

        } catch (error) {
            console.error('发送消息失败:', error);
            this.showNotification('发送消息失败', 'error');
        }
    }

    /**
     * 更新连接状态显示
     */
    updateConnectionUI(connected) {
        this.picoclawConnected = connected;

        if (connected) {
            this.statusText.textContent = 'Picoclaw 已连接';
            this.statusDot.classList.add('connected');
            this.sendBtn.disabled = false;
            this.messageInput.disabled = false;
        } else {
            this.statusText.textContent = 'Picoclaw 未连接';
            this.statusDot.classList.remove('connected');
            this.sendBtn.disabled = true;
            this.messageInput.disabled = true;
        }
    }

    /**
     * 显示通知
     */
    showNotification(text, type = 'info') {
        this.notification.textContent = text;
        this.notification.className = 'notification';

        // 添加类型类名
        this.notification.classList.add(type);

        // 显示通知
        setTimeout(() => {
            this.notification.classList.add('show');
        }, 10);

        // 自动隐藏
        setTimeout(() => {
            this.notification.classList.remove('show');
        }, 3000);
    }

    /**
     * 复制到剪贴板
     */
    copyToClipboard(text) {
        navigator.clipboard.writeText(text).then(() => {
            this.showNotification('地址已复制到剪贴板', 'info');
        }).catch(err => {
            console.error('复制失败:', err);
            this.showNotification('复制失败', 'error');
        });
    }

    /**
     * 滚动到底部
     */
    scrollToBottom() {
        this.messagesContainer.scrollTop = this.messagesContainer.scrollHeight;
    }

    /**
     * 播放通知音
     */
    playNotificationSound() {
        // 创建简单的通知音
        try {
            const audioContext = new (window.AudioContext || window.webkitAudioContext)();
            const oscillator = audioContext.createOscillator();
            const gainNode = audioContext.createGain();

            oscillator.connect(gainNode);
            gainNode.connect(audioContext.destination);

            oscillator.frequency.value = 800;
            oscillator.type = 'sine';

            gainNode.gain.setValueAtTime(0.3, audioContext.currentTime);
            gainNode.gain.exponentialRampToValueAtTime(0.01, audioContext.currentTime + 0.1);

            oscillator.start(audioContext.currentTime);
            oscillator.stop(audioContext.currentTime + 0.1);
        } catch (error) {
            console.log('无法播放通知音:', error);
        }
    }
}

// 页面加载完成后初始化应用
document.addEventListener('DOMContentLoaded', () => {
    window.chatApp = new PicoclawChat();
});

// 导出全局对象
if (typeof module !== 'undefined' && module.exports) {
    module.exports = PicoclawChat;
}

