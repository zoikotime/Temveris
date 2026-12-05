/**
 * Phase 7A/B1: the web app takes its product identity from src/brand.js.
 * Guard: no string literal, template text or JSX text in src/ (outside tests)
 * spells the product name or the support address. Installer file names stay
 * literal because they must match the built files.
 */
import { describe, it, expect } from "vitest";
import fs from "fs";
import path from "path";
import { parse } from "@babel/parser";

import { BRAND } from "../brand";

const SRC = path.resolve(__dirname, "..");
const WORDS = ["Temveris", "support@temveris.example"];
const ALLOWED = new Set(["brand.js", "config.js"]);
const INSTALLER = /\.(app|dmg|exe|deb)\b/;

function walk(node, visit) {
  if (!node || typeof node.type !== "string") return;
  visit(node);
  for (const key of Object.keys(node)) {
    if (key === "loc" || key === "leadingComments" || key === "trailingComments") continue;
    const v = node[key];
    if (Array.isArray(v)) v.forEach((c) => walk(c, visit));
    else if (v && typeof v.type === "string") walk(v, visit);
  }
}

function sourceFiles(dir) {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((d) => {
    const p = path.join(dir, d.name);
    if (d.isDirectory()) return d.name === "__tests__" ? [] : sourceFiles(p);
    return /\.(js|jsx)$/.test(d.name) ? [p] : [];
  });
}

describe("brand config", () => {
  it("holds the template identity", () => {
    expect(BRAND.name).toBe("Temveris");
    expect(BRAND.tagline).toBe("The Trusted Record of Work");
    expect(BRAND.supportEmail).toMatch(/@/);
    expect(BRAND.wordmark && BRAND.wordmarkWhite && BRAND.icon).toBeTruthy();
  });

  it("index.html carries the same title for the first paint", () => {
    const html = fs.readFileSync(path.resolve(SRC, "../index.html"), "utf-8");
    expect(html).toContain(`<title>${BRAND.name} — ${BRAND.tagline}</title>`);
  });

  it("no source file hard-codes the product name or support address", () => {
    const hits = [];
    for (const file of sourceFiles(SRC)) {
      if (ALLOWED.has(path.relative(SRC, file).replace(/\\/g, "/"))) continue;
      const code = fs.readFileSync(file, "utf-8");
      if (!WORDS.some((w) => code.includes(w))) continue;
      const ast = parse(code, { sourceType: "module", plugins: ["jsx"] });
      walk(ast.program, (n) => {
        const text = n.type === "StringLiteral" ? n.value
          : n.type === "TemplateElement" ? n.value.raw
          : n.type === "JSXText" ? n.value : null;
        if (text && WORDS.some((w) => text.includes(w)) && !INSTALLER.test(text)) {
          hits.push(`${path.relative(SRC, file)}:${n.loc.start.line} ${text.trim().slice(0, 60)}`);
        }
      });
    }
    expect(hits).toEqual([]);
  });
});
