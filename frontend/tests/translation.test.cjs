const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const { test } = require("node:test");
const vm = require("node:vm");
const ts = require("typescript");

const compiled = ts.transpileModule(readFileSync(path.join(__dirname, "../lib/translation.ts"), "utf8"), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2020 },
}).outputText;
const helpers = {};
vm.runInNewContext(compiled, { exports: helpers, navigator: { languages: ["fr"] } });
const { missingNumbers, supportsPair, languageMatches } = helpers;

test("numbers respect different scripts, time notation, groups and repeated digits", () => {
  assert.deepEqual([...missingNumbers("12,000 at 18:30", "１８시 ３０분 12000원")], []);
  assert.deepEqual([...missingNumbers("Platform 77 at 10:20", "11시 20분에 7번 플랫폼")], ["77", "10"]);
  assert.deepEqual([...missingNumbers("12, 12, 12", "12")], ["12"]);
  assert.deepEqual([...missingNumbers("ABC", "DEF")], []);
});

test("exclude local comparisons with unsupported source or destination", () => {
  const engine = { supported_languages: ["eng_Latn", "kor_Hang"] };
  assert.equal(supportsPair(engine, "eng_Latn", "kor_Hang"), true);
  assert.equal(supportsPair(engine, "zul_Latn", "kor_Hang"), false);
  assert.equal(supportsPair(engine, "eng_Latn", "zul_Latn"), false);
  assert.equal(supportsPair({}, "eng_Latn", "zul_Latn"), true);
});

test("language search supports Korean, native names, browser locale and FLORES codes", () => {
  const japanese = { code: "jpn_Jpan", name: "Japanese" };
  for (const q of ["Japane", " jPN_J ", "일본어", "日本語", "japonais"]) {
    assert.ok(languageMatches(japanese, q), q);
  }
  assert.equal(languageMatches(japanese, "English"), false);
  assert.ok(languageMatches({ code: "zho_Hant", name: "Chinese (Traditional)" }, "중국어"));
});
