# 升级到当前 SDK

本指南适用于切换部署或从已停用的 V1 API 迁移。当前 SDK 使用 MCBEWS/2，
服务入口只保留 `McbeServer`。部署时优先使用同一次构建的 Python wheel 和附加包。

下文标记为**已删除**的符号和路由，在当前版本中已经不存在，列出来只是为了帮助现有宿主找到替代项。

## 变化概览

| 领域 | 旧宿主 | 当前版本 |
| --- | --- | --- |
| Python 入口 | `McbeServerFacade`；部分开发版本还提供 `McbeServer` | 只保留 `McbeServer` |
| 调度 | `legacy` 串行回调或 `reliable` 队列 | 始终使用 SDK 托管的队列 |
| 协议 | 默认 MCBEWS/1，显式启用 MCBEWS/2 | 当前使用 V2（MCBEWS/2），默认在协商后运行业务 |
| 协议协商 | 探测完成前业务仍可运行 | 默认在 `READY_V2` 后执行业务 |
| 回退 | 旧附加包继续使用已知 v1 方法 | 不回退到 MCBEWS/1 |
| 附加包路由 | `mcbews:bridge_req`、`mcbews:text_resp`、UI/会话路由 | 只识别 `mcbews:negotiate_v2`、`mcbews:packet_v2` |
| 宿主业务 DTO | SDK 自带 UI 聊天、会话、审批、文本响应 | 已删除；改为宿主自己的 V2 方法 |
| 流式 | 在 v2 路径上协商 `stream/1` | 唯一路径上的 `stream/1` |

## 连接就绪时机

现有宿主（包括 `McbeServer(v2=None)`）仍默认使用 `v2_policy="required"`。
仅需原生功能时选择 `disabled`；允许附加包暂时不可用时选择 `optional`。
这两种模式下，`on_connected` 都不代表附加包已就绪。请改用[会话事件与显式重试](native-events.md)，
并按世界重新授权。V2 未就绪时调用能力会立即失败；要等待正在进行的协商，显式调用 `await server.v2.ready(state.id)`。
回退时恢复 `required` 并重连即可，无需更改附加包或线协议。

以下生命周期与兼容性表适用于 `required`：

```text
WS_TRANSPORT_CONNECTED → NEGOTIATING → READY_V2 → CLOSING → CLOSED
                              └────────→ REJECTED ────────→ CLOSED
```

- `WS_TRANSPORT_CONNECTED` 只说明传输已经建立，连接还没有为业务做好准备。
- 处于 `NEGOTIATING` 时，SDK 只处理协商帧、必要的控制帧，以及已匹配请求的原生
  `commandResponse` / `error`；业务帧会被丢弃，不会缓存后重放。
- `on_connected` 在 `READY_V2` 时只触发一次。被拒绝的连接不会触发业务
  `on_connected`，因此也不会出现单独、没有配对的业务 `on_disconnected`。
- 失败时 WebSocket 以 `1008` 关闭，并附带一个简短的原因标识。

| 对端组合 | 结果 | 业务副作用 |
| --- | --- | --- |
| 当前宿主 + 当前附加包 | 完成 MCBEWS/2 协议协商 | `READY_V2` 后允许 |
| 当前宿主 + 仅支持 MCBEWS/1 的附加包 | `UNSUPPORTED_PROTOCOL` 或 `NEGOTIATION_TIMEOUT`，随后关闭 | 无 |
| 当前宿主 + 无附加包 | 超时后关闭 | 无；`!wscmd` 不执行 |
| 仅支持 MCBEWS/1 的宿主 + 当前附加包 | 附加包记录并拒绝 V1 事件 | 无；附加包无法关闭不属于它的 WebSocket |
| 就绪后收到 MCBEWS/1 业务帧 | 拒绝 | 无 |

跨语言自动化测试跑过两个方向：当前 Python SDK 搭配 `v0.3.0rc1` 附加包路由器，
以及 `v0.3.0rc1` SDK 搭配当前路由器。两种 MCBEWS/2 组合均能协商就绪，
传输请求、通知和流，未知方法返回 `UNSUPPORTED_METHOD`。
部署仍优先使用同一次构建的产物，并在目标游戏中验证。

