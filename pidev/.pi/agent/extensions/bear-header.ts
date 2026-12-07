/**
 * Minimal startup header: ascii bear with the pi logo and version beside it.
 * Pair with "quietStartup": true in settings.json to also hide the resource listing.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { VERSION } from "@earendil-works/pi-coding-agent";
import { foregroundAnsi, rgbColor } from "@earendil-works/pi-tui";

const BEAR = [
  "⠀⠀⠀⠀⢠⣤⠶⢦⣤⣤⣤⣤⣤⠶⢦⣤",
  "⠀⠀⠀⠀⠸⢷⠉⠁⠀⠀⠀⠀⠀⠉⠁⠿⡶⠖⠒⠒⠲⠶⠦⢤⣀",
  "⠀⠀⠀⠀⠀⢸⠀⠀⠠⠀⠀⠠⠀⠀⢠⠀⠘⢳⠀⠀⠀⠀⠀⠀⠉⠙⢳⣤",
  "⠀⠀⠀⠀⠀⠈⣿⣄⡀⣶⣶⡆⣀⡼⠏⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠀⠉⣧⡄",
  "⠀⠀⠀⠀⠀⠀⠀⣯⡍⣒⠒⠚⠉⠀⠀⠀⠀⠀⠀⡄⠀⠀⠀⠀⠀⠀⠀⠀⢸⡇",
  "⠀⠀⠀⠀⠀⠀⠀⢹⣇⠀⠳⠦⣿⡇⠀⠀⠀⠀⣀⡇⠀⠀⠀⠀⠀⠀⠀⠀⡾⠇",
  "⠀⠀⠀⠀⠀⠀⠀⠘⢻⣀⠀⠀⣀⣷⡆⠀⠀⢀⣿⠋⠉⣉⡽⢧⠀⠀⠀⣤⠇",
  "⠀⠀⠀⠀⠀⠀⠀⠸⠿⠤⠤⠴⠛⢿⣧⣤⣤⡼⠛⠒⠚⠉⠸⠯⠤⠤⠼⠛",
];
const PI = [
  "",
  "⣠⣶⣶⣶⣶⣶⣶⣶",
  "⠋⠀⣿⠀⠀⢸⡇⠀",
  "⠀⢀⡿⠀⠀⢸⡇⠀",
  "⠀⣸⠇⠀⠀⢸⡇⠀",
  "⠰⠏⠀⠀⠀⠘⠧⠞",
];
const ORANGE = rgbColor(240, 140, 40);
const WIDTH = Math.max(...BEAR.map((l) => [...l].length));

export default function (pi: ExtensionAPI) {
  pi.on("session_start", (_event, ctx) => {
    if (ctx.mode !== "tui") return;
    ctx.ui.setHeader((_tui, theme) => ({
      render(): string[] {
        return BEAR.map((line, i) => {
          const bear = theme.fg("accent", line);
          if (!PI[i]) return bear;
          // Braille blank (not space) keeps padding the same width as the art in every font.
          const pad = "⠀".repeat(WIDTH - [...line].length + 3);
          return `${bear}${pad}${foregroundAnsi(ORANGE, theme.getColorMode())}${PI[i]}\x1b[39m${i === 1 ? theme.fg("dim", `  v${VERSION}`) : ""}`;
        });
      },
      invalidate() {},
    }));
  });
}
