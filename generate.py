#!/usr/bin/env python3
"""Generate a zero-dependency interactive courseware HTML from a JSON config.

Usage: python3 generate.py config.json -o output.html
"""
import argparse
import json
import pathlib
import sys

TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<style>
body{{font-family:"PingFang SC","Microsoft YaHei",sans-serif;background:#f4f7fb;color:#1c2b3a;margin:0;padding:20px}}
.wrap{{max-width:880px;margin:auto}}
h1{{font-size:26px;margin:4px 0}}.sub{{color:#5a6b7c;margin-bottom:16px}}
.card{{background:#fff;border-radius:14px;padding:18px;box-shadow:0 2px 10px rgba(20,50,90,.08);margin-bottom:16px}}
.ctl{{display:grid;grid-template-columns:1fr 1fr;gap:14px 28px}}
label{{font-size:14px;display:block;margin-bottom:6px}}
input[type=range]{{width:100%}}
.val{{font-weight:700;color:#1763d6}}
.read{{font-size:17px;line-height:1.9}}
button{{background:#1763d6;color:#fff;border:0;border-radius:8px;padding:8px 16px;font-size:14px;cursor:pointer}}
.ans{{display:none;margin-top:10px;background:#eef5ff;border-radius:8px;padding:10px 14px}}
@media(max-width:640px){{.ctl{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>{title}</h1>
<div class="sub">{subtitle}</div>
<div class="card"><div class="ctl" id="controls"></div></div>
<div class="card"><div class="read" id="readout"></div></div>
<div class="card"><b>想一想</b><p>{question}</p>
<button onclick="document.getElementById('ans').style.display='block'">看答案</button>
<div class="ans" id="ans">{answer}</div></div>
</div>
<script>
const VARS = {vars_json};
const FORMULA = {formula_json};
const READOUT = {readout_json};
const state = {{}};
const ctl = document.getElementById('controls');
for (const v of VARS) {{
  state[v.id] = v.value;
  const d = document.createElement('div');
  d.innerHTML = `<label>${{v.label}}：<span class="val" id="val-${{v.id}}"></span> ${{v.unit||''}}</label>` +
    `<input type="range" id="in-${{v.id}}" min="${{v.min}}" max="${{v.max}}" step="${{v.step||1}}" value="${{v.value}}">`;
  ctl.appendChild(d);
  d.querySelector('input').addEventListener('input', e => {{ state[v.id] = parseFloat(e.target.value); render(); }});
}}
function render() {{
  for (const v of VARS) document.getElementById('val-' + v.id).textContent = state[v.id];
  const env = Object.assign({{}}, state);
  const derived = {{}};
  for (const [k, expr] of Object.entries(FORMULA)) {{
    derived[k] = Function(...Object.keys(env), 'return (' + expr + ')')(...Object.values(env));
    env[k] = derived[k];
  }}
  document.getElementById('readout').innerHTML = READOUT.replace(/\\{{(\\w+)(?::(\\d+))?\\}}/g,
    (m, k, digits) => {{
      const val = env[k];
      return typeof val === 'number' ? val.toFixed(digits ? parseInt(digits) : 2) : String(val);
    }});
}}
render();
</script></body></html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config", help="JSON config path")
    ap.add_argument("-o", "--output", required=True, help="output HTML path")
    args = ap.parse_args()

    cfg = json.loads(pathlib.Path(args.config).read_text(encoding="utf-8"))
    for key in ("title", "variables", "formula", "readout"):
        if key not in cfg:
            print(f"config missing required key: {key}", file=sys.stderr)
            return 1

    html = TEMPLATE.format(
        title=cfg["title"],
        subtitle=cfg.get("subtitle", ""),
        question=cfg.get("question", ""),
        answer=cfg.get("answer", ""),
        vars_json=json.dumps(cfg["variables"], ensure_ascii=False),
        formula_json=json.dumps(cfg["formula"], ensure_ascii=False),
        readout_json=json.dumps(cfg["readout"], ensure_ascii=False),
    )
    pathlib.Path(args.output).write_text(html, encoding="utf-8")
    print(f"wrote {args.output} ({len(html)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