常见拒绝原因：`UNSUPPORTED_PROTOCOL`、`NEGOTIATION_TIMEOUT`、
`NEGOTIATION_CONFIRMATION_TIMEOUT`、`NEGOTIATION_BUSY`、`INVALID_NEGOTIATION`、
`SESSION_INVALID`。

原生基岩 WebSocket 的 `header.version = 1` 属于游戏协议，与 MCBEWS/1 无关，
保持 Bedrock 的定义不变。

## 已删除的 Python API

### 入口与调度

| 已删除 | 替代 |
| --- | --- |
| `McbeServerFacade` | `McbeServer` |
| `DispatchSettings(mode="legacy" \| "reliable")` 开关 | 已删除；`McbeServer` 始终使用 SDK 托管的队列 |
| `ConnectionHook.on_ui_chat_reassembled` | 已删除；使用原生事件或宿主自己的 V2 方法 |
| `AddonControlHook` | 已删除 |
| `LegacyUiChatHook`、`LegacyUiChatHookAdapter` | 已删除 |
| `V2Bridge(negotiate=False)` | 已删除；连接建立时自动协商协议 |
| 公开手动激活 `V2Bridge.activate(...)` | 已删除；端点由协议协商流程安装 |

`ConnectionHook` 现在只有五个生命周期钩子：`on_connected`、`on_disconnected`、
`on_player_message`、`on_command_response`、`on_error`。`NoOpHook` 实现全部五个。

### 旧协议表面

| 已删除 | 说明 |
| --- | --- |
| `mcbe_ws_sdk.profiles.mcbews_v1.*` | 不再有 v1 profile、清单、向量、编解码与投递 |
| `MCBEWS_V1`、`McbewsV1Profile`、`McbewsV1Protocol` | 已删除 |
| `McbewsV1Delivery` | 使用 `McbeOutboundDelivery` / `V2Endpoint` |
| `mcbe_ws_sdk.extensions.mcbews_v1.*` | 已删除 |
| v1 桥编解码与线向量 | 旧帧只被拒绝，不再解码执行 |

完整命令默认预算降为 400 个 UTF-8 字节。如果宿主已将 `FlowControlSettings.command_line_byte_budget` 显式设为 461，请移除该设置以使用新默认值。升级前请检查超过 400 字节的原生命令：超出预算时会直接报错。协议上限仍为 461 字节。

### 附加包桥与宿主业务辅助

| 已删除 | 替代 |
| --- | --- |
| `AddonBridgeService` | `server.v2`（`V2Bridge`） |
| `AddonBridgeClient`、`ConnectionAddonBridgeClient` | `V2Bridge.request` / `V2Bridge.stream` |
| `AddonBridgeSettings`、`AddonMessageResult`、`GatewaySettings.addon` | 已删除；传输设置保留在 `GatewaySettings` |
| `UiChatMessage`、`ToolPlayerMessage` | 已删除 |
| `SessionRequest`、`SessionResponse`、`ApprovalDecision`、`SessionError` | 已删除 |
| `TextResponseChunk`、`TextResponseMessage`、`TokenUsage`、文本响应编解码 | 已删除 |
| `mcbews:bridge_req`、`mcbews:session_req`、`mcbews:text_resp` | 已删除；只记录拒绝，零副作用 |

如果宿主仍然需要会话、审批、UI 聊天或文本响应这类语义，请自行把它们实现为普通的 MCBEWS/2
方法和通知，放进自己的能力注册表。SDK 不再提供这些业务 DTO、通道和聚合入口。

## 已删除的附加包 API 与路由

