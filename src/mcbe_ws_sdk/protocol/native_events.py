"""Native Bedrock event bodies based on captured WebSocket packets."""

from typing import Any, ClassVar

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel


class NativeEventBody(BaseModel):
    """A typed subscription binds a body model to its exact wire name."""

    model_config = ConfigDict(extra="allow")
    event_name: ClassVar[str]


class _Record(BaseModel):
    model_config = ConfigDict(extra="allow", strict=True, alias_generator=to_camel)


class Position(_Record):
    """Entity coordinates in the reported dimension."""

    x: float
    y: float
    z: float


class _LocatedEntity(_Record):
    dimension: int
    id: int
    position: Position
    type: str
    variant: int
    y_rot: float


class Player(_LocatedEntity):
    """Player as reported at the time of the event."""

    color: str
    name: str


class Victim(_LocatedEntity):
    """Killed entity with a namespaced type and numeric color."""

    color: int


class SpawnedMob(_Record):
    """Spawn reports identify the mob by numeric type only."""

    type: int


class Mob(_Record):
    """Numeric mob description reported for interactions."""

    type: int
    color: int
    variant: int


class Killer(Mob):
    """Killer description included in a player death report."""

    id: int


class Identifier(_Record):
    """Block or item identifier with its auxiliary value."""

    namespace: str
    id: str
    aux: int


class ItemStack(Identifier):
    """Stack details, including empty slots with blank identifiers."""

    stack_size: int
    free_stack_size: int
    max_stack_size: int
    # Captures only contain empty lists, so the element schema is unknown.
    enchantments: list[Any]


class _PlayerEvent(NativeEventBody):
    model_config = ConfigDict(strict=True, alias_generator=to_camel)
    player: Player


class PlayerTransformEvent(_PlayerEvent):
    """Player position and rotation update."""

    event_name = "PlayerTransform"


class PlayerTravelledEvent(_PlayerEvent):
    """Distance travelled and travel conditions."""

    event_name = "PlayerTravelled"
    is_underwater: bool
    meters_travelled: float
    new_biome: int
    travel_method: int


class PlayerTeleportedEvent(_PlayerEvent):
    """Teleport distance and game-supplied cause and item codes."""

    event_name = "PlayerTeleported"
    cause: int
    item_type: int
    meters_travelled: float


class PlayerBouncedEvent(_PlayerEvent):
    """Bounce height and block involved."""

    event_name = "PlayerBounced"
    block: Identifier
    bounce_height: int


class PlayerDiedEvent(_PlayerEvent):
    """Death cause, raid status and killer details."""

    event_name = "PlayerDied"
    cause: int
    in_raid: bool
    killer: Killer


class _BlockEvent(_PlayerEvent):
    block: Identifier
    count: int
    tool: ItemStack


class BlockBrokenEvent(_BlockEvent):
    """Broken block and tool. The position belongs to the player."""

    event_name = "BlockBroken"
    destruction_method: int
    variant: int


class BlockPlacedEvent(_BlockEvent):
    """Placed block and tool. The position belongs to the player."""

    event_name = "BlockPlaced"
    placement_method: int
    placed_under_water: bool


class _CountedItemEvent(_PlayerEvent):
    count: int
    item: Identifier


class ItemAcquiredEvent(_CountedItemEvent):
    """Item acquisition and method code."""

    event_name = "ItemAcquired"
    acquisition_method_id: int


class ItemDroppedEvent(_CountedItemEvent):
    """Dropped item and quantity."""

    event_name = "ItemDropped"


class ItemUsedEvent(_CountedItemEvent):
    """Item use and method code."""

    event_name = "ItemUsed"
    use_method: int


class ItemCraftedEvent(_PlayerEvent):
    """Crafting output and recipe interface state."""

    event_name = "ItemCrafted"
    item: ItemStack
    count: int
    crafted_automatically: bool
    ending_tab_id: int
    has_craftable_filter_on: bool
    number_of_tabs_changed: int
    recipe_book_shown: bool
    starting_tab_id: int
    used_crafting_table: bool
    used_search_bar: bool


class ItemSmeltedEvent(_PlayerEvent):
    """Smelting output and fuel source."""

    event_name = "ItemSmelted"
    item: Identifier
    fuel_source: Identifier


class EntitySpawnedEvent(_PlayerEvent):
    """Spawned mob and spawn type code."""

    event_name = "EntitySpawned"
    mob: SpawnedMob
    spawn_type: int


class MobInteractedEvent(_PlayerEvent):
    """Interaction code and target mob."""

    event_name = "MobInteracted"
    mob: Mob
    interaction_type: int


class MobKilledEvent(_PlayerEvent):
    """Kill details, victim and equipment stacks."""

    event_name = "MobKilled"
    victim: Victim
    is_monster: bool
    kill_method_type: int
    player_is_hidden_from: bool
    weapon: ItemStack
    armor_body: ItemStack
    armor_feet: ItemStack
    armor_head: ItemStack
    armor_legs: ItemStack
    armor_torso: ItemStack
