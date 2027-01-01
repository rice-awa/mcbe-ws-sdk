# 快速开始

安装 Python SDK、导入同一构建的附加包，然后在 Minecraft 聊天框输入 `!player`。
Python 终端会显示发言玩家的只读快照。

## 下载配套 wheel 和附加包

需要 Python 3.11+，以及允许执行命令、支持 `/wsserver` 的基岩版世界。
附加包面向 Minecraft 引擎 1.26.30，Script API 版本见
[附加包环境要求](https://github.com/rice-awa/mcbe-ws-sdk/blob/main/addon/README.zh.md#环境要求)。

如果要使用已打标签的发布版，请到 [GitHub Releases](https://github.com/rice-awa/mcbe-ws-sdk/releases)
下载并解压 `mcbe-ws-sdk-integration.zip`。如果要试用开发版本，请在该版本成功的
[CI 运行](https://github.com/rice-awa/mcbe-ws-sdk/actions)中，从 **Artifacts** 下载
`mcbe-ws-sdk-integration`。使用同一次下载中的 wheel 和附加包；
`build-info.json` 记录了源码提交、版本与包变体。

| 文件 | 用途 |
| --- | --- |
| `mc-ws-sdk-base.mcaddon` | 两项只读快照。首次运行选这个即可。 |
| `mc-ws-sdk.mcaddon` | 两项快照、`demo.echo`、`demo.ticks` 和 `run_world_command`。 |
| `mcbe_ws_sdk-*.whl` | Python SDK，pip 会安装所需的运行时依赖。 |
| `server.py` | 可独立运行的 `!player` 示例。 |

## 导入附加包并开启 Beta APIs {#world-setup}

如果已经安装了 MCBE-WS-SDK，请按[附加包替换步骤](migration.md#replace-addon)操作，
然后直接[运行 `!player`](#run-player)。切换包变体也一样。首次安装按下列步骤操作：

1. 将**其中一个** `.mcaddon` 文件导入 Minecraft。
2. 打开**目标世界**设置，在 **实验**（Experiments）中开启 **测试版 API（Beta APIs）**。
3. 启用行为包（如有提示，也启用配套资源包）。
4. 进入世界。未开启 Beta APIs 时脚本不会加载，协议协商会超时。

开启实验性玩法可能使世界无法解锁部分成就，建议使用专用测试世界。

## 运行 `!player` {#run-player}

在解压目录创建并激活虚拟环境，再按下载到的实际文件名安装 wheel：

```bash
python -m venv .venv
source .venv/bin/activate        # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install ./mcbe_ws_sdk-0.4.5-py3-none-any.whl
python server.py
```

打开 Minecraft 的**设置**，开启 **「启用 WebSocket」**，关闭 **「需要加密的 WebSocket」**。
示例服务器使用明文 WS，请只在本机或可信网络中连接。然后在游戏中执行：

```text
/wsserver 127.0.0.1:8080
```

Python 终端打印 `READY_V2` 后，在聊天框输入 `!player`。
**Python 终端**会打印一行 `Snapshot:`，其中包含发言玩家的名字、生命值、标签、坐标、维度和游戏模式。
示例不会回复游戏聊天。要停止服务，在终端按 `Ctrl+C`。

服务默认监听 `127.0.0.1:8080`。如果 Python 与 Minecraft 不在同一设备上，
使用 `python server.py --host 0.0.0.0 --port 8080` 启动，
在 `/wsserver` 中填运行 Python 的机器的局域网 IP，并在防火墙放行端口。
示例不提供鉴权，请只在可信网络使用。

## 在 Python 应用中监听 WSS {#serve-wss}

默认使用明文 WebSocket。需要直接监听 WSS 时，先将 PEM 证书链与私钥加载到服务端 TLS
上下文，再将它交给 SDK：

```python
import asyncio
import ssl

from mcbe_ws_sdk import GatewaySettings, McbeServer, WebsocketTransportConfig

tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
tls.load_cert_chain("fullchain.pem", "privkey.pem")
settings = GatewaySettings(websocket=WebsocketTransportConfig(ssl_context=tls))
asyncio.run(McbeServer(settings=settings).run_lifetime())
```

这个端口此时只接受 WSS。请使用游戏设备信任的证书，连接时填写证书匹配的主机名。
TLS 不改变 MCBEWS/2，也不会启用游戏自己的 `enableencryption` 机制。
部署前请用目标游戏客户端确认 WSS 连接能进入 `READY_V2`。

## 从源码构建或运行其他示例

如果没有可下载的产物，或需要修改附加包，请从同一份仓库源码安装 Python SDK、构建附加包。
此方式还需要 Node.js 22。如果没有 `addon/.env`，构建前先将 `addon/.env.example`
复制为 `addon/.env`。

```bash
python -m pip install -e .
npm ci --prefix addon
npm --prefix addon run mcaddon:base
python examples/player-snapshot/server.py
```

要构建默认包，将命令换成 `npm --prefix addon run mcaddon:production`。
附加包位于 `addon/dist/packages/`。两条构建命令都会先清空 `addon/dist/`，
如需保留两个版本，请先把已生成的包复制到其他目录，再构建另一种。
无论用哪种包，都按[相同的世界设置](#world-setup)启用。

要试原生指令，可运行 `python examples/basic-server/server.py`；要试附加包能力和流，
可运行 `python examples/addon-server/server.py`。两个示例都需要配套包才能完成协商。
要运行附加包示例的**全部**命令，请用默认包。可用 `--host` 和 `--port` 修改监听地址，
用 `--log-level DEBUG` 查看连接诊断。

## 示例命令

基础示例和附加包示例使用同一条输入规则：去掉首尾空白后，消息必须以 ASCII `!` 开头，
其他输入一律忽略。快照示例只接受 `!player`。

| 输入 | 结果 |
| --- | --- |
| 空串或空白 | 静默 |
| `hello`、`a`、`stream 5` | 静默 |
| 裸 `help` 或 `帮助` | 静默 |
| `hello !player`、全角 `！player` | 静默 |
| ` !player ` | 去掉首尾空白后正常处理 |
| 裸 `!` | 一次用法提示 |
| `!unknown` | 一次未知命令提示 |
| `!help`、`!帮助` | 帮助 |
| 其他 `!command` | 分发 |

过滤只影响示例的玩家命令分发。SDK 协议帧、协商、`MCBEWS2|` 载体、原生
`commandResponse` / `error` 与原生事件都不受该规则影响。

基础示例命令：

| 命令 | 行为 |
| --- | --- |
| `!help` / `!帮助` | 显示帮助 |
| `!wscmd <command>` | 执行原生命令并等待 `commandResponse` |

附加包示例命令：

| 命令 | 行为 |
| --- | --- |
| `!player [target]` / `!玩家` | `get_player_snapshot`，默认当前玩家 |
| `!inv [target]` / `!背包` | `get_inventory_snapshot` |
| `!wscmd <command>` / `!ws命令` | 原生命令，不需要附加包能力 |
| `!cmd <command>` / `!命令` | `run_world_command`，以发言玩家为上下文，允许哪些命令由宿主决定 |
| `!echo <text>` | `demo.echo`，附带示例元数据 |
| `!stream [count]` | 消费 `demo.ticks` 直到正常结束（默认 5 项） |
| `!stream-cancel [count]` | 读取无限生产者的前若干项后取消（默认 3 项） |
| `!help` / `!帮助` | 显示帮助 |

`run_world_command` 随默认包发布。它会按传入内容执行命令，SDK 不会过滤命令。
请由宿主决定允许哪些调用方和命令，并在调用能力前完成授权。
`!cmd testfor @s` 会以发送者的玩家上下文执行，包括位置和维度。
直接调用该能力时，可以把在线玩家的完整名称作为 `player` 传入；省略时沿用主世界上下文。
`successCount` 为零时，会明确显示成功应用次数为零。

## 从 Python 调用附加包能力

SDK 托管的 `on_player_message` 钩子只在连接就绪后运行。
可以用带类型的辅助函数获取发言玩家的快照：

```python
from mcbe_ws_sdk import get_player_snapshot

snapshot = await get_player_snapshot(server.v2, state.id, target=event.sender)
for player in snapshot.players:
    print(player.name, player.health, player.location, player.game_mode)
```

省略 `target` 会查询所有玩家。没有匹配时，`players` 是空列表；
如果附加包读不到生命值组件，`health` 为 `None`。
回复不符合快照结果要求时，辅助函数会在本地抛出 `InvalidCapabilityResultError`。

调用其他能力，或需要包含元数据的完整回复时，使用 `server.v2.request(state.id, method, params)`。
SDK 会把回复对应到请求，并处理超时与分片。收到远端协议错误时会抛出
`RemoteCallError`，其 `code` 是线上错误码。对原生命令，请检查结果里的
`statusCode` 来判断命令是否成功。

流式调用的写法如下：

```python
stream = await server.v2.stream(state.id, "demo.ticks", {"count": 3})
async with stream:
    async for item in stream:
        print(item)
```

协商结果中的 `stream/1` 表示连接能传输流；`demo.ticks` 生产者只在默认包中注册。
如果可能提前停止读取，请使用 `async with` 或 `await stream.aclose()`。
取消一个正在等待的读取，只会取消这条流，不影响其他请求。

## 玩家看到的错误

应用层调用失败时，建议向玩家展示：

- 正在调用的方法或能力名；
- 稳定的错误码；
- 一段简短的可读说明（最多 256 个 UTF-8 字节，不会把一个字符截成两半）；
- 行动提示，例如“请使用默认包”或“请检查参数”。

内部请求编号、追踪编号和堆栈只写入日志，不展示给玩家。附加包会把未知能力、参数错误和
处理器异常分别映射为 `UNSUPPORTED_METHOD`、`INVALID_PARAMS` 与 `HANDLER_FAILED`。

## 排查

| 现象 | 检查 |
| --- | --- |
| 连接立即以 `UNSUPPORTED_PROTOCOL` 关闭 | 附加包或客户端没有使用 MCBEWS/2。旧协议的帧会被拒绝，也没有回退方案。 |
| `NEGOTIATION_TIMEOUT` | 附加包缺失、未启用，或脚本未加载。确认行为包与 **测试版 API**。 |
| `NEGOTIATION_CONFIRMATION_TIMEOUT` | 附加包已应答挑战，但最终确认未完成。重连并查看世界/脚本日志。 |
| `NEGOTIATION_BUSY` | 同时进行的协商或对端数量已达上限；等旧会话过期后再重连。 |
| `INVALID_NEGOTIATION` | 控制帧格式错误或不匹配。确认附加包版本与本 SDK 一致。 |
| `SESSION_INVALID` | 已就绪会话被撤销或过期。重连会获得新的会话代次。 |
| 能力调用超时 | 确认启用的包、目标世界、测试版 API 与 `/wsserver` 连接。 |
| `UNSUPPORTED_METHOD` | 检查启用的是哪种包。两个配套包都有快照，但只有默认包带演示能力。 |
| `INVALID_PARAMS` | 检查能力要求的参数名和类型。如果传了快照的目标参数，它必须是字符串。 |
| `!cmd` 失败但 `!wscmd` 正常 | 附加包是 `--base` 精简构建，或宿主拒绝了该调用。 |
| 普通聊天没有回复 | 这是预期行为。示例只处理以 ASCII `!` 开头的消息。 |
| 文本分成多段 | SDK 按 400 字节的经验预算拆分 tellraw 和 scriptevent；原生命令不会被拆分，超限会直接报错。 |

使用默认的 `required` 策略时，协议协商失败后 WebSocket 会以 `1008` 关闭，关闭原因是一个简短的标识（最多 123 个 UTF-8 字节）。
连接与传输错误的排查见[追踪与诊断](diagnostics.md)。

## 关闭与回退

调用 `await server.stop()` 或取消 `run_lifetime()` 即可关闭，SDK 会清理托管的任务、
尚未完成的调用和分片缓存。重新连接时会再次协商协议，并建立新的会话。
已经执行的世界修改不会撤销，也不会自动重放。

示例没有鉴权，桥接本身也不是安全边界。调用方的认证、授权以及应用状态都由宿主负责。
