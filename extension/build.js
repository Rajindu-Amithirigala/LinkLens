// Builds the extension into dist/, ready to load in Chrome.
import { cpSync, rmSync } from "node:fs";
import { build } from "esbuild";

rmSync("dist", { recursive: true, force: true });
cpSync("public", "dist", { recursive: true });
await build({
  entryPoints: ["src/popup.ts"],
  outdir: "dist",
  bundle: true,
  format: "esm",
  target: "chrome123",
  minify: true,
  logLevel: "info",
});
