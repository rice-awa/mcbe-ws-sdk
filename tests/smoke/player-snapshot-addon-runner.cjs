// Supply game state while the shared harness runs the real router and default handler.
const { minecraft } = require("../../addon/tests/v2-live.cjs");

const players = [
  {
    name: "Alex",
    getComponent: () => ({ currentValue: 18.6 }),
    getTags: () => ["builder", "玩家"],
    location: { x: 1.6, y: 64.2, z: -3.8 },
    dimension: { id: "minecraft:overworld" },
    getGameMode: () => "Survival",
  },
  {
    name: "OtherPlayer",
    getComponent: () => undefined,
    getTags: () => [],
    location: { x: 0, y: 80, z: 0 },
    dimension: { id: "minecraft:overworld" },
    getGameMode: () => "Creative",
  },
];

minecraft.world.getAllPlayers = () => players;
minecraft.world.getPlayers = ({ name }) => players.filter((player) => player.name === name);
