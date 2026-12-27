# 基岩版 WebSocket 原生事件实机清单

在装有本仓库 SDK 的 Python 环境中，从仓库根目录启动。建议用专用测试世界的副本。

## 退出世界后，原生事件还能收到吗？

```bash
python tools/probe_native_events.py --native-only --batch 5
```

`--native-only` 不需要 addon，不发送 V2 协商或续租命令。保留 WebSocket 心跳和原生订阅。`--batch 5` 只聚焦客户端与界面的操作提示和计数，仍监听全部 87 项，这样可以用方块事件做对照。建议补上 `--game-version` 和 `--platform`，填入实际游戏版本和平台。

默认监听所有网卡，仅在可信网络运行。同机可加 `--host 127.0.0.1`，跨设备请使用电脑的局域网 IP。若默认端口 8080 或 `--port` 指定的端口被占用，探针会自动切换到空闲端口并提示。请在游戏内执行终端显示的 `/wsserver` 命令。

1. 等待 `Listening`，放置并破坏一个方块，确认收到了对照事件。在终端输入 `phase leave`，然后退出世界，保留游戏客户端。
2. 回到主菜单后输入 `phase menu`，停留至少 90 秒。打开设置、调整音量再恢复，切换一次窗口。终端只在首次收到某种事件时提示，后续看时间线。
3. 输入 `phase rejoin`，进入原世界，**不要重新执行 `/wsserver`**。再次放置、破坏方块。可再用 `phase other` 标记进入另一测试世界的尝试。
4. 输入 `q` 保存退出。用下列命令核对阶段、时间和连接 ID。若中途显示 `Disconnected`，记下当时的操作；之后重新连接单独算一轮。

```bash
python tools/probe_native_events.py --timeline --only MenuShown,ScreenChanged,ScreenHeartbeat,OptionsUpdated,FocusLost,FocusGained,BlockPlaced,BlockBroken
```

`phase 名称` 是手工时间标记，不会触发命令、切换订阅或结束 `mark` 窗口。同一连接在重进后再次收到方块事件，说明这次原生订阅跨过了世界切换；要证明主菜单期间有事件，还需要在相应时间段实际收到包。没有收到事件不等于连接已断开。

## 与默认 V2 模式对照

```bash
python tools/probe_native_events.py --batch 5
```

不加 `--native-only` 时，目标世界必须启用配套 addon 和 **实验性玩法 → Beta APIs**，否则脚本不会加载，V2 协商也无法完成。保持游戏版本、平台、世界和操作顺序一致，单独记录这轮连接。V2 续租失败时 SDK 会主动尝试关闭连接。

## 默认自由采集

等终端显示 `Listening`，发一条普通聊天消息确认能看到 `PlayerMessage`。接下来按任意顺序在游戏内操作，无需切回终端确认。输入 `status` 查看计数，`q` 保存退出。重连会新建记录。终端指令一次只针对一条活动连接。

- `--batch 1` 到 `--batch 7` 限制清单、状态显示、引导和自动命令范围，后台仍监听 87 项。`--only BlockPlaced,BlockBroken` 只登记指定观察器（SDK 仍保留聊天订阅）。`--list` 离线查看步骤。
- 想单独验证某个动作，可先在终端输入 `mark ScreenChanged`，再到游戏内打开设置，等几秒后输入 `done`。也可输入 `skip` 或 `blocked`。换标记、开始自动命令或断开连接时，未结束的窗口记为 `interrupted`，不算已完成。
- 需要逐项提示时加 `--guided`。回车确认已操作，`skip` 跳过，`blocked` 标记条件不足，`retry` 重开窗口。每次连接都从零开始计数。
- 可选：启动时加 `--auto`，在空旷平地、背包有空位的单人测试世界中输入 `auto`，依次尝试所选范围内的传送、给予石头、召唤鸡和放置石头。命令会改变世界，破坏方块和死亡仅人工测试。

## 回看时间线

```bash
python tools/probe_native_events.py --timeline --only ItemUsed,EntitySpawned
python tools/probe_native_events.py --report
```

默认读取 `artifacts/native-events/`，可用 `--output` 更换根目录。`--timeline` 按连接、接收顺序列出 UTC 时间、事件名和可选的观察目标。旧版记录只能显示留存样本。`--report` 生成跨连接的 `report.md`。各连接目录内另有：

