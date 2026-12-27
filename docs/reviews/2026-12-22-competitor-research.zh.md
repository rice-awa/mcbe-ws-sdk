# mcbe-ws-sdk 竞品调研：从原生命令到附加包双向调用

**2026-12-22 · 中国与海外公开项目 · 对照版本：Python SDK 0.4.4 / 附加包 1.1.3 / MCBEWS/2**

[项目对比表](#comparison) · [关键源码对照](#details) · [风险与机会](#strategy) · [来源与检索范围](#sources)

## 结论：有直接竞品，最值得比较的不是星数最高的仓库

**如果只能研究一个竞品，选 [Script API Bridge](https://github.com/Vortextbloons/WebSockets-For-Script-API)。** 它也是由游戏发起 `/wsserver` 连接，外部服务和附加包都能注册方法、调用对方、接收事件。它用 Go 而非 Python，已有类型契约、心跳和可视化调试面板。对于单世界内的小消息双向请求，它是功能上最接近的替代方案，但作者仍将实机验证列为待办。其当前协议只有请求、回复、事件三类，完整信封不得超过 2,048 B，长消息和持续请求的处理方式因此与本项目明显不同。

本次收录 **48 条可核验记录**，包括仓库、独立协议和只能核实到的发行包。按下文的严格定义，确认 **1 个通用直接竞品**。在已核实的 Python 项目中，没找到同时提供普通世界接入、配套 Script API 附加包、双向方法注册、可取消请求流和双向有界分片的同类 SDK。这是样本结论，没有覆盖未公开的实现。

| 用户真正要完成的事 | 最值得比较的替代方案 | 为什么会选择它，或留下来用 mcbe-ws-sdk |
| --- | --- | --- |
| 监听聊天，在游戏执行命令 | [SocketBE](https://github.com/tutinoko2048/SocketBE)、[py-mcws](https://github.com/HRTK92/py-mcws) | 原生协议已够用，不必为了一个回声机器人引入配套包与协商。 |
| 让包内代码调用外部服务，也让服务查询包内状态 | Script API Bridge、[discord-mcbe](https://github.com/tutinoko2048/discord-mcbe) | 前者是通用替代，后者证明专用桥也能做到双向请求和分片。需要 Python、自定义长回复和中途取消时，本项目更契合。 |
| 安装现成玩法、接 QQ 或 Discord | [EnderBridge](https://github.com/Hydrooxzgen/EnderBridge)、[MCWSLoader](https://github.com/StarAwA117/MCWSLoader)、[EnderLink](https://github.com/Hydrooxzgen/EnderLink) | 中文生态的竞争点是可直接使用的模组、管理界面和平台适配。EnderBridge 虽有 133★，但已归档。 |
| 控制自己的基岩版专用服务器（BDS） | [官方 server-net](https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server-net/minecraft-server-net?view=minecraft-bedrock-experimental)、[PureBE](https://github.com/Kuro-Bridge/PureBE) | 能直接联网或安装服务端插件时，往往不必经过游戏命令和聊天载体。普通客户端世界和 Realms 不能照搬 server-net 方案。 |

**建议把产品定位写成：让普通基岩版世界里的附加包与 Python 服务互相调用，长结果可逐项读取、取消，断连后自动清理。** 原生收发、双向消息，甚至单独的 UTF-8 拆分，都已有多个实现。更有说服力的演示是：两名玩家同时请求数据，一名提前退出，另一名继续收到完整的中文长结果。

## 比较口径与本项目基线

- **直接竞品**：同走普通世界的原生 `/wsserver`，提供配套 Script API 端与可复用的外部库，允许应用在两端定义方法、发起有编号的请求并取得回复。语言不同仍算直接竞争。方法固定、只提供传输、仅支持专服或只提供成品功能的，分别作为近邻或替代品。
- **原生与双向调用**：外部发命令、游戏回 `commandResponse` 并推送事件是双向通信。只有附加包也能主动请求宿主完成任务并收到对应回复，才记为双向请求。通知不占回复等待项。
- **请求流与分片**：一项请求产生多个独立可消费的结果叫请求流；把一个过长结果拆开再拼回仍是一个结果。聊天逐段显示、面板活动、周期同步、固定命令输出单独标注，不推定具备通用流取消。

| 本项目的比较项 | 当前合同 |
| --- | --- |
| 部署 | [mcbe-ws-sdk](https://github.com/rice-awa/mcbe-ws-sdk) · Python 3.11+ / TS · MIT · [4★，最后推送 2026-12-15 UTC](https://api.github.com/repos/rice-awa/mcbe-ws-sdk)。目标世界需要配套附加包并开启**实验 → 测试版 API（Beta APIs）**，精简包也需要。只有 `READY_V2` 后才执行业务。 |
| 传输与逻辑消息 | 原生 WS 承载下行 `scriptevent` 和上行模拟玩家聊天。MCBEWS/2 自定义 JSON 信封，非 JSON-RPC 兼容协议。双方可注册请求、通知、流，携带元数据。每个会话有独立代次，断线后不自动重放。 |
| 字节与重组 | 下行最终命令默认最多 **461 UTF-8 B**，可调低；上行完整载体同时受 **256 码点、1,024 B** 约束。逻辑消息最多 **65,536 B、1,024 片**。分片检测冲突、超时和重复，按来源、连接、共享池限额。原生命令不拆，超限拒绝。 |
| 生命周期 | 同一玩家 FIFO、不同玩家可并发。`stream/1` 区分开流、数据项、结束、错误、取消。每端点双向最多 16 条活跃流；慢消费者超限时失败并通知取消。断连清理等待项、任务、流及分片。 |

依据：[版本说明](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/migration.zh.md)、[协议说明](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/protocol-v2.zh.md)、[架构](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/architecture.zh.md)、[已发布的 0.4.4](https://pypi.org/project/mcbe-ws-sdk/0.4.4/)。本次做了文档和关键源码核查，没有运行候选软件或进入游戏做兼容性、吞吐量测试。

<a id="comparison"></a>

## 候选项目对比与逐项简评

项目名链接到仓库或包，星数链接到 GitHub 元数据。日期为 GitHub `pushed_at` 的 **UTC 日期**，代表仓库最近推送，不等于最后发版、默认分支最后提交或仍有人维护。发包日期与推送日期分开列。`已归档` 取自 `archived`，0★ 是实测值。

**表中“—”表示本轮在所查材料中没找到该功能的证据，不等于已证明不支持。** “没找到”许可证表示未确认，不能视为允许复用。原生库行的分片列只看应用消息，不计 WebSocket 自身的帧切分。TS = TypeScript，JS = JavaScript。

### 直接竞品与最接近的实现

| 项目 | 技术栈 · 许可 | ★ · 最近推送 / 发包 | 交互方式 | 流 | 分片 | 简评与差别 |
| --- | --- | --- | --- | --- | --- | --- |
| [Script API Bridge](https://github.com/Vortextbloons/WebSockets-For-Script-API) | Go + TS · MIT | [0★](https://api.github.com/repos/Vortextbloons/WebSockets-For-Script-API) · 2026-10-17 | 通用双向请求、事件 | — | 超限拒绝 | 同样通过脚本事件下行、聊天上行。提供类型契约、本地面板和心跳，是最接近的通用替代。 |
| [tutinoko2048/discord-mcbe](https://github.com/tutinoko2048/discord-mcbe) | TS · MIT | [52★](https://api.github.com/repos/tutinoko2048/discord-mcbe) · 2026-12-17 | 双向请求、通知 | — | 下行 UTF-8 | 同时覆盖普通世界和 BDS；动作围绕 Discord、玩家和世界管理，协议实现比“聊天转发”更接近本项目。 |
| [Kevin20180/mcbe-packet-bridge](https://github.com/Kevin20180/mcbe-packet-bridge) | TS + SocketBE · MIT | [0★](https://api.github.com/repos/Kevin20180/mcbe-packet-bridge) · 2026-07-19 | 双向数据包 | — | 双向字符串 | 脚本事件下发，自定义命令取回。适合研究载体，消息完成回调不等于远端方法回复。 |
| [Hydrooxzgen/EnderBridge](https://github.com/Hydrooxzgen/EnderBridge) | Python + Node.js · GPL-3.0 | [133★](https://api.github.com/repos/Hydrooxzgen/EnderBridge) · 2026-12-13 · 已归档 | 原生 + 双向 Mod 消息 | — | 文本；SAPI 拒绝超长 | 中文模组平台，含多客户端、QQ 和 Web 管理。Python 用户想直接装功能时，比自行集成 SDK 更省事。 |
| [StarAwA117/MCWSLoader](https://github.com/StarAwA117/MCWSLoader) | TS / Node.js · GPL-3.0 | [8★](https://api.github.com/repos/StarAwA117/MCWSLoader) · 2026-11-17 | 原生 + 双向 Mod 消息 | — | 文本；SAPI 拒绝超长 | 中文项目。提供模组导入、依赖安装、失败回滚、Web UI；按模组与类型分派消息。 |
| [Mming-Lab / Bedrock Education MCP](https://github.com/Mming-Lab/minecraft-bedrock-education-mcp) | Node.js + TS/JS · MIT | [19★](https://api.github.com/repos/Mming-Lab/minecraft-bedrock-education-mcp) · 2026-12-21 | 宿主→包，请求有 ID | — | 回复、相机数据 | 教育版优先。通过同一连接建造和读回；专用 MCP 工具，不是任意方法的对等调用。 |
| [gameknife/minecraft-agent](https://github.com/gameknife/minecraft-agent) | TS / Node.js · 没找到 | [0★](https://api.github.com/repos/gameknife/minecraft-agent) · 2026-02-17 | 建造下发、编辑及聊天回传 | — | 蓝图、聊天 | 中文 AI 建造助手。[按方块批次和聊天段拆分](https://github.com/gameknife/minecraft-agent/blob/8d29c36f14a93899ca62d6ffd61ad2d8cfc78496/server/src/ws-handler.ts)，游戏逐 tick 施工；拆分规则绑定具体业务。 |
| [Kuro-Bridge/PureBE](https://github.com/Kuro-Bridge/PureBE) | C++20 / BDS 插件 · 没找到 | [1★](https://api.github.com/repos/Kuro-Bridge/PureBE) · 2026-12-20 | 命令、查询、事件 | 命令输出 | 命令结果 | 中文项目。Endstone / LeviLamina 插件自己监听 WS，可替代受控专服管理场景，不能直接接普通世界。 |
| [Kuro-Bridge/Protocol](https://github.com/Kuro-Bridge/Protocol) | TS + Zod · MIT | [1★](https://api.github.com/repos/Kuro-Bridge/Protocol) · 2026-12-21 | 固定请求和事件规范 | 命令输出 | 按序回传 | PureBE 使用的独立协议仓。定义协商、顺序、结束与断连处理；是协议对照，不是第二套网关。 |

### 原生 WebSocket 库与框架

| 项目 | 技术栈 · 许可 | ★ · 最近推送 / 发包 | 交互方式 | 流 | 分片 | 简评与差别 |
| --- | --- | --- | --- | --- | --- | --- |
| [tutinoko2048/SocketBE](https://github.com/tutinoko2048/SocketBE) | TS / Node.js · MIT | [34★](https://api.github.com/repos/tutinoko2048/SocketBE) · 2026-12-14 | 原生，按 ID 配对 | — | — | 多连接、事件类型、[命令超时](https://github.com/tutinoko2048/SocketBE/blob/fe107ef8255aca8ce1af482fdcbe005050a03759/src/network/connection.ts)、加密及 World / Player / Scoreboard 对象。只做世界控制时，优先对比它。 |
| [mcpews/mcpews](https://github.com/mcpews/mcpews) | TS · MIT | [24★](https://api.github.com/repos/mcpews/mcpews) · 2026-08-01 | 原生，服务端和客户端 | — | — | 可发命令、收响应、订阅或模拟事件、处理加密；适合测试原生协议两端，而非扩展包内方法。 |
| [Sandertv/mcwss](https://github.com/Sandertv/mcwss) | Go · MIT | [129★](https://api.github.com/repos/Sandertv/mcwss) · 2024-03-06 | 原生，命令回调 | — | — | 提供[玩家位置等封装](https://github.com/Sandertv/mcwss/blob/0244b379697bf0021212c2587d6234eba26aef48/player.go)和协议源码。README 声明加密支持，但存在[未合并的兼容性修正](https://github.com/Sandertv/mcwss/pull/21)，不能据此保证新版本可用。 |
| [biyuehu/mcwss](https://github.com/biyuehu/mcwss) | TS / Node.js · GPL-3.0 | [9★](https://api.github.com/repos/biyuehu/mcwss) · 2024-06-07 | 原生，Client + 事件 | — | — | 中文 CLI、本地化、内置命令和 mcfunction 执行；与同名 Go 库是两个仓库。 |
| [CAIMEOX/meowslib](https://github.com/CAIMEOX/meowslib) | JS / Node.js · CC BY-NC 4.0（仓库） | [23★](https://api.github.com/repos/CAIMEOX/meowslib) · 2022-01-23 · 已归档 | 原生，回调或 Promise | — | — | 中文文档示范会话、建造、订阅、tellraw。仓库许可与 npm 标记不同，复用前应先澄清。 |
| [bedrock-ws/bedrockpy](https://github.com/bedrock-ws/bedrockpy) | Python · MIT | [27★](https://api.github.com/repos/bedrock-ws/bedrockpy) · 2026-07-06 · 已归档 | 原生，异步装饰器 | — | — | Python 使用体验最值得对照的旧库。作者在 [#13](https://github.com/bedrock-ws/bedrockpy/issues/13) 明确指出单客户端限制。 |
| [bedrock-ws/bedrockws-deno](https://github.com/bedrock-ws/bedrockws-deno) | Deno / TS · Apache-2.0，mapart/ui 为 MIT | [6★](https://api.github.com/repos/bedrock-ws/bedrockws-deno) · 2026-08-20 | 原生，多客户端 | — | — | 同组织推荐的 JS 生态方向。分出事件 schema、Bot 命令和界面工具；适合聊天命令开发。 |
| [bedrock-ws/bedrockws-dart](https://github.com/bedrock-ws/bedrockws-dart) | Dart · MIT | [2★](https://api.github.com/repos/bedrock-ws/bedrockws-dart) · 2025-01-22 | 原生服务端 | — | — | 同组织的早期 Dart 实现；README 指向示例，没找到可与 V2 对照的能力层说明。 |
| [HRTK92/py-mcws](https://github.com/HRTK92/py-mcws) | Python · MIT | [7★](https://api.github.com/repos/HRTK92/py-mcws) · 2024-10-21 | 原生，异步事件 | — | — | 装饰器注册连接和游戏事件，直接执行命令；少量 Python 自动化的轻量选择。 |
| [HRTK92/mcws.js](https://github.com/HRTK92/mcws.js) | TS / Node.js · MIT | [4★](https://api.github.com/repos/HRTK92/mcws.js) · 2026-03-16 | 原生，订阅与发送 | — | — | 封装创建服务、订阅 PlayerMessage 和断连回调；在 Show HN 推介的是这个 JS 项目。 |
| [t3tra-dev/dunite](https://github.com/t3tra-dev/dunite) | Python · MIT | [2★](https://api.github.com/repos/t3tra-dev/dunite) · 2024-12-04 | 原生，等待命令回复 | — | — | [示例](https://github.com/t3tra-dev/dunite/blob/main/examples/main.py)在玩家事件中等待类型化 CommandResponse，与本项目钩子有交集。 |
| [haveyouwantto/mcws](https://github.com/haveyouwantto/mcws) | Python / websockets · MIT | [10★](https://api.github.com/repos/haveyouwantto/mcws) · 2026-03-26 | 原生，游戏工具 | — | — | 中文项目。[入口](https://github.com/haveyouwantto/mcws/blob/master/mcws.py)组合聊天记录、WorldEdit 等工具；没有据名称推定它发布了同名包。 |
| [PyPI / MinecraftWS](https://pypi.org/project/MinecraftWS/) | Python · MIT | ★没找到 · 2021-04-01（发包 1.1.1） | 原生，事件订阅 | — | — | 继承 MinecraftWebSocket 处理连接和方块事件。PyPI 指向的 Beta5051/MinecraftWS 仓库 API 返回 404，仅按发行物计。 |
| [PyPI / mcws](https://pypi.org/project/mcws/) | Python · MIT | ★没找到 · 2026-03-11（发包 1.0.1） | 原生，命令与事件 | — | — | 命令装饰器、转换器和扩展加载。MIT 取自发行分类器；没找到可信仓库映射。 |
| [npm / mcws](https://registry.npmjs.org/mcws) | TS · MIT | ★没找到 · 2023-12-31（发包 1.0.0-npm） | 原生，插件框架 | — | — | 面向基岩版和教育版，提供连接命令生成、插件和热加载。元数据指向 blocks-team/mcws，仓库 API 返回 404。 |
| [MCBE-Utilities/BeWss-old](https://github.com/MCBE-Utilities/BeWss-old) | TS / Node.js · MIT | [20★](https://api.github.com/repos/MCBE-Utilities/BeWss-old) · 2021-08-18 · 已归档 | 原生，插件 | — | — | 把插件做成 Node 包；README 引导用户到 Discord 找示例，偏向插件分发。 |
| [MCBE-Utilities/BeWss](https://github.com/MCBE-Utilities/BeWss) | TS · MIT | [5★](https://api.github.com/repos/MCBE-Utilities/BeWss) · 2022-04-16 | 原生，命令回调 | — | — | [Connection](https://github.com/MCBE-Utilities/BeWss/blob/main/src/connection/Connection.ts) 负责命令，另有事件和计分板模块；不要套用旧仓库的星数。 |
| [Valcyle/bedrockws](https://github.com/Valcyle/bedrockws) | JS / Node.js · MIT | [0★](https://api.github.com/repos/Valcyle/bedrockws) · 2025-09-16 | 原生，自动订阅 | — | — | 监听事件时自动向游戏订阅，适合少量脚本。当前 npm 包指向本仓，而非下面的同名旧项目。 |
| [pocketnode/BedrockWS](https://github.com/pocketnode/BedrockWS) | JS / Node.js · 没找到 | [20★](https://api.github.com/repos/pocketnode/BedrockWS) · 2018-03-18 · 已归档 | 原生，事件 | — | — | 早期示例从 PlayerMessage 读取聊天。仓库和安装示例有历史更名，按独立代码库列出。 |

### 历史协议实现、教程与代理工具

| 项目 | 技术栈 · 许可 | ★ · 最近推送 / 发包 | 交互方式 | 流 | 分片 | 简评与差别 |
| --- | --- | --- | --- | --- | --- | --- |
| [jocopa3/PEWS-API](https://github.com/jocopa3/PEWS-API) | Java / Gson · 没找到 | [37★](https://api.github.com/repos/jocopa3/PEWS-API) · 2017-04-13 | 原生，事件与命令 | — | — | 早期 Pocket、Win10、教育版实现，链接原生 JSON 帧和事件表，适合查历史格式。 |
| [XeroAlpha/PEWSServer](https://github.com/XeroAlpha/PEWSServer) | Java / Gson · GPL-3.0 | [9★](https://api.github.com/repos/XeroAlpha/PEWSServer) · 2018-07-17 | 原生，按连接监听 | — | — | 为每条连接创建监听器，可注册自定义事件反序列化；扩展的是原生事件类型。 |
| [bedrock-dev/mcbews](https://github.com/bedrock-dev/mcbews) | Java · 没找到 | [7★](https://api.github.com/repos/bedrock-dev/mcbews) · 2020-05-08 · 已归档 | 原生，JSON | — | — | 中文早期重写，README 自称演示级。仓库名与 MCBEWS/2 接近，不能据此认定协议兼容。 |
| [sanand0/minecraft-websocket](https://github.com/sanand0/minecraft-websocket) | JS + Python · MIT | [46★](https://api.github.com/repos/sanand0/minecraft-websocket) · 2022-06-01 | 原生，命令队列 | — | — | 教程从聊天、建造解释如何限制在途命令，适合学习调度；不是配套附加包 SDK。 |
| [mcpews/MWC](https://github.com/mcpews/MWC) | JS · GPL-3.0 | [3★](https://api.github.com/repos/mcpews/MWC) · 2020-02-06 · 已归档 | 原生代理 | — | — | 中文说明的多路连接工具：一个游戏接多个 WS 服务，与一个网关管理多个世界是相反方向。 |
| [lrocher/CodeConnectFix](https://github.com/lrocher/CodeConnectFix) | JS / Node.js · MIT | [37★](https://api.github.com/repos/lrocher/CodeConnectFix) · 2024-11-09 | 原生兼容代理 | — | — | 转接旧 Code Connection 1.50 的版本兼容问题；替代的是接入适配，不提供业务能力协议。 |

### 外部通信、专服桥与应用级替代

| 项目 | 技术栈 · 许可 | ★ · 最近推送 / 发包 | 交互方式 | 流 | 分片 | 简评与差别 |
| --- | --- | --- | --- | --- | --- | --- |
| [minecraft-be-websocket-api](https://github.com/p0t4t0sandwich/minecraft-be-websocket-api) | Go / REST · GPL-3.0 | [23★](https://api.github.com/repos/p0t4t0sandwich/minecraft-be-websocket-api) · 2024-11-12 · 已归档 | HTTP→原生命令、事件回调 | — | — | 外部应用用 HTTP 发命令并接收回调；把原生 WS 封装成 REST，与附加包主动请求外部方法不同。 |
| [mivubiteam/mcws](https://github.com/mivubiteam/mcws) | Node/Bun + SvelteKit · 没找到 | [2★](https://api.github.com/repos/mivubiteam/mcws) · 2025-06-18 | 原生→Socket.IO | 面板动态 | — | 展示世界快照、活动并支持 PIN 验证。实时更新属于浏览器面板。 |
| [YueHua46/bedrock-bridge-qq](https://github.com/YueHua46/bedrock-bridge-qq) | Go + Script API · 没找到 | [0★](https://api.github.com/repos/YueHua46/bedrock-bridge-qq) · 2026-06-30 | BDS HTTP 双向消息 | — | — | 中文 MCQQ Bridge。行为包上报事件，轮询取消息并 ACK；OneBot 一侧才可选 WS。 |
| [Magical Gaming Crew / Bedrock Bridge](https://github.com/ardianryan/minecraft-bedrock-discord-chat) | TS / Hono + React · MIT | [0★](https://api.github.com/repos/ardianryan/minecraft-bedrock-discord-chat) · 2026-12-08 | BDS HTTP 双向聊天 | 面板 SSE | — | 游戏侧用 server-net 接 REST，Discord 和网页另走 Gateway / SSE。清单出现 script_eval 不代表用它联网。 |
| [tutinoko2048/mcbe-ai-chat](https://github.com/tutinoko2048/mcbe-ai-chat) | TS / Bun + Script API · 没找到 | [1★](https://api.github.com/repos/tutinoko2048/mcbe-ai-chat) · 2026-04-23 | 包→外部模型 | AI 增量、完成、错误 | — | BDS 通过 server-net 直连 WebSocket，结果更新 DDUI。比通用网关短，但没找到通用跨端取消。 |
| [InariConnector](https://github.com/thedrewen/inari-connector-minecraft-bedrock-addon) | TS / Script API · AGPL-3.0 | [0★](https://api.github.com/repos/thedrewen/inari-connector-minecraft-bedrock-addon) · 2026-11-20 | BDS 双向状态 | 周期更新 | — | 直连 Inari，含 API Key、断线重连、位置及静音同步；是服务专用连接器。 |
| [xRookieFight/bedrock-map-builder-mcp](https://github.com/xRookieFight/bedrock-map-builder-mcp) | TS + JS / BDS · MIT | [2★](https://api.github.com/repos/xRookieFight/bedrock-map-builder-mcp) · 2026-11-15 | 宿主→包，请求有 ID | — | 双向分片 | 宿主管理 BDS 进程，stdin 下发脚本事件、stdout 读回 MBM1 数据；控制专服时连 WS 都可省。 |
| [VincentZyuApps / MCListener WS Server](https://github.com/VincentZyuApps/levilamina-plugin-mclistener-ws-server) | C++ / LeviLamina · 没找到 | [5★](https://api.github.com/repos/VincentZyuApps/levilamina-plugin-mclistener-ws-server) · 2026-10-08 | BDS WS 双向消息 | — | — | 中文插件。广播进出服、聊天，接受 Koishi 转发。Gitee 同名仓是另一份托管记录，不重复计数。 |

### 聊天、建造与自动化成品

| 项目 | 技术栈 · 许可 | ★ · 最近推送 / 发包 | 交互方式 | 流 | 分片 | 简评与差别 |
| --- | --- | --- | --- | --- | --- | --- |
| [Hydrooxzgen/EnderLink](https://github.com/Hydrooxzgen/EnderLink) | Python / QQ、OneBot · AGPL-3.0 | [2★](https://api.github.com/repos/Hydrooxzgen/EnderLink) · 2026-12-13 | 原生双向聊天 | — | UTF-8 文本 | 中文 QQ 互通成品，声明按 461 B 预算拆文本并防回环；聊天段无需像结构化数据一样重组。 |
| [Youtong0826 / Chat Bridge](https://github.com/Youtong0826/Chat-Bridge-for-Discord-and-Minecraft) | Python · Apache-2.0 | [21★](https://api.github.com/repos/Youtong0826/Chat-Bridge-for-Discord-and-Minecraft) · 2025-02-06 | 原生双向聊天 | — | — | 繁中说明，明确主打原版世界免装附加包。只做 Discord 聊天时直接替代开发工作。 |
| [HapiYang/qq-realm-bridge](https://github.com/HapiYang/qq-realm-bridge) | JS / Node.js · MIT（README） | [3★](https://api.github.com/repos/HapiYang/qq-realm-bridge) · 2026-12-20 | Realm 客户端↔QQ | — | — | 以 Bedrock 客户端进入 Realm，占玩家名额；WS 位于 OneBot 侧，不需要 Realm 脚本联网。 |
| [1cyberlangke1/eggtart](https://github.com/1cyberlangke1/eggtart) | TS / Node.js · MIT | [2★](https://api.github.com/repos/1cyberlangke1/eggtart) · 2026-08-03 | 原生 + MCP | — | — | 中文工具，支持区域选择、并发扫描、建造和 MCP。上层工具可与网关组合，不等同于包内能力。 |
| [gjlmotea/blockhand-mcp](https://github.com/gjlmotea/blockhand-mcp) | TS / MCP · MIT | [6★](https://api.github.com/repos/gjlmotea/blockhand-mcp) · 2026-12-19 | 教育版原生命令 | — | — | 面向教育版的免包方案，提供 Agent、建造和读取工具。不能由教育版示例外推零售版兼容性。 |
| [mcpews/MyAgent](https://github.com/mcpews/MyAgent) | JS / Node.js · GPL-3.0 | [28★](https://api.github.com/repos/mcpews/MyAgent) · 2020-02-06 · 已归档 | Agent 命令控制 | — | — | 早期 Agent 生成、控制和循环命令工具。文档的中国版兼容性说明属于历史版本。 |

<a id="details"></a>

## 关键源码对照

### Script API Bridge：最直接的竞争来自小型通用库

它的 [Go 适配器](https://github.com/Vortextbloons/WebSockets-For-Script-API/blob/b1da68e2c55efb4964616700f97a5a13bffced71/packages/go/bedrock/bedrock.go) 把请求放进 `scriptevent`；[附加包适配器](https://github.com/Vortextbloons/WebSockets-For-Script-API/blob/b1da68e2c55efb4964616700f97a5a13bffced71/packages/script-api-bridge/src/minecraft.ts) 通过 `say` 和约定前缀回传。原生命令被接受不代表方法执行完毕，这一点与 MCBEWS/2 一致。示例既有面板请求 `game.time`，也有附加包向 Go 发请求。

[库的说明](https://github.com/Vortextbloons/WebSockets-For-Script-API/blob/b1da68e2c55efb4964616700f97a5a13bffced71/README.md)写明每个 Bedrock 服务实例接一个世界，默认请求超时 10 秒，每端点最多 16 个待回复请求和 16 个活跃处理器；断开时可清理等待项和监听器。它也有版本检查、共享测试样本和结构化错误。其优势是 `withContract`、Go 类型化辅助函数，以及能查看时延、筛选帧和导出历史的面板。面板的实时 WebSocket 与游戏端的请求流是两条不同的连接。

决定选型的是[完整信封的 2,048 B 校验](https://github.com/Vortextbloons/WebSockets-For-Script-API/blob/b1da68e2c55efb4964616700f97a5a13bffced71/packages/script-api-bridge/src/protocol.ts#L17-L53)。例如，800 个“界”按 UTF-8 已占 2,400 B，尚未加 JSON 外壳；直接作为一个字段传送会超限。MCBEWS/2 可把这一项拆分重组，应用仍收到一个值。**2,048 B 是其编码器上限，不是游戏保证能承载的命令长度。** 该仓还注明尚未公开发包、实机兼容性待冒烟，适合作为设计对照，不能按成熟度与已发行 SDK 等量齐观。

### discord-mcbe：双向请求已落地，命令预算需按构建复核

[双向包定义](https://github.com/tutinoko2048/discord-mcbe/blob/400abc7cb9abe1747396f6bd3bdd4dab0977e404/packages/shared/src/packets/schemas.ts)显示，包到服务的业务请求是 `WorldInitialize`，会取回设置；玩家聊天、加入等是通知。反向则有命令、计分板和世界操作。双方都追踪请求 ID、超时和断连。动作集合由项目定义，不能据此认定它开放了与 `registerCapability` 同等的任意方法注册。

普通世界的[附加包端](https://github.com/tutinoko2048/discord-mcbe/blob/400abc7cb9abe1747396f6bd3bdd4dab0977e404/packages/client/src/transport/websocket.ts)把上行包放入队列，由[服务端](https://github.com/tutinoko2048/discord-mcbe/blob/400abc7cb9abe1747396f6bd3bdd4dab0977e404/projects/server/src/minecraft/transport/websocket/session.ts)定期查询；下行用脚本事件。另有独立的 [BDS 直连实现](https://github.com/tutinoko2048/discord-mcbe/blob/400abc7cb9abe1747396f6bd3bdd4dab0977e404/packages/client/src/transport/server-net.ts)。这说明同一套动作可以适配不同载体。

最值得复核的是其[分片源码及测量注释](https://github.com/tutinoko2048/discord-mcbe/blob/400abc7cb9abe1747396f6bd3bdd4dab0977e404/packages/shared/src/packets/websocket-command.ts#L1-L22)：作者记录 **1.26.63 上 445 B 被接受、448 B 断连**，因而选用 400 B 下行预算。这个记录与本项目的 461 B 经验值存在冲突；它既不能推出所有版本都在 448 B 断连，也不能证明本项目在相同条件下安全。两个值之间的精确临界点仍未知。

### 分片与流：四种不同的长结果交付方式

| 证据 | 实际交付单位 | 和 MCBEWS/2 的差别 |
| --- | --- | --- |
| mcbe-packet-bridge [宿主](https://github.com/Kevin20180/mcbe-packet-bridge/blob/0ccf05fdfdfc09c81797891f1663ef99ef127aab/src/index.ts) / [包端](https://github.com/Kevin20180/mcbe-packet-bridge/blob/0ccf05fdfdfc09c81797891f1663ef99ef127aab/minecraft/src/packetBridge.ts) | 三位包号，`d` 追加、`e` 结束；每段按 JS `slice(0,350)` 切，反向用 `get_packet` 拉取 | 是双向重组。350 个 UTF-16 代码单元不等于 350 个 UTF-8 字节；没找到逐片序号、总片数及通用请求语义。 |
| [Mming-Lab 的 MCPB](https://github.com/Mming-Lab/minecraft-bedrock-education-mcp/blob/4aa430a1c42bdaab77e211b3e93eddbac35c842b/src/bridge/protocol.ts) / [相机数据](https://github.com/Mming-Lab/minecraft-bedrock-education-mcp/blob/4aa430a1c42bdaab77e211b3e93eddbac35c842b/src/tools/camera.ts) | 读区域时先报片数，再按 ID 和索引回传方块；相机轨迹下行也分批 | 与本项目最相似的是“命令发问、聊天回答”。分批读取一份区域快照仍是有限结果，不等于无需预知长度的请求流。 |
| [Kuro-Bridge 帧规范](https://github.com/Kuro-Bridge/Protocol/blob/b2596175742c8465433e9052e7a15cdc9718e5d2/docs/protocol/frames.md#L81-L104) / [PureBE 分段器](https://github.com/Kuro-Bridge/PureBE/blob/7eac3d758dd8fe275fcbeca70ab69b97a9fa7729/core/src/server/command_output_chunker.cpp) | 协商 `command_streaming` 后，同一 ID 可连续发 `command_result`，总片数可未知，有结束、错误和断连规则 | 协议已定义命令输出流，PureBE 还按 UTF-8 边界切长行；没找到双方任意注册 JSON 项生产者及消费者主动跨端取消的同等约定。协议仓的 MIT 不能套用于插件仓。 |
| [mcbe-ai-chat 服务端](https://github.com/tutinoko2048/mcbe-ai-chat/blob/84552b5814b4959e2300e3c6c09adc01f934789d/apps/server/src/main.ts) / [附加包](https://github.com/tutinoko2048/mcbe-ai-chat/blob/84552b5814b4959e2300e3c6c09adc01f934789d/apps/addon/src/main.ts) | 以 `requestId` 路由 `stream`、`complete`、`error`，逐步更新表单 | 属于具体 AI 请求的增量回复。它直接用了 BDS WebSocket，没找到通用的 `stream_cancel` 等价操作。 |

MCBEWS/2 把**流项顺序**和**单项分片顺序**独立管理。因此，应用可以消费第一个结果而不必等整个请求结束，同时不必处理半截 JSON。相比只看“能不能显示打字效果”，这是更可靠的比较指标。

### 中文项目：同样的 461 B 经验值，不同的超长处理

[EnderBridge 的 SAPI](https://github.com/Hydrooxzgen/EnderBridge/blob/92c04c2c096e73dcc7ed9a1526afd1e1f11fd989/lib/sapi.py) 和 [MCWSLoader 的 SAPI](https://github.com/StarAwA117/MCWSLoader/blob/1544abadc4f5003f9149c3a29841876462ed47a7/lib/sapi.ts) 均以 `gmsg` 轮询、`smsg` 发消息，按 `mod/type/data` 路由。对端需提供这些命令。两者都限制消息体最多 400 B，最终命令预算为 461 B（MCWSLoader 可配置），超长时发送失败。`smsg` 的命令状态说明发送是否成功，不能当作业务方法返回值。

它们也有[文本拆分](https://github.com/StarAwA117/MCWSLoader/blob/1544abadc4f5003f9149c3a29841876462ed47a7/lib/utils.ts)，所以“中文不截断”本身很难形成壁垒。差别在于允许长结构化消息自动跨多条命令并在对端恢复、检测冲突，以及回复失败或断连时能否释放相关请求。反过来，模组安装、更新、管理面板恰好是这两个平台比通用 SDK 更贴近最终用户的地方。

### BDS、普通世界和 Realm 要分开选型

[微软 `/wsserver` 说明](https://learn.microsoft.com/en-us/minecraft/creator/commands/commands/wsserver?view=minecraft-bedrock-stable)列出 `/connect` 别名、管理员权限和作弊要求。[`@minecraft/server-net` 实验版文档](https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server-net/minecraft-server-net?view=minecraft-bedrock-experimental)则明确限定 BDS，不支持游戏客户端和 Realms；除 HTTP 外还列出 [WebSocketClient](https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server-net/websocketclient?view=minecraft-bedrock-experimental)。因此不能再把“官方 Script API 只能用 HTTP”当成长期前提，也不能把专服的预发布能力算作所有世界都能使用。

- **能控制专服**：可让行为包直连外部 WebSocket，或像 [MCQQ Bridge](https://github.com/YueHua46/bedrock-bridge-qq/blob/eb4d6f9790c2e0d1beea7c85a125e37378380d21/README.md) 走 HTTP 上报、拉取与 ACK。还能像 [Map Builder](https://github.com/xRookieFight/bedrock-map-builder-mcp/blob/42bef00caeb7f412a967439e5d903d7056b8ab28/bridge-pack/scripts/main.js) 用 BDS 标准输入输出配对分片。最后一种需要进程控制权。
- **普通世界**：原生库能处理的事情不必引入包；要让脚本访问背包、执行自定义逻辑并调用外部 Python，才是这套 SDK 的主场。
- **Realm 聊天**：[qq-realm-bridge](https://github.com/HapiYang/qq-realm-bridge) 选择让协议客户端加入游戏。聊天平台能互通，不能由此推导出 Realm 脚本支持联网或本项目已经支持 Realm。
- **`script_eval` 线索**：[bedrock-cljs](https://github.com/chubbymomo/Minecraft-Bedrock-CLJS/blob/5bc43cdcf1abf8269fccb4b210d8d337aac91de1/README.md) 把 `server-net` 轮询加动态求值的 REPL 写在未来设想里；[MGC](https://github.com/ardianryan/minecraft-bedrock-discord-chat) 的配置示例列出 `script_eval`，实际联网用 HTTP。没找到足以把动态求值本身当作已实现网络传输协议的证据，这两类材料不能混为一谈。

<a id="strategy"></a>

## 差异化判断与优先级

### 已有的优势

**把反向调用和资源清理交给 SDK。** 在附加包处理请求时还能向 Python 反向提问；同一玩家的后续工作保持顺序，别的玩家无需一起等待。超时、取消、断连和流上限有明确定义。原生库常能配对命令回复，Script API Bridge 也能清理请求，因此不宜把“异步”或“有请求 ID”单独作为卖点。

**在协议上区分“一个很大的结果”和“还不知道会产生多少结果”。** 前者需要载体重组、字节预算和缓存配额，后者需要流序号、终止条件和生产者取消。二者可以嵌套。在同一份[清单](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/src/mcbe_ws_sdk/profiles/mcbews_v2/manifest.json)和[测试向量](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/src/mcbe_ws_sdk/profiles/mcbews_v2/vectors.json)下维护 Python 与 TS，便于解释跨语言边界。Script API Bridge 与 Kuro-Bridge 也有共享样本，测试方法本身不独有。

### 风险与可执行的机会

| 优先级 | 风险或机会 | 建议与判断标准 |
| --- | --- | --- |
| 首先验证 | **461 B 不是跨版本保证。** 多个中文项目使用相近预算，但 discord-mcbe 给出了不同的具体观察。 | 用隔离测试世界对照 1.26.63 与实际支持构建，固定前缀和命令类型，记录最终 UTF-8 长度、平台和游戏结果。覆盖 400、445、448、460、461 B，以及 ASCII、中文、emoji、转义字符。区分 SDK 拒发、游戏拒绝、掉线和消息缺失。按构建公布可复现的建议值，再决定是否调整默认值。 |
| 优先改进接入 | **轻用途成本较高。** 使用者需安装对应附加包、开启 Beta APIs，并等待协商；Go 竞品以稳定版 Script API 为目标且自带面板。 | 快速开始先说明“只要命令/聊天”和“需要脚本方法”的分界。用现有诊断事件做本地只读连接检查，显示卡在传输、协商还是能力调用；展示耗时、分片数和取消原因，默认不展示载荷。不要为免包场景静默绕过 V2。 |
| 优先补证据 | **流式不等于任意吞吐或可靠重试。** 当前无接收额度协议，缓冲耗尽会失败；重组去重不保证副作用只执行一次。 | 发布可复现的两玩家例子：一人请求带大项的流并提前退出，另一人继续读取；中途断线后检查任务、等待项和分片占用。记录首项时延、取消后剩余发送量、重连旧帧处理，避免用单一演示推断整体性能。 |
| 面向部署 | **传输身份不是授权。** TLS、游戏原生加密、宿主鉴权分别解决不同问题；世界命令可能有副作用。 | [默认使用方式](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/getting-started.zh.md#serve-wss)已区分 WSS 与 `enableencryption`。建议提供宿主方法白名单、按玩家隔离和审计示例，优先演示只读包，不把模拟玩家名、代次或 `sdk.identity` 视为凭据。 |
| 按需求投入 | **BDS 用户有更短的路径。** 反过来，跨普通世界和专服的应用可能愿意复用同一套方法。 | 先参考 discord-mcbe 验证一个 `server-net` 适配原型，复用方法、错误与流语义，独立处理直连大小及会话限制。仅在目标 BDS 构建可用、部署确实更简单时投入；不宜先重写通用协议。 |

**最优先的是复核命令预算。** 在确认目标版本的安全范围后，再用可取消的双向长消息演示说明多装一个包的价值。仓库的 [R18/R19 记录](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/plans/ws-sdk-refactor/tasks.zh.md)区分了自动化、实机与豁免，不能把历史发布等同于所有平台验证完毕。

<a id="sources"></a>

## 来源链接与覆盖范围

上表项目名是逐项的一手来源，★ 链接可复查每个仓库的 `stargazers_count`、`pushed_at`、`archived`、`license`。关键实现链接固定到所查提交；仓库与注册表的实时值可能变化。中文项目按中文说明、服务平台或社区场景识别，不推定开发者国籍。

### 发现与筛选

1. **GitHub Search API 与网页**：[Minecraft Bedrock WebSocket](https://api.github.com/search/repositories?q=minecraft+bedrock+websocket&per_page=100) 返回 69 条，[MCBE WebSocket](https://api.github.com/search/repositories?q=mcbe+websocket&per_page=100) 返回 22 条，按 `full_name` 合并为 80 个仓库（包括本项目）。同时查看[网页搜索](https://github.com/search?q=minecraft+bedrock+websocket&type=repositories)。随后还沿 README、包注册表和社区链接补查，最终样本不局限于这 80 个仓库。
2. **扩展检索**：[wsserver + scriptevent](https://github.com/search?q=%22wsserver%22+%22scriptevent%22+in%3Areadme&type=repositories)、[server-net + WebSocket](https://github.com/search?q=%22%40minecraft%2Fserver-net%22+websocket+in%3Areadme&type=repositories)、[script_eval + server-net](https://github.com/search?q=%22script_eval%22+%22%40minecraft%2Fserver-net%22+websocket+in%3Areadme&type=repositories)、[基岩版 + WebSocket](https://github.com/search?q=%22%E5%9F%BA%E5%B2%A9%E7%89%88%22+websocket+in%3Areadme&type=repositories)、[中文作者整理的 Bedrock 项目索引](https://github.com/CAIMEOX/awesome-minecraft-bedrock)。最接近的 Script API Bridge 来自 README 交叉检索；只按名称或星数会漏掉它。
3. **收录规则**：优先可复用库、能核实游戏侧通信路径的桥，以及能说明不同选型取舍的成品。排除纯 Java 版、一般 RakNet 客户端、仅名称相似的隧道、重复镜像和缺少技术信息的演示。48 条中有 45 个 GitHub 仓库（9 个已归档）和 3 个仅按发行包核实的条目；关联的协议仓和实现仓分别列出，不代表 48 个独立团队。搜索中部分请求遇到限流，未做全量普查。
4. **同源项目不算独立竞品**：[rice-awa/MCBE-AI-Agent](https://github.com/rice-awa/MCBE-AI-Agent) 的[依赖文件](https://github.com/rice-awa/MCBE-AI-Agent/blob/master/requirements.txt)锁定 `mcbe-ws-sdk==0.4.4`。它是下游应用，不作为又一个双向网关计数。

### 软件包核对

- **npm**：[wsserver 检索](https://registry.npmjs.org/-/v1/search?text=wsserver&size=150)。按 `dist-tags.latest` 与 `time[版本]` 核对：[socket-be](https://registry.npmjs.org/socket-be) 2.8.1（2026-12-04）、[mcpews](https://registry.npmjs.org/mcpews) 4.0.3（2026-03-23）、[mcwss](https://registry.npmjs.org/mcwss) 2.1.3（2024-06-07，指向 biyuehu）、[@hrtk92/mcwsjs](https://registry.npmjs.org/@hrtk92%2Fmcwsjs) 1.1.5（2024-03-12）、[bedrockws](https://registry.npmjs.org/bedrockws) 0.1.3（2025-09-16）。[mcws](https://registry.npmjs.org/mcws) 与 `mcwss` 不同。
- **许可差异**：[meowslib 仓库 LICENSE](https://github.com/CAIMEOX/meowslib/blob/49aab2fdb09ba9816d6639d5e9d5130fe36376cd/LICENSE.md) 为 CC BY-NC 4.0；[npm 8.6.1](https://registry.npmjs.org/meowslib/8.6.1) 的元数据写的是 `BY NC ND`。不能据仓库许可推断旧包也采用相同条款。
- **PyPI**：[bedrockpy](https://pypi.org/pypi/bedrockpy/json) 1.0.1（2025-06-07）、[py-mcws](https://pypi.org/pypi/py-mcws/json) 2.0.2（2024-01-16）、[dunite](https://pypi.org/pypi/dunite/json) 0.1.3（2024-12-04）、[MinecraftWS](https://pypi.org/pypi/MinecraftWS/json)、[mcws](https://pypi.org/pypi/mcws/json)、[本项目](https://pypi.org/pypi/mcbe-ws-sdk/json)。发包时间取所列发行版本的文件上传日，不把仓库最近推送写成发版时间。

### 国内外社区及分发平台

| 渠道 | 可查线索与判断 |
| --- | --- |
| Gitee | [MCListener 仓](https://gitee.com/vincent-zyu/levilamina-plugin-mclistener-ws-server)与 [Gitee API](https://gitee.com/api/v5/repos/vincent-zyu/levilamina-plugin-mclistener-ws-server) 核实 0★、2026-07-23 推送（UTC+8）。GitHub 同名仓 5★、2026-10-08 推送，两边活跃度不能相加。 |
| CSDN | [站内搜索 API](https://so.csdn.net/api/v3/search?t=all&q=%E5%9F%BA%E5%B2%A9%E7%89%88%20WebSocket) 找到 [Python 基岩版服务器文章](https://blog.csdn.net/weixin_43992093/article/details/128412805)和 [Go mcwss 介绍](https://blog.csdn.net/gitblog_00087/article/details/139980969)。正文访问触发验证；仅将标题和摘要当线索，前者没找到可确认对应的独立仓库。 |
| B 站、知乎 | [B 站关键词](https://search.bilibili.com/all?keyword=MCBE%20WebSocket)、[知乎关键词](https://www.zhihu.com/search?type=content&q=%E5%9F%BA%E5%B2%A9%E7%89%88%20WebSocket) 和站点限定搜索均尝试过。站内分别遇到验证码和访问限制，外部结果混有 Geyser 跨版本联机教程；没找到可交叉核实的新增同类项目。 |
| Hacker News | 2023-02-14 的 [Show HN](https://news.ycombinator.com/item?id=34786641) 由 HRTK92 发布，[索引原始记录](https://hn.algolia.com/api/v1/items/34786641)直指 `HRTK92/mcws.js`，不是 Python 的 `py-mcws`。 |
| Reddit、技术博客 | [S. Anand 的原始教程](https://www.s-anand.net/blog/programming-minecraft-with-websockets/)链接 [r/MCPE 的 WebSocket 全局聊天帖](https://www.reddit.com/r/MCPE/comments/5ta719/mcpewin10_global_chat_using_websockets/)、Go mcwss 和自己的示例仓。Reddit 直连失败，没找到可从原帖独立核实的新增项目。 |
| Discord、公开讨论 | [BeWss-old](https://github.com/MCBE-Utilities/BeWss-old) 明确引导到 [Discord](https://discord.gg/9S4aKh684W) 的 `bewss-plugins` 查示例；未读取群内内容。公开讨论以 [bedrockpy 多客户端问题](https://github.com/bedrock-ws/bedrockpy/issues/13)和 [mcwss 加密兼容提案](https://github.com/Sandertv/mcwss/pull/21) 为准。 |
| Modrinth | [bedrock websocket](https://api.modrinth.com/v2/search?limit=100&query=bedrock%20websocket) 返回 0 条；[websocket](https://api.modrinth.com/v2/search?limit=100&query=websocket) 返回 28 条。对照[bedrock bridge](https://api.modrinth.com/v2/search?limit=100&query=bedrock%20bridge)，同名结果包括 Fabric / Geyser 跨版联机，没找到新增直接竞品。 |
| CurseForge、论坛 | [CurseForge Bedrock](https://www.curseforge.com/minecraft-bedrock/search?search=websocket)、[Minecraft Forum](https://www.minecraftforum.net/forums/search?search-thread-id=&search=mcwss)、[MineBBS](https://www.minebbs.com/search/search?keywords=websocket) 未取得可用的结果列表，前两者返回验证页。没找到可据此独立确认的项目，不按零命中处理。 |

### 协议与项目原始资料

- 原生格式历史：[jocopa3 的 JSON 消息样本](https://gist.github.com/jocopa3/54b42fb6361952997c4a6e38945e306f)、[事件列表](https://gist.github.com/jocopa3/5f718f4198f1ea91a37e3a9da468675c)。旧样本用于理解接口沿革，当前游戏行为应按具体构建确认。
- 微软：[原生连接命令](https://learn.microsoft.com/en-us/minecraft/creator/commands/commands/wsserver?view=minecraft-bedrock-stable)、[BDS 脚本与权限](https://learn.microsoft.com/en-us/minecraft/creator/documents/scriptingservers?view=minecraft-bedrock-stable)、[server-net](https://learn.microsoft.com/en-us/minecraft/creator/scriptapi/minecraft/server-net/minecraft-server-net?view=minecraft-bedrock-experimental)。
- 本项目固定版本 `0002d27251c9`：[中文 README](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/README.zh.md)、[架构](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/architecture.zh.md)、[V2 协议](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/protocol-v2.zh.md)、[扩展指南](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/extension-authors.zh.md)、[版本与迁移](https://github.com/rice-awa/mcbe-ws-sdk/blob/0002d27251c9c9d53e8bfb08d6d52ba2f310a2f2/docs/migration.zh.md)。
