# 原生事件与业务拦截

用 `subscribe_typed` 接收经过校验的事件体，用 `subscribe` 查看完整数据包。
两种方式共用当前连接的底层订阅，回调都在 SDK 托管的队列上运行。

查看[原生事件数据包模板](native-event-packets.zh.md)，对照 16 种实测事件的完整 JSON 消息。

## 选择何时开始接收原生事件

如果只想监听原生事件，不需要附加包，可以在启动前配置：

```python
from mcbe_ws_sdk import GatewaySettings, McbeServer

server = McbeServer(settings=GatewaySettings(v2_policy="disabled"))
```

| `v2_policy` | `on_connected` 触发时机 | 协商或续租失败时 |
| --- | --- | --- |
| `required`（默认） | V2 就绪后 | 停止接收新业务，以 `1008` 关闭连接 |
| `disabled` | 发完握手和 `PlayerMessage` 订阅后 | 不发送 V2 流量 |
| `optional` | 与 `disabled` 相同，后台协商 V2 | 保留原生订阅和等待回复的原生命令 |

`state.ready` 表示可以接收原生业务。用 `server.v2.connection(state.id)` 查询当前端点，
没有端点时，`request`、`notify` 和 `stream` 会立即抛出 `RequestClosedError`。
要观察会话变化，请在启动前通过 `server.manager.event_bus` 订阅事件：
`WsEventType.V2_READY` 传入 `(state, epoch)`，`V2_UNAVAILABLE` 传入
`(state, epoch, reason)`，协商失败时 `epoch` 为 `None`。

在 `optional` 模式下，需要重试时调用 `endpoint = await server.retry_v2(state.id)`。
并发调用共用一次协商；已有活动会话时直接返回当前端点。SDK 不会自动重试，也不会再次调用 `on_connected`。

连接 ID 只标识传输。每次代次变更后，宿主都要重新确认目标世界和授权，再通过该端点执行业务。
把依赖世界的操作绑定到已授权的端点，旧端点关闭后就无法把请求发往下一代。
没有活动世界时，原生命令可能失败，SDK 保留原始错误，不会重放命令。
传输已断开时，请用 `/wsserver` 重连并重新注册监听器。

## 连接内订阅

### 接收类型化事件

在 `on_connected` 中注册事件模型。下面的示例会在玩家放置方块时打印玩家名、方块 ID 和是否在水下放置。
`event.player.position` 是玩家的位置，数据包里没有方块坐标。

```python
from mcbe_ws_sdk import BlockPlacedEvent, GatewaySettings, McbeServer, NoOpHook


class BuildingHook(NoOpHook):
    async def on_connected(self, state):
        await state.native_events.subscribe_typed(BlockPlacedEvent, self.on_placed)

    def on_placed(self, event: BlockPlacedEvent) -> None:
        print(event.player.name, event.block.id, event.placed_under_water)


server = McbeServer(settings=GatewaySettings(v2_policy="disabled"), hook=BuildingHook())
```

从 `mcbe_ws_sdk` 导入模型，类名为原生事件名加 `Event`：

- 玩家：`PlayerMessageEvent`、`PlayerTransformEvent`、`PlayerTravelledEvent`、
  `PlayerTeleportedEvent`、`PlayerBouncedEvent`、`PlayerDiedEvent`。
- 方块：`BlockPlacedEvent`、`BlockBrokenEvent`。
- 物品：`ItemAcquiredEvent`、`ItemDroppedEvent`、`ItemUsedEvent`、`ItemCraftedEvent`、`ItemSmeltedEvent`。
- 实体：`EntitySpawnedEvent`、`MobInteractedEvent`、`MobKilledEvent`。

Python 属性使用下划线命名，`event.model_dump(by_alias=True)` 可还原 `placedUnderWater` 等原始字段名。
模型会保留扩展字段。事件体校验失败时，SDK 记录事件名，跳过该观察者的本次回调。
原包观察者和业务钩子仍按原有规则接收事件。

### 查看或拦截原包

请在 `on_connected` 等由 SDK 托管的回调中注册观察者和拦截器：