- `timeline.jsonl`：逐条保存 SDK 回调时间和事件名，手动阶段标记另存为 `time` 和 `phase`。启动采集时加 `--full` 可附上每个完整原包，磁盘用量随事件量增长。
- `events.jsonl`：每种收到的事件最多保留前三个原包。原包可能含聊天、身份和位置，请勿公开。
- `results.json` 和 `report.md`：每 5 秒和断开时保存。报告区分采集模式，按收包数排序，操作窗口单列。分享前检查自填版本和平台信息。

`OBSERVED` 表示本连接收到同名事件；步骤内计数仅表示时间吻合。`NOT_OBSERVED` 表示已执行但未收到，`SUBSCRIBED` 仅表示已登记，`BLOCKED` 表示缺少条件，`UNTESTED` 表示未登记。`REJECTED` 需要匹配订阅请求 ID 的错误，`ERROR` 表示本地订阅异常。若断线或出现队列过载，缩小范围复测。连接前发生的事件无法补收，不能由沉默推断不支持。

来源：[MCWiki 事件表](https://mcwiki.rice-awa.top/api/page/Tutorial%3AWebSocket?format=wikitext&pretty=true)。脚本从[英文清单](native-events.md)读取事件名和操作提示。带「探索」的操作是待验证假设。账号、消费及文件操作只旁观已有流程，不为测试付款、注销或删除数据。

截至 2026 年 12 月 27 日（北京时间），四次实测中收到过同名包的事件标为 `[x]`，试过但没收到同名包的标为 `[-]`，没有操作记录的标为 `[ ]`。收到事件不代表已确认触发原因，详见[实机记录](../docs/reviews/2026-12-23-native-events-batch-1.zh.md)。

## 1 基础玩家行为

- [x] `PlayerMessage` 在聊天栏发送普通文字，不用命令。
- [x] `PlayerTransform` 原地转动视角，再走几步。
- [x] `PlayerTravelled` 连续步行、疾跑一段距离。
- [x] `PlayerTeleported` 用游戏内传送命令移动到已知安全位置。
- [x] `PlayerBounced` 从低处落到黏液块上，不要潜行。
- [x] `PlayerDied` 仅在测试副本中操作。先清空背包或开启死亡不掉落，再死亡并重生。
- [x] `BlockBroken` 亲手挖掉一块石头。
- [x] `BlockPlaced` 亲手放置一个方块。
- [x] `ItemAcquired` 走向地上的掉落物并拾取。
- [x] `ItemDropped` 从快捷栏丢出一个物品。
- [x] `ItemUsed` 投掷鸡蛋或吃食物。
- [-] `CraftingSessionCompleted` 打开工作台，合成后关闭界面。
- [-] `ScreenChanged` 打开背包、设置页，再回到游戏。

## 2 物品与交互

- [x] `ItemCrafted` 手动取出工作台合成的物品。
- [-] `ItemDestroyed` 在生存模式用尽一件工具的耐久。
- [-] `ItemEnchanted` 在附魔台完成一次附魔。
- [x] `ItemSmelted` 手动取出熔炉产物。
- [-] `PotionBrewed` 取出酿造完成的药水。
- [-] `CauldronUsed` 用水桶给炼药锅加水。
- [-] `JukeboxUsed` 把唱片放进唱片机。
- [x] `MobInteracted` 给羊喂小麦。
- [x] `MobKilled` 亲手击杀一只普通生物。
- [ ] `BossKilled` 亲手击败首领，不使用击杀命令。
- [x] `EntitySpawned` 用 `/summon chicken` 召唤鸡。
- [-] `VehicleExited` 坐进矿车再下车。
- [-] `SpecialMobBuilt` 探索：摆放雪块和雕刻南瓜造雪傀儡。
- [-] `BoardTextUpdated` 探索：在支持黑板的版本编辑并保存文字。

## 3 世界与区块

- [-] `ChunkChanged` 探索：跨越 X 坐标 15 到 16 的区块边界。
- [-] `ChunkLoaded` 前往视距外的新区域。
- [-] `ChunkUnloaded` 探索：远离原区域并等候卸载。
- [ ] `EndOfDay` 等待一天自然结束，不用时间命令。
- [-] `PortalBuilt` 搭建并点燃下界传送门。
- [-] `PortalUsed` 穿过已开启的传送门。
- [ ] `StartWorld` 从主菜单进入世界，若此时尚未连接则标记受限。
- [ ] `WorldGenerated` 创建新世界时检查连接是否仍在。
- [ ] `WorldLoaded` 观察世界载入完成时是否已经就绪。
- [ ] `WorldUnloaded` 探索：退出世界，检查断开前最后的事件。
- [ ] `WorldExported` 仅在原有导出流程中观察。
- [ ] `WorldFilesListed` 打开世界列表，检查连接是否仍在。

## 4 多人游戏与连接

- [ ] `PlayerJoin` 让第二名玩家在就绪后加入。
- [ ] `PlayerLeave` 让第二名玩家离开，房主留在游戏中。
- [ ] `ConnectionFailed` 探索：旁观另一次游戏连接失败。
- [ ] `JoinCanceled` 探索：在加入另一场游戏途中取消。
- [ ] `MultiplayerConnectionStateChanged` 探索：观察联机状态切换。
- [ ] `MultiplayerRoundStart` 探索：在有回合机制的多人场景开始一局。
- [ ] `MultiplayerRoundEnd` 探索：完成同一局游戏。
- [ ] `GameSessionStart` 进入存档时检查是否已有连接。
- [ ] `GameSessionComplete` 探索：正常结束游戏会话，检查断线前记录。

## 5 客户端与界面

- [-] `ApiInit` 探索：观察初始化阶段，早于就绪则标记受限。
- [-] `AppPaused` 进入暂停界面。
- [-] `AppResumed` 从暂停界面返回游戏。
- [-] `AppSuspended` 将客户端切到后台，留意连接是否中断。
- [-] `ConfigurationChanged` 探索：改变窗口尺寸或屏幕方向。
- [ ] `FirstTimeClientOpen` 仅旁观全新客户端首次启动，不清除数据。
- [ ] `FocusGained` 探索：切回游戏窗口。
- [ ] `FocusLost` 探索：切到另一个窗口。
- [ ] `HardwareInfo` 探索：旁观启动阶段，勿分享原包。
- [ ] `MenuShown` 探索：打开暂停菜单并停留。
- [ ] `OptionsUpdated` 探索：调整音量并恢复。
- [ ] `performanceMetrics` 探索：保持运行一分钟，再移动一段距离。
- [ ] `ScreenHeartbeat` 探索：在同一个界面停留一分钟。
- [ ] `StartClient` 启动客户端，若早于订阅则标记受限。
- [ ] `TextToSpeechToggled` 切换文字转语音选项后恢复。

## 6 教育版与智能体

- [ ] `AgentCommand` 让智能体移动一步。
- [ ] `AgentCreated` 在支持的环境创建智能体。
- [ ] `CameraUsed` 用教育版相机拍照。
- [ ] `MascotCreated` 创建智能体时对照观察，Wiki 标注已失效。
- [ ] `NpcPropertiesUpdated` 探索：编辑测试 NPC 的对话并保存。
- [ ] `PortfolioExported` 探索：旁观作品集导出。
- [ ] `SignInToEdu` 旁观教育版登录流程。

## 7 资源、账号与其他

- [ ] `AdditionalContentLoaded` 在附加包加载时检查是否已连接。
- [ ] `AwardAchievement` 仅在允许成就的环境观察自然解锁。
- [ ] `FileTransmissionCancelled` 探索：旁观文件传输取消。
- [ ] `FileTransmissionCompleted` 探索：旁观文件接收完成。
- [ ] `FileTransmissionStarted` 探索：旁观文件传输开始。
- [ ] `HasNewContent` 观察商城有新内容时的提示。
- [ ] `LicenseCensus` 探索：旁观已有的授权检查。
- [ ] `PackImportStage` 探索：旁观可信测试包导入过程。
- [ ] `PurchaseAttempt` 只观察已有购买流程的开始，否则标记受限。
- [ ] `PurchaseResolved` 只观察已有购买流程的结果，否则标记受限。
- [ ] `RegionalPopup` 探索：等待地区提示自然弹出。
- [ ] `RespondedToAcceptContent` 探索：观察对世界资源包提示的响应。
- [ ] `SignInToXboxLive` 旁观 Xbox 登录操作。
- [ ] `SignOutOfXboxLive` 旁观 Xbox 退出登录操作。
- [ ] `UgcDownloadCompleted` 探索：旁观用户内容下载完成。
- [ ] `UgcDownloadStarted` 探索：旁观用户内容开始下载。
- [ ] `UploadSkin` 旁观已有的皮肤更新。
