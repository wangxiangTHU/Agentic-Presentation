// Protocol interoperability fixture. No model is called or scored.
import assert from "node:assert/strict";
import {readFile, mkdtemp} from "node:fs/promises";
import {tmpdir} from "node:os";
import {join} from "node:path";
import {Client} from "@modelcontextprotocol/sdk/client/index.js";
import {StdioClientTransport} from "@modelcontextprotocol/sdk/client/stdio.js";

const root = await mkdtemp(join(tmpdir(), "presentation-client-"));
const plan = JSON.parse(await readFile(new URL("./scenario.json", import.meta.url), "utf8"));
const client = new Client({name:"presentation-test",version:"1.0.0"});
const transport = new StdioClientTransport({
  command: process.argv[2] ?? "python",
  args: ["-m", "agentic_presentation", "--root", root, "serve"]
});
let calls = 0;
async function call(name, args, hasImage = false) {
  const result = await client.callTool({name,arguments:args});
  assert.equal(result.isError, false, result.content[0].text.slice(0,300));
  assert.ok(result.structuredContent.ok);
  if (hasImage) {
    const png = result.content.find(block => block.type === "image");
    assert.equal(png.mimeType, "image/png");
    const bytes = Buffer.from(png.data,"base64");
    assert.deepEqual(bytes,await readFile(result.structuredContent.images[0]));
  }
  calls++;
  return result.structuredContent.data;
}
const start = Date.now();
try {
  await client.connect(transport);
  const {tools} = await client.listTools();
  assert.ok(tools.every(t => t.inputSchema && t.outputSchema));
  const profile = await call("get_capabilities",{});
  assert.ok(profile.html_screenshot && profile.pptx_preview,"Requires Chrome and Office");
  const library = await call("design_library",{keyword:"仓储"});
  assert.ok(library.industries.logistics);
  const guide = await call("recommend_design",{
    industry:"research",purpose:"defense",audience:"experts",relationship:"uncertainty"
  });
  assert.equal(guide.options[0].key,"journal");
  const query = {tags:["并列"],content:{title:"Three priorities",items:
    ["Scope","Time","Cost"].map(heading=>({heading,body:"Check this item."}))}};
  const matches = await call("find_atomic_layouts",query);
  assert.deepEqual(matches.candidates.map(c=>c.key),["cards"]);
  const themes = await call("get_theme_tokens",{});
  assert.equal(Object.keys(themes.themes).length,4);
  const atom = await call("compose_atomic_slide",{...query,theme:themes.themes.tech,
    slide_id:"pillars",purpose:"List three priorities"});
  assert.equal(atom.layout,"cards");
  assert.equal(atom.plan.content.h2,"Cost");
  const {workspace_id} = await call("create_presentation_workspace",{slide_count:1});
  const deck = {workspace_id};
  const page = {...deck,position:1};
  const free = {slide_id:"author",role:"cover",purpose:"A host supplied layout",title:"Trial",
    canvas:{layers:[{id:"title",kind:"text",size:32,x:1,y:1,width:8,height:0.1,grow:true}]}};
  const check = await call("preflight_canvas",{...deck,plans:[free],repair:true});
  assert.ok(check.ready && check.measured);
  assert.equal(check.pages[0].changes[0].field,"height");
  assert.ok(check.pages[0].plan.canvas.layers[0].height > 0.1);
  const allocation = await call("allocate_deck_layouts",{...deck,plans:[plan],measure_text:true});
  assert.ok(allocation.ready && allocation.measured);
  plan.layout_id = allocation.pages[0].selected;
  const {revision,slide} = await call("put_slide",{...page,plan});
  assert.equal(slide.plan.layout_id,plan.layout_id);
  const first = await call("render_slide",page,true);
  const pixels = await call("analyze_render",{...page,evidence_id:first.evidence_ids[0]},true);
  assert.ok(pixels.before.length && pixels.changes.length===0);
  await call("record_review",{...page,review:{evidence_id:first.evidence_ids[0],
    verdict:"fail",summary:"Protocol fixture: pluralize days."}});
  await call("apply_slide_patch",{...page,expected_revision:revision,
    element_id:"second",value:"Trial B   6 days"});
  assert.deepEqual((await call("get_task_status",deck)).reviews,{});
  const next = await call("render_slide",page,true);
  assert.notEqual(first.evidence_ids[0],next.evidence_ids[0]);
  const fixture = {verdict:"pass",summary:"Automated protocol fixture only"};
  await call("record_review",{...page,review:{...fixture,evidence_id:next.evidence_ids[0]}});
  await call("render_deck",deck,true);
  const exported = await call("export_pptx",deck,true);
  await call("record_review",{...deck,review:{...fixture,evidence_id:exported.evidence_id}});
  assert.equal((await call("validate_deck",deck)).complete,true);
  console.log(JSON.stringify({tools:tools.length,calls,ms:Date.now()-start,
    renderer:exported.renderer,delta:exported.pixel_deltas,comparison:exported.images[0]}));
} finally {
  await client.close();
}
