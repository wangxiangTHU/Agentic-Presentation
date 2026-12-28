// Exercise the JS API. The caller supplies the series and creates the chart.
const { resolve, join } = require("node:path");
const pptxgen = require("pptxgenjs");
const root = resolve(process.argv[2]);
const data = resolve(process.argv[3]);
const convert = require(join(root, "html2pptx.js"));

async function main() {
  const doc = new pptxgen();
  doc.layout = "LAYOUT_WIDE";
  const page = await convert(join(data, "chart_slot.html"), doc, { tmpDir: data });
  console.log("API slots", page.placeholders);
  const slot = page.placeholders.find(s => s.id === "trend");
  if (!slot) throw Error("No trend slot");
  const { x, y, w, h } = slot;
  page.slide.addChart(doc.ChartType.bar, [{
    name: "Hours", labels: ["Pick", "Pack", "Collect", "Transfer"], values: [28, 4, 12, 4],
  }], { x, y, w, h, barDir: "bar", showValue: true, objectName: "delay-by-phase" });
  await doc.writeFile({ fileName: join(data, "api-chart.pptx") });
}

main().catch(err => { console.error(err.message); process.exitCode = 1; });
