import { world } from "@minecraft/server";

/**
 * Run as an exact online player, or in the overworld when player is omitted.
 *
 * This is an execution channel only. Deciding which commands a caller may run
 * is the host's responsibility and belongs before the capability is invoked.
 */
export function handleRunWorldCommand(payload: { command?: unknown; player?: unknown }): {
  ok: boolean;
  payload: { output: string; successCount: number };
} {
  const command = typeof payload.command === "string" ? payload.command.trim() : "";
  if (!command) {
    return {
      ok: false,
      payload: { output: "命令不能为空", successCount: 0 },
    };
  }
  if (payload.player !== undefined && typeof payload.player !== "string") {
    return {
      ok: false,
      payload: { output: "player 必须是字符串", successCount: 0 },
    };
  }

  try {
    const player =
      payload.player === undefined ? undefined : world.getAllPlayers().find((entry) => entry.name === payload.player);
    if (payload.player !== undefined && !player) {
      return {
        ok: false,
        payload: { output: `未找到在线玩家：${payload.player}`, successCount: 0 },
      };
    }
    const result = player ? player.runCommand(command) : world.getDimension("overworld").runCommand(command);
    return {
      ok: true,
      payload: {
        output: result.successCount === 0 ? "命令已返回，成功应用次数为 0" : "命令执行成功",
        successCount: result.successCount,
      },
    };
  } catch (error) {
    return {
      ok: false,
      payload: {
        output: error instanceof Error ? error.message : String(error),
        successCount: 0,
      },
    };
  }
}
