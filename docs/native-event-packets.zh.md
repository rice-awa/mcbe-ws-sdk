# 原生事件数据包模板

以下 JSON 来自 2026 年 12 月 23 日至 27 日的实机记录（北京时间），覆盖 16 种已收到的原生事件。每个代码块都是一条完整的 WebSocket 消息，可以直接解析。要订阅这些事件，请参阅[原生事件与业务拦截](native-events.zh.md)。

- 按 `header.eventName` 区分事件。`header.version` 保留原包数值，不代表游戏版本。探针额外记录的时间和事件名不属于消息本身。
- 玩家名称、非空接收者和聊天正文分别替换为 `<PLAYER_NAME>`、`<RECIPIENT_NAME>` 和 `<MESSAGE>`。实体 ID 和坐标使用同类型的示例数字。空字符串、布尔值、物品标识和方法编号等保留样本值。
- 每个示例只展示一次回调。不同包中的相同示例 ID 或坐标不表示同一实体或位置。字段取值不构成完整枚举。

## 聊天与命令消息

`PlayerMessage` 的三种样本都直接在 `body` 中提供发送者和正文。普通聊天和广播的 `receiver` 为空字符串，私聊样本则有接收者。

### PlayerMessage · chat

```json
{
  "header": {
    "eventName": "PlayerMessage",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "message": "<MESSAGE>",
    "receiver": "",
    "sender": "<PLAYER_NAME>",
    "type": "chat"
  }
}
```

### PlayerMessage · say

```json
{
  "header": {
    "eventName": "PlayerMessage",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "message": "<MESSAGE>",
    "receiver": "",
    "sender": "<PLAYER_NAME>",
    "type": "say"
  }
}
```

### PlayerMessage · tell

```json
{
  "header": {
    "eventName": "PlayerMessage",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "message": "<MESSAGE>",
    "receiver": "<RECIPIENT_NAME>",
    "sender": "<PLAYER_NAME>",
    "type": "tell"
  }
}
```

## 玩家移动与状态

### PlayerTransform

```json
{
  "header": {
    "eventName": "PlayerTransform",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": -22.39079284667969
    }
  }
}
```

### PlayerTravelled

```json
{
  "header": {
    "eventName": "PlayerTravelled",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "isUnderwater": false,
    "metersTravelled": 1.042435884475708,
    "newBiome": 0,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": -22.39079284667969
    },
    "travelMethod": 0
  }
}
```

### PlayerTeleported

```json
{
  "header": {
    "eventName": "PlayerTeleported",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "cause": 3,
    "itemType": 1,
    "metersTravelled": 1.620010375976562,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 62.56480407714844
    }
  }
}
```

### PlayerBounced

```json
{
  "header": {
    "eventName": "PlayerBounced",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "block": {
      "aux": 0,
      "id": "slime",
      "namespace": "minecraft"
    },
    "bounceHeight": 2,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 14.28633117675781
    }
  }
}
```

### PlayerDied

```json
{
  "header": {
    "eventName": "PlayerDied",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "cause": 13,
    "inRaid": false,
    "killer": {
      "color": 0,
      "id": -4294967299,
      "type": 1,
      "variant": -1
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": -208.3658142089844
    }
  }
}
```

## 方块破坏与放置

这两个样本中的 `player.position` 是玩家位置，包中没有目标方块的坐标。

### BlockBroken

```json
{
  "header": {
    "eventName": "BlockBroken",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "block": {
      "aux": 0,
      "id": "grass_block",
      "namespace": "minecraft"
    },
    "count": 1,
    "destructionMethod": 0,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": -76.65740966796875
    },
    "tool": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 255,
      "id": "",
      "maxStackSize": 255,
      "namespace": "",
      "stackSize": 0
    },
    "variant": 0
  }
}
```

### BlockPlaced

```json
{
  "header": {
    "eventName": "BlockPlaced",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "block": {
      "aux": 0,
      "id": "slime",
      "namespace": "minecraft"
    },
    "count": 1,
    "placedUnderWater": false,
    "placementMethod": 0,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 14.66131591796875
    },
    "tool": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 0,
      "id": "slime",
      "maxStackSize": 64,
      "namespace": "minecraft",
      "stackSize": 64
    }
  }
}
```

## 物品获取、使用与制作

