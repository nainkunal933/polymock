import { join } from "node:path";
import { fileURLToPath } from "node:url";
import { Plugin } from "@opencode/plugin";

const projectRoot = fileURLToPath(new URL(".", import.meta.url));

export default Plugin.define({
  id: "polymock",
  async setup(ctx) {
    await ctx.mcp.transform((editor) => {
      if (editor.get("polymock")) return;

      editor.set("polymock", {
        type: "local",
        command: [
          "uv",
          "run",
          "--locked",
          "--project",
          projectRoot,
          join(projectRoot, "src", "main.py"),
        ],
      });
    });
  },
});
