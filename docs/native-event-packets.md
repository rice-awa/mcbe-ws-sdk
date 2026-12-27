# Native event packet examples

Each example is a complete WebSocket message you can copy into a JSON parser. The examples cover 16 native events captured in Bedrock between December 23 and 27, 2026 (Beijing time). To receive these events in your own application, see [Subscribe per connection](native-events.md#subscribe-per-connection).

- Use `header.eventName` to identify the event. `header.version` is the value Bedrock sent, not the game version. The timestamp and extra event name that the probe logs alongside each packet are omitted.
- `<PLAYER_NAME>`, `<RECIPIENT_NAME>` and `<MESSAGE>` stand in for player names, nonempty recipient names and chat text. Entity IDs and coordinates use example numbers of the original types. Other values, including empty strings, booleans, item IDs and method codes, come from the captures.
- Each example shows one callback. Matching IDs or coordinates across examples do not imply that the events involved the same entity or location. The values shown are only a subset of the possible values.

## Chat and command messages

All three `PlayerMessage` examples carry the sender and message text directly in `body`. The `chat` and `say` examples have an empty `receiver` string. The private message (`tell`) names a recipient.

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

## Player movement and status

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

## Breaking and placing blocks

In both examples, `player.position` gives the player's location. Neither packet includes the coordinates of the block itself.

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

## Items, crafting and smelting

The `ItemCrafted` packet shows how many items the player crafted and whether the recipe book was open. It does not indicate that the crafting session ended. That would be a separate event, `CraftingSessionCompleted`.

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

## Spawning and interacting with entities

Check the field type before comparing entity identifiers. In `EntitySpawned` and `MobInteracted`, `mob.type` is a number. In `MobKilled`, `victim.type` is a namespaced string.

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