| 已删除 | 替代 |
| --- | --- |
| `setCapabilityHandler` 聚合入口 | `registerCapability(name, handler, options)` |
| `mcbews:bridge_req` 解析器与响应发送器 | `mcbews:negotiate_v2` + `mcbews:packet_v2` 载体 |
| `preReadyQueue` 业务积压 | 已删除；就绪前业务直接丢弃 |
| `activateV2Bridge` 公开手动激活 | 已删除；世界加载后自动激活 |
| `mcbews:text_resp` 订阅 | 已删除 |
| `responseSync.ts` / `extensions/textResponse.ts` | 已删除 |
| `chunkBridgePayload`、`chunkUiChatPayload` | 已删除；保留 `utf8ByteLength` 与中性限制常量 |
| `MCBEWS\|BRIDGE`、`MCBEWS\|UI_CHAT`、`MCBEWS\|SESSION`、`MCBEWS\|TOOL_APPROVE` | 已删除；不再产出或接受 |

`getV2Endpoint(epoch)`、`registerCapability`、`unregisterCapability`、
`registerV2Stream` 与只读能力注册表保留。上行走传输仍使用模拟玩家
`MCBEWS_BRIDGE`；该名称只是传输归属，不是认证身份。

## 迁移步骤

### 1. 替换入口

```python
# 旧
server = McbeServerFacade(hook=hook)

# 新
server = McbeServer(hook=hook)
```

不要自己在钩子外再创建后台任务。SDK 托管的队列会让读取循环在钩子等待命令或能力回复时继续工作。

### 2. 替换能力调用

```python
# 旧
service = AddonBridgeService(AddonBridgeSettings())
response = await service.request(state, "get_player_snapshot", params)

# 新
response = await server.v2.request(
    state.id, "get_player_snapshot", {"target": player_name}
)
```

新的调用返回响应信封，成功时的数据在 `result` 中。远端协议失败会抛出带 `code` 的
`RemoteCallError`。不再有 v1 的结果包装。

### 3. 替换能力注册

Python：

```python
registration = server.v2.registry.register("demo.echo", handler, validate=validate)
```

附加包：

```typescript
import { registerCapability } from "./bridge/router";

const registration = registerCapability("demo.echo", (_method, payload, context) => ({
  text: payload.text,
  metadata: context.metadata,
}));
```

注册同名能力时必须传入 `replace: true` 才会覆盖。注销只影响之后的调用。

### 4. 替换 UI / 会话 / 审批 / 文本响应流程

把每个流程建模为 V2 方法或通知：

- UI 提交是附加包发往 Python 处理器的请求；
- 审批决定是带有自定义稳定方法名与 schema 的请求或通知；
- 流式文本使用 `stream/1` 生产者/消费者，而不是分片的 `mcbews:text_resp`；
- 面向玩家的渲染仍由宿主的 `ResponseSink` 负责。

SDK 不再解释这些载荷，也不再提供对应的类型化 DTO。

### 5. 安装配套附加包

