// Run only against the trusted Dashi checkout described in docs/theme-audit.md.
// Writes identifiers and measurements only. No HTML, text defaults or assets are copied.
import assert from "node:assert/strict";
import { readFileSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const project = resolve(process.argv[2], "skills/dashi-ppt/project");
const load = name => import(pathToFileURL(resolve(project, name)).href);
const local = createRequire(resolve(project, "package.json"));
const React = local("react");
const { renderToStaticMarkup } = local("react-dom/server");
const { THEME_PACKS, THEME_PAGES } = await load("scripts/workflow/theme-registry.mjs");
const { inspectLayout } = await load("scripts/workflow/inspect-fillplan.mjs");
const { mediaSlotsCanFit, isWritableMediaSlot, slotAcceptsKind } =
  await load("scripts/workflow/media-slots.mjs");
const { THEME_OVERRIDES, THEME_IMAGE_CONTEXTS } =
  await load("src/components/themes/theme-registry-codegen.mjs");
const { canonicalizeThemePageRuntime } = await load("src/components/themes/canonical-metadata.mjs");
const manifest = JSON.parse(readFileSync(resolve(project, "layout-manifest.json"), "utf8"));
const byKey = new Map(THEME_PAGES.map(p => [p.key, p]));
const rows = [];
const summaries = [];
const counts = arr => arr.reduce((t, n) => { t[n] = (t[n] || 0) + 1; return t; }, {});
const warnings = new Map();
const report = console.error;
console.error = (...args) => {
  const msg = String(args[0]).slice(0, 120);
  warnings.set(msg, (warnings.get(msg) || 0) + 1);
};

for (const { key, displayName, pageCount } of THEME_PACKS) {
  const { pages } = await load("src/components/themes/" + key + "/metadata.js");
  const { runtimePages } = await load("dist/theme-runtime/" + key + ".module.mjs");
  assert.equal(pages.length, pageCount);
  assert.equal(runtimePages.length, pageCount);
  const batch = [];
  for (const [i, entry] of runtimePages.entries()) {
    const meta = byKey.get(entry.key);
    assert.equal(meta.themeKey, key);
    assert.equal(meta.key, pages[i].key);
    assert.equal(meta.slot, entry.slot);
    assert.ok(manifest.layouts[entry.key]);
    const q = inspectLayout(entry.key);
    const { page, defaults } = canonicalizeThemePageRuntime(entry, THEME_OVERRIDES[key]);
    const canFit = n => mediaSlotsCanFit(q.mediaSlots, n, {
      requireInitialMedia: true, mediaKind: "image", exactCount: true,
    });
    const writable = q.mediaSlots.filter(isWritableMediaSlot);
    const imageSlots = writable.filter(s => slotAcceptsKind(s, "image"));
    const row = {
      key: entry.key, theme:key, slot:entry.slot, roles:q.roles, fields:q.fillPlan.text.length,
      arrays:q.arrayKeys.length, controls:q.controls.length,
      counts:q.countBindings.length, lengths:q.lengthBindings.length,
      media:q.mediaSlots.length, writable:writable.length,
      images:imageSlots.length, video:writable.some(s => slotAcceptsKind(s,"video")),
      fits:[1,2,3,4,5,6].filter(canFit),
      hosts:imageSlots.map(s=>({field:s.field, countKey:s.countKey, defaultCount:s.defaultCount,
        min:s.min, max:s.maxCount, initial:s.initialSrcSupported})),
      widths:q.fillPlan.text.filter(f => f.role === "title").map(f=>f.maxChars).filter(Number.isFinite),
    };
    try {
      const html = renderToStaticMarkup(React.createElement(page.Component,defaults));
      row.rendered = Boolean(html.trim());
      row.svg = /<svg\b/.test(html);
      row.img = /<img\b/.test(html);
      row.absolute = /position:absolute/.test(html);
    } catch (e) {
      row.rendered = false;
      row.error = e.name + " " + e.message.slice(0,90);
    }
    batch.push(row);
  }
  const have = k => batch.filter(r => r[k]).length;
  const fits = [1,2,3,4,5,6].map(n => batch.filter(r => r.fits.includes(n)).length);
  const summary = {key,displayName,pageCount,slots:new Set(batch.map(r => r.slot)).size,
    provider:!!THEME_IMAGE_CONTEXTS[key],override:!!THEME_OVERRIDES[key],
    rendered:have("rendered"), media:have("media"),images:have("images"), video:have("video"),
    svg:have("svg"),img:have("img"),counts:have("counts"),lengths:have("lengths"),fits,
    roleCounts:counts(batch.flatMap(r=>r.roles))};
  summaries.push(summary);
  console.log(key,displayName,pageCount,summary.rendered,summary.images,fits,summary.svg);
  rows.push(...batch);
}
console.error = report;
assert.equal(rows.length, THEME_PAGES.length);
assert.equal(new Set(rows.map(r=>r.key)).size, rows.length);
assert.equal(Object.keys(manifest.layouts).length, rows.length);
console.log("coverage",rows.length, "distinct slots",new Set(rows.map(r=>r.slot)).size,
  "exceptions",counts(rows.filter(r=>!r.rendered).map(r=>r.error)),"warning types",warnings.size);
writeFileSync(process.argv[3], JSON.stringify({summaries,rows,warnings:Object.fromEntries(warnings)},null,2));
