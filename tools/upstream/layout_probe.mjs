// Exercise the public contract and layout functions in a separate, pinned checkout.
import assert from "node:assert/strict";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";

const base = resolve(process.argv[2], "skills/dashi-ppt/project");
const load = path => import(pathToFileURL(resolve(base, path)).href);
const { validatePageContentPack, resolveContentMap } = await load("src/variant-contract.mjs");
const { materializeTemplateVariantProps } = await load("src/variant-materializer.mjs");
const { listLayoutsForContentPacks, materializeTemplateProjection, listLayouts } =
  await load("scripts/workflow/layout-query.mjs");
const { allocateDeckLayouts } = await load("scripts/workflow/layout-allocation.mjs");
const { THEME_PAGES, THEME_PACKS } = await load("scripts/workflow/theme-registry.mjs");

const pack = {
  pageIntent: "body",
  coreMessage: "等待拣货是最耗时的环节",
  title: { full: "仓库订单等待时间", short: "订单等待" },
  summary: { short: "按环节比较", full: "同一仓库，四个环节，单位为小时" },
  items: ["等待拣货", "打包复核", "等待揽收", "转运交接"].map((label, i) => ({
    label, id: "f" + i, value: [28, 4, 12, 4][i], unit: "小时", required: true,
  })),
};
const seed = "audit-1";
const options = { theme: "theme01", limit: 50, seed };
assert.deepEqual(validatePageContentPack(pack), []);
const conflict = validatePageContentPack({ ...pack, chartData: [{ ...pack.items[0], value: 29 }] });
assert.match(conflict.join(" "), /conflicts/);
assert.throws(() => resolveContentMap({ presentation: pack }, { title: "presentation.unknown" }));
console.log("registry", THEME_PACKS.length, THEME_PAGES.length, "conflicts", conflict);

const generic = listLayouts({ ...options, role: "metrics" });
const query = pages => listLayoutsForContentPacks({ ...options, pages });
const matrix = query([pack, pack, pack]);
console.log("role query", generic.length, "content query", matrix.map(p => p.length));
assert.equal(generic.length, 7);
assert.deepEqual(matrix.map(p => p.length), [26, 26, 26]);
const { assignments } = allocateDeckLayouts(matrix, seed);
const ids = rows => rows.map(row => row.map(x => x.layout));
const keys = ids(assignments);
assert.deepEqual(keys, ids(allocateDeckLayouts(matrix, seed).assignments));
assert.equal(new Set(keys.flat()).size, 9);
console.log("layouts", keys);

for (const [i, layout] of assignments[0].entries()) {
  const p = materializeTemplateProjection(layout, pack, i);
  assert.deepEqual([...p.projectedItemIds].sort(), pack.items.map(item => item.id));
  const render = source => resolveContentMap(
    { presentation: source }, p.contentMap, materializeTemplateVariantProps(source, p.structure),
  );
  const before = render(pack);
  const change = structuredClone(pack);
  change.items[0].value = 37;
  const after = render(change);
  // Only the first fact contains 28. In some variants both label and value include it.
  assert.notDeepEqual(before, after);
  assert.deepEqual(after, JSON.parse(JSON.stringify(before).replaceAll("28", "37")));
  console.log("projection", layout.layout, p.projectedItemIds, "only 28 changed to 37");
}

// Synthetic capacity sweep. Repeat the same labels and values with new required IDs.
const sizes = [2, 4, 5, 6, 7, 8, 10, 16];
const capacity = query(sizes.map(n => ({
  ...pack, items: Array.from({ length: n }, (_, i) => ({ ...pack.items[i % 4], id: "f" + i })),
})));
console.log("required items", sizes, "candidates", capacity.map(row => row.length));
assert.deepEqual(capacity.map(row => row.length), [35, 26, 18, 5, 2, 1, 1, 0]);
assert.throws(() => allocateDeckLayouts([capacity[sizes.indexOf(7)]], seed), /required 3/);
const media = query([1, 2, 3, 4].map(n => ({
  ...pack, media: Array.from({ length: n }, (_, i) => ({ src: "asset" + i + ".png" })),
})));
console.log("1-4 media slots", media.map(row => row.length));
assert.deepEqual(media.map(row => row.length), [8, 8, 3, 2]);
