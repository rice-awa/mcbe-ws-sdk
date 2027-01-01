---
template: home.html
hide: [navigation, toc]
---

# 用 **Python** 连接 Minecraft

面向 Minecraft 基岩版的 WebSocket SDK。用 Python 监听玩家事件、执行游戏命令，实时接收游戏数据。

<!-- example -->

```python
--8<-- "overrides/ping.py"
```

<!-- setup -->

## 运行示例 {#try-it}

[安装 SDK 并导入配套附加包](getting-started.md)，在目标世界中开启**实验 → 测试版 API（Beta APIs）**，然后启用行为包。没有开启 Beta APIs 时，脚本不会加载。将示例保存为 `server.py`，在运行 Minecraft 的电脑上执行 `python server.py`。

[开启 WebSockets](getting-started.md#run-player) 后，在游戏中执行 `/wsserver 127.0.0.1:8080`。协议协商完成后，在聊天栏输入 `!ping`。服务器会执行 `say Pong!`，世界里的所有玩家都能看到回复。

这个本地示例只接受一条指令。宿主负责决定哪些玩家可以使用命令，并管理应用状态。更多示例见[附加包示例服务器](getting-started.md)。

## 开发自己的宿主

先了解[连接的生命周期](architecture.md)，再尝试[订阅原生事件](native-events.md)或[添加附加包能力](extension-authors.md)。SDK 默认先与附加包完成 [MCBEWS/2 协议](protocol-v2.md)协商，再把玩家消息交给宿主。协议和 SDK 的版本独立编号。

请求失败时，可以[跟踪请求在网关中的处理过程](diagnostics.md)。升级前，先[确认 SDK 与附加包的配套版本](migration.md)。
