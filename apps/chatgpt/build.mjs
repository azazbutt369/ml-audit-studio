import { build } from "esbuild";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
const result = await build({
  entryPoints: ["widget.js"],
  bundle: true,
  minify: true,
  format: "iife",
  write: false,
});
mkdirSync("dist", { recursive: true });
writeFileSync(
  "dist/widget.html",
  readFileSync("widget.html", "utf8").replace(
    "/*bundle*/",
    () => result.outputFiles[0].text,
  ),
);
