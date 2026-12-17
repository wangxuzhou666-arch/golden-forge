"""Emit a self contained HTML annotation tool.

One file, no server, no dependencies. Open it in a browser, click through the
examples, hit Export, paste the JSON back into your pipeline.

Everything here exists because handing an annotator a markdown table to fill in
does not survive contact with a real week of work.
"""

import html
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence

from goldenforge.rubric import Rubric


@dataclass
class Example:
    """One thing a human has to judge.

    `context_rows` renders as a table above the output. Use it for the
    structured input the model was working from, so the annotator can check
    the output against it without opening another window.
    """

    id: str
    output: str
    prompt: str = ""
    bucket: str = ""
    context_rows: List[Dict[str, object]] = field(default_factory=list)
    note: str = ""

    def to_payload(self) -> dict:
        return {
            "id": self.id,
            "bucket": self.bucket,
            "prompt": self.prompt,
            "output": self.output,
            "context_rows": self.context_rows,
            "note": self.note,
        }


def _order_key(bucket_order: Sequence[str]):
    rank = {b: i for i, b in enumerate(bucket_order)}
    fallback = len(rank)

    def key(ex: Example):
        return (rank.get(ex.bucket, fallback), str(ex.id))

    return key


def build_label_tool(
    examples: Sequence[Example],
    rubric: Rubric,
    out_path,
    title: Optional[str] = None,
    bucket_order: Sequence[str] = (),
    storage_key: Optional[str] = None,
) -> Path:
    """Write the annotation tool and return its path.

    Hard failure buckets are dropped: they are binary, not scored.

    `bucket_order` controls what an annotator sees first. Put your clearest
    positive and negative cases at the front and live production samples at the
    back. An annotator who calibrates on ambiguous cases produces a ruler whose
    length changes halfway through the set.
    """
    kept = [e for e in examples if not rubric.is_hard_failure(e.bucket)]
    dropped = len(examples) - len(kept)
    if bucket_order:
        kept = sorted(kept, key=_order_key(bucket_order))

    payload = {
        "title": title or f"{rubric.name} annotation",
        "rubric": rubric.to_payload(),
        "examples": [e.to_payload() for e in kept],
        "dropped_hard_failures": dropped,
        "storage_key": storage_key or f"goldenforge:{rubric.name}:{rubric.version}",
    }

    # The payload is inlined into a <script> element. Writing every "<" as a
    # unicode escape keeps a model output that contains "</script>" from ending
    # that element early. JavaScript decodes the escape, so no text changes.
    payload_js = json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    doc = _TEMPLATE.replace("__PAYLOAD__", payload_js)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(doc, encoding="utf-8")
    return out


_TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>golden-forge annotation</title>
<style>
:root{
  --bg:#f4f6f7; --card:#fff; --sunk:#eef1f3; --fg:#16211f; --mut:#667572;
  --line:#d8e0dd; --acc:#0d6152; --ok:#1c7a58; --warn:#8a6112;
}
@media (prefers-color-scheme:dark){:root{
  --bg:#0e1615; --card:#16211f; --sunk:#1c2926; --fg:#e6ece9; --mut:#8a9995;
  --line:#2b3a36; --acc:#5fd0ba; --ok:#57c294; --warn:#d3a24e;
}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);
  font:15px/1.6 -apple-system,BlinkMacSystemFont,"Segoe UI",system-ui,sans-serif}
header{position:sticky;top:0;z-index:9;background:var(--card);
  border-bottom:1px solid var(--line);padding:11px 22px;
  display:flex;align-items:center;gap:18px;flex-wrap:wrap}
header h1{font-size:15px;margin:0;font-weight:650;letter-spacing:-.01em}
header .v{color:var(--mut);font-weight:400;font-size:13px}
.prog{font-size:13px;color:var(--mut);font-variant-numeric:tabular-nums}
.prog b{color:var(--ok);font-size:15px}
.spacer{flex:1}
.btn{background:var(--acc);color:var(--card);border:0;border-radius:6px;
  padding:7px 15px;font-size:13px;font-weight:650;cursor:pointer;font-family:inherit}