`ItemCrafted` 样本包含合成数量和配方书状态。它不能用作 `CraftingSessionCompleted` 的模板。

### ItemAcquired

```json
{
  "header": {
    "eventName": "ItemAcquired",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "acquisitionMethodId": 1,
    "count": 1,
    "item": {
      "aux": 0,
      "id": "nether_wart_block",
      "namespace": "minecraft"
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 96.61871337890625
    }
  }
}
```

### ItemDropped

```json
{
  "header": {
    "eventName": "ItemDropped",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "count": 1,
    "item": {
      "aux": 0,
      "id": "nether_wart_block",
      "namespace": "minecraft"
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 98.489990234375
    }
  }
}
```

### ItemUsed

```json
{
  "header": {
    "eventName": "ItemUsed",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "count": 1,
    "item": {
      "aux": 0,
      "id": "chicken_spawn_egg",
      "namespace": "minecraft"
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 95.49603271484375
    },
    "useMethod": 6
  }
}
```

### ItemCrafted

```json
{
  "header": {
    "eventName": "ItemCrafted",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "count": 4,
    "craftedAutomatically": false,
    "endingTabId": 4,
    "hasCraftableFilterOn": false,
    "item": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 60,
      "id": "oak_planks",
      "maxStackSize": 64,
      "namespace": "minecraft",
      "stackSize": 4
    },
    "numberOfTabsChanged": -1,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": -114.8347091674805
    },
    "recipeBookShown": true,
    "startingTabId": 4,
    "usedCraftingTable": true,
    "usedSearchBar": false
  }
}
```

### ItemSmelted

```json
{
  "header": {
    "eventName": "ItemSmelted",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "fuelSource": {
      "aux": 0,
      "id": "coal_block",
      "namespace": "minecraft"
    },
    "item": {
      "aux": 0,
      "id": "cooked_chicken",
      "namespace": "minecraft"
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 78.65357971191406
    }
  }
}
```

## 实体生成与交互

`EntitySpawned` 和 `MobInteracted` 样本中的 `mob.type` 是数字，`MobKilled` 中的 `victim.type` 则是带命名空间的字符串。

### EntitySpawned

```json
{
  "header": {
    "eventName": "EntitySpawned",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "mob": {
      "type": 10
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 95.49603271484375
    },
    "spawnType": 1
  }
}
```

### MobInteracted

```json
{
  "header": {
    "eventName": "MobInteracted",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "interactionType": 8,
    "mob": {
      "color": 0,
      "type": 13,
      "variant": 0
    },
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": -41.45013427734375
    }
  }
}
```

### MobKilled

```json
{
  "header": {
    "eventName": "MobKilled",
    "messagePurpose": "event",
    "version": 17104896
  },
  "body": {
    "armorBody": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 255,
      "id": "",
      "maxStackSize": 255,
      "namespace": "",
      "stackSize": 0
    },
    "armorFeet": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 255,
      "id": "",
      "maxStackSize": 255,
      "namespace": "",
      "stackSize": 0
    },
    "armorHead": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 255,
      "id": "",
      "maxStackSize": 255,
      "namespace": "",
      "stackSize": 0
    },
    "armorLegs": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 255,
      "id": "",
      "maxStackSize": 255,
      "namespace": "",
      "stackSize": 0
    },
    "armorTorso": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 255,
      "id": "",
      "maxStackSize": 255,
      "namespace": "",
      "stackSize": 0
    },
    "isMonster": true,
    "killMethodType": 2,
    "player": {
      "color": "ff54ffff",
      "dimension": 0,
      "id": -4294967297,
      "name": "<PLAYER_NAME>",
      "position": {
        "x": 10.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:player",
      "variant": 0,
      "yRot": 100.735595703125
    },
    "playerIsHiddenFrom": false,
    "victim": {
      "color": 0,
      "dimension": 0,
      "id": -4294967298,
      "position": {
        "x": 11.5,
        "y": 64.0,
        "z": -20.25
      },
      "type": "minecraft:creaking",
      "variant": 0,
      "yRot": 0.0
    },
    "weapon": {
      "aux": 0,
      "enchantments": [],
      "freeStackSize": 0,
      "id": "chicken_spawn_egg",
      "maxStackSize": 64,
      "namespace": "minecraft",
      "stackSize": 64
    }
  }
}
```
