# 基岩版 WebSocket 原生事件实机记录

## 2026-12-27：V2 自由采集

**本轮收到 15 种事件，共 1,303 包。** 相比 12 月 23 日，首次收到 `ItemCrafted`、`ItemSmelted`、`MobInteracted` 和 `MobKilled`。首轮收到的 `PlayerMessage` 本轮没有出现，两轮合计收到 16 种不同事件。

游戏版本 `26.71`，平台未填写。连接 `b9fd7609` 的记录时段为北京时间 07:33:34.824–07:54:01.142（UTC 12 月 26 日 23:33:34.824–23:54:01.142）。87 项中另有 72 项仅登记监听，未记录错误。时间线逐项计数与汇总一致，本轮没有标记操作窗口。

| 类别 | 事件与全程包数 |
|---|---|
| 移动与状态 | `PlayerTransform` 549、`PlayerTravelled` 501、`PlayerBounced` 7、`PlayerTeleported` 2、`PlayerDied` 1 |
| 方块 | `BlockBroken` 89、`BlockPlaced` 57 |
| 物品 | `ItemAcquired` 63、`ItemUsed` 17、`ItemDropped` 2 |
| 制作与熔炼 | `ItemCrafted` 4、`ItemSmelted` 1 |
| 生物 | `EntitySpawned` 6、`MobInteracted` 2、`MobKilled` 2 |

### 按原包核对清单

截至 12 月 27 日，四次连接的原包样本中共有 **16 种**不同的 `header.eventName`，与各次汇总中的非零项一致。英文清单据此标记 `[x]`。另有 20 项试过但未见同名包，标为 `[-]`；51 项没有操作记录，保留 `[ ]`。未收包不能证明游戏不支持该事件。

- `ItemUsed` 改为 `[x]`：本轮收到 17 包。前三次后分别相隔 1、31、61 毫秒收到 `EntitySpawned`，无法据此确认扔鸡蛋或吃食物有效。
- `CraftingSessionCompleted` 改为 `[-]`：四次连接均未收到同名包。本轮 07:37:18.587–07:37:19.110 收到的 4 包是 `ItemCrafted`，不能算作合成会话结束。
- `PlayerMessage` 保留 `[x]`：本轮 0 包，但 12 月 23 日和 25 日的原包中均有记录。

复测时可分别用 `mark ItemUsed` 和 `mark CraftingSessionCompleted` 开始记录，每次只做一个动作，再输入 `done`。合成时先取出产物，等几秒再关闭界面，便于区分两步。

## 2026-12-23：第一批玩家行为

**第一批 13 项中，11 项收到事件包，1 项完成操作记录但未收包，1 项没有完整操作记录。** 另在后台收到第二批的 `EntitySpawned`。本次实机共确认 12 种事件能经 SDK 到达观察器。

2026-12-23 00:27:50–00:32:39（北京时间），单次连接约 4 分 49 秒。游戏版本和平台未填写。87 项中有 74 项仅登记监听，含 `ScreenChanged`；没有记录到明确拒绝或错误。不能把 12/87 当作游戏支持率。

### 第一批结果与额外发现

全程计数回答“能否收到”，窗口计数回答“从终端显示该步骤到按键确认之间收到几次”。后者不直接证明触发原因。共 353 次回调，保留 26 个原包样本，每种最多前三个。表中字段与数值取自样本，不一定来自对应步骤。

