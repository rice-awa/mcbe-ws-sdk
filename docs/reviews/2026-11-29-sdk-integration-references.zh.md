# 从成熟 RPC 项目借鉴接入设计

基于 `da33029`。优先做两件事：**让开发者按业务类型调用能力，让 CI 及早发现换包会破坏什么**。这两件事都可以沿用 MCBEWS/2 和现有运行时依赖。[上一轮协议调研](2026-10-31-community-protocol-research.md)讨论了消息、分片和流的选型，本轮关注这些机制定型以后怎样降低接入和升级成本。

## gRPC：日常调用用业务类型，失败按原因处理

gRPC 从服务定义生成客户端接口。Python 客户端调用具名方法，序列化和反序列化交给生成代码。gRPC 也把可供程序判断的状态码与可读说明分开；有副作用的调用即使已经执行成功，调用方仍可能因为响应迟到而得到 `DEADLINE_EXCEEDED`。[Python 生成代码参考](https://grpc.io/docs/languages/python/generated-code/)、[gRPC 状态码](https://grpc.io/docs/guides/status-codes/)。

**在本项目先做一条只读路径。** 用 `get_player_snapshot` 试验类型化客户端：开发者传入玩家名并拿到有类型提示的结果，由客户端构建参数、取出协议的 `result` 并校验业务结果。沿用现有附加包返回的 `ok` 和 `payload` 形状，保留 `server.v2.request()` 给自定义方法及需要回复元数据的调用方。首版用一份能力定义支撑调用端与处理端，把示例也用作契约测试；在第二种能力证明重复工作之前，暂不做通用代码生成器。[现有调用示例](../getting-started.zh.md#从-python-调用附加包能力)、[快照实现](../../addon/scripts/bridge/capabilities/getPlayerSnapshot.ts)。

错误处理也从调用方要做的动作出发：不支持的方法提示检查附加包变体，参数错误提示修正输入，超时或断连说明结果可能未知。沿用 MCBEWS/2 的错误码和 Python 异常接口，保留协商、发送和等待回复的诊断区分。通知仍只代表发送，不承诺远端已处理；重连不自动重放修改世界的调用。[MCBEWS/2 接入点](../protocol-v2.zh.md#接入点)。

## Buf：用已交付的版本检查兼容性

Buf 将当前 Protobuf 定义与旧版本比较，并区分生成代码、JSON 和二进制线格式的兼容性。同一项修改可能只破坏其中一层；基线可来自 Git tag，检查可在 CI 运行。[兼容层与 CI](https://buf.build/docs/breaking/)、[基线选择](https://buf.build/docs/breaking/usage/#choose-a-baseline-to-compare-against)。

**在本项目复用已有 CI，补上一条跨版本证据。** 以 `v0.3.0rc1` 作首个 V2 比较基线。现有生成检查、跨语言测试和安装包探针验证当前快照；再让候选 Python SDK 配基线附加包、基线 SDK 配候选附加包，验证协商、普通请求、通知和双方支持 `stream/1` 时的流式调用。单独检查公开 API 能否沿用、新旧两端能否互通，以及失败结果是否保持原意。旧端拒绝未知核心字段，所以即使新增字段标为可选，向旧端发送它也可能破坏互通。需要在同一协议内新增的行为，应在双方都支持时启用，并测试对端未声明支持时的行为。[现有 CI](../../.github/workflows/ci.yml)、[逻辑消息规则](../protocol-v2.zh.md#逻辑消息)。

## MCP：能使用某类功能，不代表对端注册了某个方法

MCP 在初始化时声明 `tools` 等功能；具体工具在初始化后用可分页的 `tools/list` 查询。[MCP 2025-11-25 生命周期](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle#initialization)、[工具列表](https://modelcontextprotocol.io/specification/2025-11-25/server/tools#listing-tools)。

**当前先让文档和示例明确包变体。** `stream/1` 表示支持流消息，默认包注册 `demo.ticks`，精简包不注册。只有出现宿主必须接入事先未知的附加包时，再考虑就绪后按需获取方法名和调用类别；旧端返回 `UNSUPPORTED_METHOD` 时应解释为不支持发现，不能显示成“没有能力”。完整清单不放进握手：下行最终命令行预算是 461 个 UTF-8 字节，上行完整载体帧最多 256 个 Unicode 码点且不超过 1024 个 UTF-8 字节。若需要发现，应先量化目录增加的帧数，并把可见方法与调用授权分开处理。[包变体](../extension-authors.zh.md#构建变体与演示注册)、[载体预算](../protocol-v2.zh.md#双向载体与资源)。
