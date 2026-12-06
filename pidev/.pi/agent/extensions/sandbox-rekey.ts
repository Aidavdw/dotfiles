/**
 * Loads pi-sandbox with its Alt+S shortcut remapped (Alt+S is taken by pi-plan-mode).
 * pi-sandbox's own extension is disabled in settings.json ("extensions": []),
 * so package updates still apply but this wrapper is what actually loads it.
 */
import { homedir } from "node:os";
import { join } from "node:path";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

const REMAP: Record<string, string> = { "alt+s": "alt+shift+s" };

export default async function (pi: ExtensionAPI) {
  // Absolute path: this file is a symlink into ~/dotfiles, so relative imports would break.
  const mod = await import(join(homedir(), ".pi/agent/npm/node_modules/pi-sandbox/index.ts"));

  const proxied = new Proxy(pi, {
    get(target, prop) {
      if (prop === "registerShortcut") {
        return (key: string, opts: unknown) =>
          target.registerShortcut((REMAP[String(key).toLowerCase()] ?? key) as never, opts as never);
      }
      const v = Reflect.get(target, prop, target);
      return typeof v === "function" ? v.bind(target) : v;
    },
  });

  return mod.default(proxied);
}
