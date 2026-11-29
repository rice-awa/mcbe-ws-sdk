import type { ConfigureAddon } from "../bootstrap";

/** Example capability with a validator that rejects invalid input before the handler runs. */
export const registerCustomGreeting: ConfigureAddon = (register) => {
  register("custom.greet", (_method, { name }) => ({ greeting: `Hello, ${name}!` }), {
    validate: ({ name }) => (typeof name === "string" && name.trim() ? null : "name must be a non-empty string"),
  });
};