| 事件 | 全程 | 本步骤 | 样本或判读 |
|---|---:|---:|---|
| `PlayerMessage` | 2 | 2 | 两条均为 `type=chat`，含发送者、接收者与正文。 |
| `PlayerTransform` | 158 | 25 | `body` 只有 `player`，含位置、维度和水平朝向 `yRot`。 |
| `PlayerTravelled` | 157 | 0 | 含移动距离、移动方式、水下状态和 `newBiome`。本步骤仅 1.520 秒。 |
| `PlayerTeleported` | 1 | 1 | 距离约 5.256 米，`cause=3`、`itemType=1`。 |
| `PlayerBounced` | 8 | 8 | 前三包均为黏液块，`bounceHeight=2`；其中两包内容完全相同。 |
| `PlayerDied` | 1 | 1 | `cause=11`、`killer.type=33`、`inRaid=false`。 |
| `BlockBroken` | 7 | 1 | 样本为草方块；空手时 `tool.id` 和 `tool.namespace` 可为空字符串。 |
| `BlockPlaced` | 7 | 0 | 样本为石头，含放置方式、工具和 `placedUnderWater`。本步骤仅 0.750 秒。 |
| `ItemAcquired` | 1 | 0 | 石头，`count=64`、`acquisitionMethodId=1`。出现在丢弃步骤。 |
| `ItemDropped` | 1 | 1 | 石头，`count=1`。 |
| `ItemUsed` | 8 | 6 | 两种刷怪蛋均为 `useMethod=6`，雪球为 `4`。 |
| `CraftingSessionCompleted` | 0 | 0 | 有 11.289 秒人工窗口。整场未收到，触发条件待复测。 |
| `ScreenChanged` | 0 | — | 未保存完成记录，无法判断是否实际执行。 |
| `EntitySpawned`（第二批） | 2 | — | 两次均紧随使用刷怪蛋出现，`spawnType=1`。 |

### 最值得保留的证据

- **刷怪蛋是复现 `EntitySpawned` 的好用例。** 鸡和骆驼刷怪蛋的 `ItemUsed` 后分别约 5 毫秒、32 毫秒收到 `EntitySpawned`，对应 `mob.type` 为 10、138。时间差是 SDK 记录间隔。下次可与 `/summon` 对照，不宜只测试命令生成。
- **移动事件占 315/353（89.2%）。** 前三对 `PlayerTravelled` 和 `PlayerTransform` 的 `player` 对象逐对相同，记录时间相差 1、1、31 毫秒。只需移动距离时可优先用前者；两类包不能直接相加当作移动次数，也不保证一一配对。
- **包数、动作次数和物品数量要分开。** 两个完全相同的弹跳包只差 1 毫秒，现有记录无法定位重复来源。丢弃石头后 2.150 秒出现了获取石头的包，但数量字段分别为 1 和 64，不能据此认定捡回了同一件物品或背包净增 64。
- **原生包有字段边界。** 方块样本有玩家坐标，没有目标方块坐标。26 个样本均为 `messagePurpose=event`、`header.version=17104896`；该值按原样保留，不代替游戏版本。数值型原因、方法和实体类型暂不扩展为完整枚举。

### 首轮记录的局限与当时的复测计划

本轮使用的旧版探针在显示步骤时开始计数，按键时才写入该窗口，断线时只保存已完成窗口和全程统计。最后一个已完成步骤结束后连接还持续约 24.4 秒，但 `ScreenChanged` 没有窗口。现在无法区分没有操作、做了未确认或中途断开。每种事件只留前三包，后续包也无法逐个回放。

1. **优先补测两项。** 先发一条聊天消息做对照，再分别开关背包、打开设置、只开关工作台、在工作台合成并取出物品后关闭。各次操作间隔几秒。可选用 `mark ScreenChanged` 或 `mark CraftingSessionCompleted` 标记开始，操作后用 `done` 结束。保留 `ItemCrafted` 和 `ItemAcquired` 作为旁证。
2. **无需为确认可收包而重跑其余 11 项。** 如需验证操作与事件的对应关系，再单独复测行走、放置和拾取。下轮用完整事件时间线对照操作顺序。

```bash
python tools/probe_native_events.py --only PlayerMessage,ScreenChanged,CraftingSessionCompleted,ItemCrafted,ItemAcquired
```

下轮请加 `--game-version` 和 `--platform` 填写实际环境。事件来源为连接 `fa45129c` 的 `results.json`、`events.jsonl` 和 `report.md`；本摘要省略玩家身份、聊天内容和坐标。