```python
from mcbe_ws_sdk import InterceptResult, McbeServer, NativeEvent, NoOpHook


class Hook(NoOpHook):
    async def on_connected(self, state):
        token = await state.native_events.subscribe("PlayerMessage", self.observe)
        await state.native_events.intercept("PlayerMessage", self.filter_message)

    def observe(self, event: NativeEvent):
        print(event.name, event.packet)

    def filter_message(self, event: NativeEvent):
        return InterceptResult("allow")


server = McbeServer(hook=Hook())
```

要监听其他游戏事件，请传入它精确的原生名称。你也可以实现可选的
`NativeEventHook.on_native_event(state, event)`，把它作为这类事件进入业务逻辑的入口。
`NativeEvent.packet` 会保留完整的 `header`、`body` 和扩展字段，每个回调拿到的都是独立的副本。
`PlayerMessage` 仍然使用类型化的 `on_player_message` 钩子，其中的 `parsed` 参数
是根据最终放行的消息计算出来的。五个生命周期钩子分别是 `on_connected`、`on_disconnected`、
`on_player_message`、`on_command_response` 和 `on_error`。

## 生命周期与顺序

- 每次注册都会得到一个独立的令牌，即使把同一个函数注册两次，也会分别计数。
  `await state.native_events.unsubscribe(token)` 只会移除该令牌对应的那一次注册。
- 某个事件名称的第一次注册会发送 `subscribe`，移除它的最后一个观察者或拦截器时会发送
  `unsubscribe`。这两类帧都以控制优先级发送。调用返回只说明帧已经发出，
  并不代表游戏支持这个事件，也不代表订阅已被确认。
- `PlayerMessage` 是为 SDK 桥接保留的订阅，在连接初始化时建立，移除你的本地监听者不会取消订阅。
- 每条连接可注册的数量受 `dispatch.event_queue_maxsize` 限制。事件名称不能包含空白或控制字符，
  按 UTF-8 编码最多 256 字节。订阅操作超过 `dispatch.command_timeout_seconds` 就会超时。
  如果发送失败或被取消，导致远端的订阅状态无法确定，本地注册表会被关闭。
  注销未知或已经关闭的令牌会返回 `False`。
- 回调按注册顺序执行。移除注册会跳过尚未开始的回调，但不会取消正在运行的回调。
  连接关闭时，SDK 会清除注册、丢弃排队中的任务，并取消和等待托管的任务；
  它不会再向正在关闭的连接发送退订。

## 观察与拦截

观察者只接收通知，返回值会被忽略。回调抛出异常时，SDK 会先记录日志，再继续执行后面的观察者。
即使业务投递被拒绝，观察者仍然能看到原始事件。
观察者运行在一个有长度上限的独立观察队列上，WebSocket 读取循环不会等待你的代码。
较慢的异步观察者会延后之后的通知；观察队列溢出时，SDK 会拒绝新的通知，而不是阻塞回复。
同步回调必须简短，不能阻塞事件循环。

通过 `await state.native_events.intercept(name, callback)` 注册拦截器。
拦截器运行在同样有上限的业务调度器中，必须返回下列结果之一：

- `InterceptResult("allow")`：允许继续。
- `InterceptResult("reject")`：拒绝本次业务投递。
- `InterceptResult("transform", replacement_event)`：把变换后的事件交给下一个拦截器。

拒绝、抛出异常或返回无效结果，都会终止本次业务分发，但不影响观察者。
变换后的事件必须保留事件名称、事件的用途和玩家身份，也不能生成保留的桥接或控制消息。
同一玩家的消息，在经过完整的拦截链和钩子时保持先进先出，不同玩家之间可以并发推进；
其他原生事件共用一个先进先出的业务队列。业务队列溢出时，会拒绝本次分发。
回调抛出的异常会被调度器隔离，不会影响其他回调。

命令回复、错误以及保留的附加包消息，会先由 SDK 对应到请求或做分类，不会进入原生拦截链。
不可信的发送者使用保留前缀时，这些消息仍由桥接入口处理，不会被当作玩家业务放行。
拦截机制不能验证调用方身份，也不能代替宿主自己的认证与授权。

## 验证边界

测试通过 SDK 回放了[实测数据包](native-event-packets.zh.md)。不同基岩版客户端发送的事件和字段可能不同。
要查看其他事件，或对照样本检查当前客户端的字段，请用 `subscribe` 订阅准确的原生事件名。