.btn.ghost{background:transparent;color:var(--acc);border:1px solid var(--acc)}
.btn:focus-visible{outline:2px solid var(--acc);outline-offset:2px}
.wrap{max-width:900px;margin:0 auto;padding:22px}
details.rubric{background:var(--sunk);border:1px solid var(--line);
  border-radius:9px;padding:13px 16px;margin-bottom:22px;font-size:13px}
details.rubric summary{cursor:pointer;font-weight:650;font-size:14px}
.dim{margin-top:12px}
.dim b{color:var(--acc)}
.dim .hint{color:var(--mut);font-size:12.5px;margin:2px 0 4px}
.dim .lv{color:var(--mut);display:block;padding-left:14px;font-size:12.5px}
.dim .lv i{font-style:normal;color:var(--fg);font-weight:650}
.card{background:var(--card);border:1px solid var(--line);border-radius:11px;
  padding:19px;margin-bottom:20px}
.card.done{border-color:var(--ok)}
.meta{display:flex;align-items:center;gap:9px;flex-wrap:wrap;margin-bottom:9px}
.idx{font-size:12px;color:var(--mut);font-weight:700;font-variant-numeric:tabular-nums}
.badge{font-size:11px;padding:2px 8px;border-radius:20px;background:var(--sunk);
  color:var(--mut);border:1px solid var(--line)}
.prompt{font-size:13.5px;color:var(--mut);margin:0 0 11px}
table.ctx{width:100%;border-collapse:collapse;font-size:12px;margin-bottom:12px;display:block;overflow-x:auto}
table.ctx th,table.ctx td{border:1px solid var(--line);padding:4px 8px;text-align:left;white-space:nowrap}
table.ctx th{background:var(--sunk);color:var(--mut);font-weight:650}
.output{background:var(--sunk);border:1px solid var(--line);border-radius:8px;
  padding:14px 16px;margin-bottom:14px;overflow-x:auto}
.output h3{font-size:15px;margin:.2em 0 .4em}
.output h4{font-size:13.5px;margin:.9em 0 .3em;color:var(--acc)}
.output ul{margin:.2em 0;padding-left:1.3em}
.output p{margin:.4em 0}
.output hr{border:0;border-top:1px solid var(--line);margin:.8em 0}
.score{display:grid;gap:10px}
.srow{display:flex;align-items:flex-start;gap:12px;flex-wrap:wrap}
.slabel{min-width:170px;font-size:13px;font-weight:650}
.slabel .h{display:block;font-weight:400;color:var(--mut);font-size:11.5px;
  line-height:1.35;margin-top:2px}
.opts{display:flex;gap:5px}
.opts label{cursor:pointer}
.opts input{position:absolute;opacity:0;width:0;height:0}
.opts .pill{display:inline-block;min-width:32px;text-align:center;padding:4px 9px;
  border:1px solid var(--line);border-radius:6px;font-size:13px;color:var(--mut);
  background:var(--card);font-variant-numeric:tabular-nums}
.opts input:checked+.pill{background:var(--acc);color:var(--card);
  border-color:var(--acc);font-weight:700}
.opts input:focus-visible+.pill{outline:2px solid var(--acc);outline-offset:2px}
.opts .pill:hover{border-color:var(--acc)}
.notes{width:100%;margin-top:9px;background:var(--card);color:var(--fg);
  border:1px solid var(--line);border-radius:6px;padding:7px 10px;
  font:13px inherit;resize:vertical;min-height:34px}
#exportbox{display:none;margin-top:14px}
#exportbox textarea{width:100%;min-height:170px;background:var(--sunk);color:var(--fg);
  border:1px solid var(--line);border-radius:8px;padding:11px;
  font:12px ui-monospace,SFMono-Regular,Menlo,monospace}
