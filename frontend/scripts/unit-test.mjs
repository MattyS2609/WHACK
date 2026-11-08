// Runs the frontend's pure-logic unit tests without extra dependencies:
// transpiles each tested lib/*.ts module with the project's TypeScript, then runs node --test.
import { readFileSync, writeFileSync, mkdirSync, readdirSync } from "node:fs";
import { spawnSync } from "node:child_process";
import ts from "typescript";

const out = ".unit-build";
mkdirSync(out, { recursive: true });
const tests = readdirSync("lib").filter((name) => name.endsWith(".test.mjs"));
for (const test of tests) {
  const source = `lib/${test.replace(".test.mjs", ".ts")}`;
  const { outputText } = ts.transpileModule(readFileSync(source, "utf8"), {
    compilerOptions: { module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2020 },
  });
  writeFileSync(`${out}/${test.replace(".test.mjs", ".mjs")}`, outputText);
}
const result = spawnSync(process.execPath, ["--test", ...tests.map((test) => `lib/${test}`)], { stdio: "inherit" });
process.exit(result.status ?? 1);