[下载配套附加包或从源码构建](getting-started.md)，使它与 Python wheel 来自同一个源码提交。
如果已经安装附加包，导入新构建前先[替换已安装的包](#replace-addon)。

## 版本号分别表示什么

| 版本轴 | 当前值 | 含义 |
| --- | --- | --- |
| Python SDK | `0.4.5` | 下行完整命令默认预算为 400 个 UTF-8 字节 |
| npm 项目 | `0.4.5` | 附加包构建项目，标记为 private，不向 npm 发布 |
| Pack header 与 modules | `1.1.4` | 行为包、资源包的部署版本 |
| 线协议 | `MCBEWS/2` | 消息与协商规范 |
| Script API 依赖 | server `2.8.0`、server-ui `2.1.0` | 游戏提供的 API |
| Gametest | pack `1.0.0-beta`；npm `1.0.0-beta.1.26.30-stable` | 引擎模块声明与配套开发包 |
| 最低引擎 | `[1, 26, 30]` | 声明的游戏目标，实际游戏构建仍需单独验证 |

Pack 版本由三个整数组成，不能带 SDK 的预发布后缀。请把同一个发布版本的 Python 包和附加包放在一起保存。
升级 Script API 依赖既不会改变线协议，也不决定 SDK 的发布版本。

`1.1.3` 附加包可以接收 SDK `0.4.5` 发出的较短命令，升级 Python 宿主时无需替换。`1.1.4` 附加包的 TypeScript 下行分片函数也采用新默认值。

<a name="replace-addon"></a>

## 替换已安装的附加包

如果尚未安装 MCBE-WS-SDK，直接按[首次安装步骤](getting-started.md#world-setup)启用。
如果附加包早于 `1.1.3`，请更新到 `1.1.4`，或用 SDK `0.4.5` 重新构建自定义包。只升级 Python 无法替换游戏内负责上行回执的 `tell` 发送逻辑。
同一版本的默认包、精简包和沿用仓库清单的自定义包仍共用相同的标识和版本。
[UUID 相同时，Minecraft 会忽略版本相同或更低的导入](https://learn.microsoft.com/en-us/minecraft/creator/reference/content/addonsreference/packmanifest?view=minecraft-bedrock-stable#header)。
按以下步骤可完整升级、切换同版本变体，或回退到较早的版本。

1. 停止 Python 宿主，退出受影响的世界，备份这些世界，并保留原来的 `.mcaddon` 文件以便回退。
2. 在每个使用 MCBE-WS-SDK 的世界中停用对应的行为包和资源包。
   如果资源包还在全局启用，也要停用。
3. 使用所在平台的存储管理功能，移除已安装的 **MCBE-WS-SDK** 行为包和资源包。
   不要删除世界、存档或其他附加包。
4. 导入选定的 `.mcaddon`，打开目标世界的设置，开启
   **实验 → 测试版 API（Beta APIs）**，启用新的行为包和配套资源包后重新进入世界。

## 验证当前构建 {#verify-addon}

启动配套的 Python 宿主并用 `/wsserver` 重连。先确认 `READY_V2` 和只读玩家快照
`!player`。只看快照无法区分变体，再试一次只读调用：

- **默认包：** `demo.ticks` 会逐项返回数据（在附加包示例中输入 `!stream 2`）。
- **精简包：** `demo.echo` 返回 `UNSUPPORTED_METHOD`（输入 `!echo hello`）。
- **自定义问候示例：** [`custom.greet`](extension-authors.md#custom-capability)
  收到 `{"name": "Alex"}` 时返回 `Hello, Alex!`。其他扩展请验证该构建独有的只读方法。

## 回退与部署

1. 保留当前部署使用的 wheel、附加包、宿主配置和 Python 环境，以备回退。记下版本和来源。
2. 在发布 wheel 所在的目录执行以下命令，将它安装到独立环境：

   ```bash
   python -m venv .venv-next
   .venv-next/bin/pip install ./mcbe_ws_sdk-0.4.3-py3-none-any.whl
   ```

   Windows 下使用 `.venv-next\Scripts\pip`。在新环境中安装宿主自己的依赖，
   并在切换流量之前，先完成宿主 API 调用的迁移。
3. 按[附加包替换步骤](#replace-addon)安装配套的发布包。用新环境启动宿主，
   [验证当前构建](#verify-addon)后，再接入业务。

**回退时**，仍按[同一套替换步骤](#replace-addon)导入保存的附加包，即使保存包的版本更低。
只有需要回退世界状态时，才在启用保存的包之前恢复世界备份。用保存的环境启动旧宿主，
重连并按该版本的协议和能力集验证。要恢复 MCBEWS/1，必须一起部署 V1 宿主和附加包；
当前 SDK 没有 V1 模式。

重连会建立新的代次和会话。旧请求、流、审批与分片重组状态不会恢复。
已执行的世界命令不会撤销或自动重放。

## 没有变化的部分

- `PlayerMessageEvent.sender` 仍是权威玩家身份。
- `NoOpHook`、`ConnectionHook`、`ResponseSink`、`OutboundText`、
  `SystemNotification` 与 `McbeOutboundDelivery` 的职责不变。
- 原生事件订阅与拦截器的行为不变。
- 优先按句子分片和原生命令不拆分的规则保持不变。
- 自动化测试不等于实机支持；请单独验证目标游戏版本、平台与附加包加载情况。