.foot{color:var(--mut);font-size:12px;margin:32px 0 60px;text-align:center}
@media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style></head><body>
<header>
  <h1 id="ttl">annotation</h1>
  <span class="v" id="ver"></span>
  <span class="spacer"></span>
  <span class="prog"><b id="ndone">0</b> / <span id="ntot">0</span> scored</span>
  <button class="btn ghost" id="btn-reset">Reset</button>
  <button class="btn" id="btn-export">Export JSON</button>
</header>
<div class="wrap">
  <details class="rubric" id="rubric"></details>
  <div id="cards"></div>
  <div id="exportbox">
    <textarea id="exporttext" readonly></textarea>
    <p style="font-size:12px;color:var(--mut);margin:6px 0 0">
      Copy this back into your pipeline. Nothing was uploaded.</p>
  </div>
  <p class="foot" id="foot"></p>
</div>
<script>
const P = __PAYLOAD__;
const KEY = P.storage_key;
let state = {};

function load(){
  try { state = JSON.parse(localStorage.getItem(KEY) || "{}"); }
  catch(e){ state = {}; }
}
function save(){
  try { localStorage.setItem(KEY, JSON.stringify(state)); } catch(e){}
}
function esc(s){
  // Attributes below are single quoted, so "'" has to be escaped as well.
  return String(s == null ? "" : s).replace(/[&<>"']/g,
    c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}
// Deliberately minimal. Enough to make model output readable, no library.
function md(src){
  const lines = String(src == null ? "" : src).split("\n");
  let out = "", inList = false;
  const inline = t => esc(t)
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/`(.+?)`/g, "<code>$1</code>");
  for (const raw of lines){
    const t = raw.trim();
    if (/^[-*]\s+/.test(t)){
      if (!inList){ out += "<ul>"; inList = true; }
      out += "<li>" + inline(t.replace(/^[-*]\s+/, "")) + "</li>";
      continue;
    }
    if (inList){ out += "</ul>"; inList = false; }
    if (!t){ continue; }
    if (/^###\s+/.test(t)) out += "<h4>" + inline(t.slice(4)) + "</h4>";
    else if (/^##\s+/.test(t)) out += "<h3>" + inline(t.slice(3)) + "</h3>";
    else if (/^---+$/.test(t)) out += "<hr>";
    else out += "<p>" + inline(t) + "</p>";
  }
  if (inList) out += "</ul>";
  return out;
}
function ctxTable(rows){
  if (!rows || !rows.length) return "";
  const cols = Object.keys(rows[0]);
  const head = cols.map(c => "<th>" + esc(c) + "</th>").join("");
  const body = rows.map(r =>
    "<tr>" + cols.map(c => "<td>" + esc(r[c]) + "</td>").join("") + "</tr>").join("");
  return "<table class='ctx'><thead><tr>" + head + "</tr></thead><tbody>"
    + body + "</tbody></table>";
}
function renderRubric(){
  const r = P.rubric;
  document.getElementById("ttl").textContent = P.title;
  document.getElementById("ver").textContent = r.version;
  let h = "<summary>Rubric &mdash; " + esc(r.name) + " " + esc(r.version) + "</summary>";
  if (r.notes) h += "<p style='color:var(--mut);margin:9px 0 0'>" + esc(r.notes) + "</p>";
  for (const d of r.dimensions){
    h += "<div class='dim'><b>" + esc(d.label) + "</b>";
    if (d.hint) h += "<div class='hint'>" + esc(d.hint) + "</div>";
    for (const [lv, txt] of Object.entries(d.levels)){
      h += "<span class='lv'><i>" + esc(lv) + "</i> &nbsp;" + esc(txt) + "</span>";
    }
    h += "</div>";
  }
  document.getElementById("rubric").innerHTML = h;
}
function isDone(id){
  const s = state[id];
  if (!s) return false;
  return P.rubric.dimensions.every(d => s[d.key] != null);
}
function refreshProgress(){
  const n = P.examples.filter(e => isDone(e.id)).length;
  document.getElementById("ndone").textContent = n;
  document.getElementById("ntot").textContent = P.examples.length;
  for (const e of P.examples){
    // getElementById takes the raw id. CSS.escape is for selectors and turns
    // an id that starts with a digit into one that never matches.
    const el = document.getElementById("card-" + e.id);
    if (el) el.classList.toggle("done", isDone(e.id));
  }
}
function renderCards(){
  const host = document.getElementById("cards");
  host.innerHTML = P.examples.map((e, i) => {
    const s = state[e.id] || {};
    const dims = P.rubric.dimensions.map(d => {
      const opts = Object.keys(d.levels).map(lv => {
        const on = String(s[d.key]) === String(lv) ? " checked" : "";
        return "<label><input type='radio' name='" + esc(e.id) + "::" + esc(d.key)
          + "' value='" + esc(lv) + "'" + on + "><span class='pill'>"
          + esc(lv) + "</span></label>";
      }).join("");
      return "<div class='srow'><div class='slabel'>" + esc(d.label)
        + (d.hint ? "<span class='h'>" + esc(d.hint) + "</span>" : "")
        + "</div><div class='opts'>" + opts + "</div></div>";
    }).join("");
    return "<div class='card' id='card-" + esc(e.id) + "'>"
      + "<div class='meta'><span class='idx'>" + (i + 1) + " / " + P.examples.length
      + "</span>" + (e.bucket ? "<span class='badge'>" + esc(e.bucket) + "</span>" : "")
      + "<span class='badge'>" + esc(e.id) + "</span></div>"
      + (e.prompt ? "<p class='prompt'>" + esc(e.prompt) + "</p>" : "")
      + ctxTable(e.context_rows)
      + "<div class='output'>" + md(e.output) + "</div>"
      + "<div class='score'>" + dims + "</div>"
      + "<textarea class='notes' data-id='" + esc(e.id)
      + "' placeholder='Why this score, or what made it ambiguous'>"
      + esc(s.notes || "") + "</textarea></div>";
  }).join("");

  host.addEventListener("change", ev => {
    const t = ev.target;
    if (t.type !== "radio") return;
    // Split on the last "::" so an example id like "suite::17" stays whole.
    const cut = t.name.lastIndexOf("::");
    const id = t.name.slice(0, cut), key = t.name.slice(cut + 2);
    (state[id] = state[id] || {})[key] = Number(t.value);
    save(); refreshProgress();
  });
  host.addEventListener("input", ev => {
    const t = ev.target;
    if (!t.classList.contains("notes")) return;
    const id = t.dataset.id;
    (state[id] = state[id] || {}).notes = t.value;
    save();
  });
}
document.getElementById("btn-export").addEventListener("click", () => {
  const rows = P.examples.map(e => Object.assign(
    { id: e.id, bucket: e.bucket, complete: isDone(e.id) }, state[e.id] || {}));
  const blob = {
    rubric: P.rubric.name, rubric_version: P.rubric.version,
    labeled_at: new Date().toISOString(),
    complete: rows.filter(r => r.complete).length, total: rows.length,
    labels: rows
  };
  const box = document.getElementById("exportbox");
  document.getElementById("exporttext").value = JSON.stringify(blob, null, 2);
  box.style.display = "block";
  document.getElementById("exporttext").select();
});
document.getElementById("btn-reset").addEventListener("click", () => {
  if (!confirm("Clear all scores on this machine?")) return;
  state = {}; save(); renderCards(); refreshProgress();
});
document.getElementById("foot").textContent =
  P.dropped_hard_failures
    ? P.dropped_hard_failures + " hard failure cases were filtered out before annotation."
    : "Scores autosave to this browser. Nothing is uploaded.";

load(); renderRubric(); renderCards(); refreshProgress();
</script>
</body></html>
"""
