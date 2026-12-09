/**
 * `open-in-zathura` tool: shows the user a document in a zathura window.
 * Anything pandoc reads (Markdown, reST, HTML, Org, LaTeX, docx, ...) is converted to a PDF first;
 * a PDF opens as it is. Runs in pi's own process, so it reaches the display that the sandbox blocks.
 * Returns once the PDF is built; zathura stays open on its own.
 */
import { execFile, spawn } from "node:child_process";
import { mkdtemp } from "node:fs/promises";
import { tmpdir } from "node:os";
import { basename, extname, join, resolve } from "node:path";
import { promisify } from "node:util";
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";
import { Type } from "typebox";

const run = promisify(execFile);

export default function (pi: ExtensionAPI) {
  pi.registerTool({
    name: "open-in-zathura",
    label: "open in zathura",
    description:
      "Show the user a document (e.g. a rendered review report) in a new window: a PDF, or any text " +
      "format pandoc reads (Markdown, reST, HTML, Org, LaTeX, docx, ...), converted to PDF. " +
      "Returns at once; the window stays open. Use it instead of pasting long documents into the chat.",
    promptSnippet: "open-in-zathura: show the user a document (Markdown, PDF, ...) in a window",
    parameters: Type.Object({
      path: Type.String({ minLength: 1, description: "The file to show" }),
    }),
    async execute(_id, { path }, signal, _onUpdate, ctx) {
      const file = resolve(ctx.cwd, path);
      let pdf = file;
      if (extname(file).toLowerCase() !== ".pdf") {
        // A fresh temp dir, so the PDF never overwrites a file next to the source.
        pdf = join(await mkdtemp(join(tmpdir(), "open-in-zathura-")), basename(file, extname(file)) + ".pdf");
        // Build first, so a pandoc error reaches the model instead of an empty window.
        await run("pandoc", ["-t", "pdf", file, "--pdf-engine=groff", "-o", pdf], { signal });
      }
      spawn("zathura", [pdf], { detached: true, stdio: "ignore" }).on("error", () => {}).unref();
      return { content: [{ type: "text", text: `Opened ${pdf} in zathura.` }], details: { pdf } };
    },
  });
}
