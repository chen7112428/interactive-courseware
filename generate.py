#!/usr/bin/env python3
"""Generate a zero-dependency interactive courseware HTML from a JSON config.

Usage: python3 generate.py config.json -o output.html
"""
import argparse
import json
import pathlib
import re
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

REQUIRED_KEYS = ("title", "variables", "formula", "readout")
OPTIONAL_TEXT_KEYS = ("subtitle", "question", "answer")
VARIABLE_REQUIRED_KEYS = ("id", "label", "min", "max", "value")

_IDENTIFIER = re.compile(r"^[A-Za-z_$][A-Za-z0-9_$]*$")
_TOKEN = re.compile(r"[A-Za-z_$][A-Za-z0-9_$]*")
_PLACEHOLDER = re.compile(r"\{(\w+)(?::(\d+))?\}")


class ConfigError(ValueError):
    """A config problem reported to the user as a message, not a traceback."""


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def load_config(config_path) -> dict:
    path = pathlib.Path(config_path)
    if not path.exists():
        raise ConfigError(f"找不到配置文件：{config_path}（请检查路径是否写对）") from None
    if not path.is_file():
        raise ConfigError(f"配置路径不是文件：{config_path}") from None
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ConfigError(f"配置文件不是 UTF-8 编码：{config_path}") from None
    except OSError as exc:
        raise ConfigError(f"无法读取配置文件 {config_path}：{exc.strerror or exc}") from None
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ConfigError(
            f"JSON 格式有误：{exc.msg}（第 {exc.lineno} 行第 {exc.colno} 列）"
        ) from None


def _validate_variable(var, index: int, seen_ids: set) -> None:
    where = f"第 {index + 1} 个滑杆"
    if not isinstance(var, dict):
        raise ConfigError(f"{where}必须是一个对象（{{...}}）")
    missing = [key for key in VARIABLE_REQUIRED_KEYS if key not in var]
    if missing:
        raise ConfigError(f"{where}缺少字段：{'、'.join(missing)}")

    var_id = var["id"]
    if not isinstance(var_id, str) or not _IDENTIFIER.match(var_id):
        raise ConfigError(
            f"{where}的 id 必须是合法标识符（字母、数字、下划线，且不能以数字开头），当前为 {var_id!r}"
        )
    if var_id in seen_ids:
        raise ConfigError(f"{where}的 id {var_id!r} 重复，每个滑杆的 id 必须唯一")
    seen_ids.add(var_id)

    if not isinstance(var["label"], str) or not var["label"].strip():
        raise ConfigError(f"{where}（{var_id}）的 label 必须是非空字符串")

    for key in ("min", "max", "value", "step"):
        if key in var and not _is_number(var[key]):
            raise ConfigError(f"{where}（{var_id}）的 {key} 必须是数字，当前为 {var[key]!r}")

    low, high, value = var["min"], var["max"], var["value"]
    if low >= high:
        raise ConfigError(f"{where}（{var_id}）的 min 必须小于 max，当前 min={low}、max={high}")
    if not low <= value <= high:
        raise ConfigError(
            f"{where}（{var_id}）的初始值 value={value} 超出 min/max 范围 [{low}, {high}]"
        )
    if "step" in var and var["step"] <= 0:
        raise ConfigError(f"{where}（{var_id}）的 step 必须大于 0，当前 step={var['step']}")


def _validate_formula(formula, variable_ids: set) -> set:
    if not isinstance(formula, dict) or not formula:
        raise ConfigError('字段 formula 必须是非空对象，至少写一条计算公式，例如 {"I": "U / R"}')

    formula_names = set()
    for name in formula:
        if not isinstance(name, str) or not _IDENTIFIER.match(name):
            raise ConfigError(
                f"公式名 {name!r} 不是合法标识符（只能用字母、数字、下划线，且不能以数字开头）"
            )
        if name in variable_ids:
            raise ConfigError(f"公式名 {name!r} 和滑杆 id 重名，请换一个名字")
        formula_names.add(name)

    available = set(variable_ids)
    for name, expr in formula.items():
        if not isinstance(expr, str) or not expr.strip():
            raise ConfigError(f"公式 {name!r} 的表达式为空，请填写 JavaScript 算式")
        for ref in _TOKEN.findall(expr):
            if ref in formula_names and ref not in available:
                raise ConfigError(
                    f"公式 {name!r} 用到了 {ref!r}，但 {ref!r} 排在它后面才计算；"
                    f"请把 {ref!r} 挪到 {name!r} 前面"
                )
        available.add(name)
    return formula_names


def _validate_readout(readout: str, known_names: set) -> None:
    if not isinstance(readout, str) or not readout.strip():
        raise ConfigError("字段 readout 必须是非空字符串，用 {变量:小数位} 显示读数")
    for name, _digits in _PLACEHOLDER.findall(readout):
        if name not in known_names:
            raise ConfigError(
                f"读数区引用了不存在的量 {name!r}，请检查是否拼错，"
                f"可用的量有：{'、'.join(sorted(known_names))}"
            )


def validate_config(cfg) -> None:
    if not isinstance(cfg, dict):
        raise ConfigError("配置文件顶层必须是一个 JSON 对象，例如 {...}")
    missing = [key for key in REQUIRED_KEYS if key not in cfg]
    if missing:
        raise ConfigError(f"配置缺少必填字段：{'、'.join(missing)}")

    title = cfg["title"]
    if not isinstance(title, str) or not title.strip():
        raise ConfigError("字段 title 必须是非空字符串")

    variables = cfg["variables"]
    if not isinstance(variables, list) or not variables:
        raise ConfigError("字段 variables 必须是非空数组，至少放一个滑杆")

    variable_ids = set()
    for index, var in enumerate(variables):
        _validate_variable(var, index, variable_ids)

    formula_names = _validate_formula(cfg["formula"], variable_ids)
    _validate_readout(cfg["readout"], variable_ids | formula_names)

    for key in OPTIONAL_TEXT_KEYS:
        if key in cfg and not isinstance(cfg[key], str):
            raise ConfigError(f"字段 {key} 必须是字符串")


def render_html(cfg: dict) -> str:
    return TEMPLATE.format(
        title=cfg["title"],
        subtitle=cfg.get("subtitle", ""),
        question=cfg.get("question", ""),
        answer=cfg.get("answer", ""),
        vars_json=json.dumps(cfg["variables"], ensure_ascii=False),
        formula_json=json.dumps(cfg["formula"], ensure_ascii=False),
        readout_json=json.dumps(cfg["readout"], ensure_ascii=False),
    )


def generate(config_path, output_path) -> str:
    cfg = load_config(config_path)
    validate_config(cfg)
    html = render_html(cfg)
    try:
        pathlib.Path(output_path).write_text(html, encoding="utf-8")
    except OSError as exc:
        raise ConfigError(f"无法写入输出文件 {output_path}：{exc.strerror or exc}") from None
    return html


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("config", help="JSON config path")
    ap.add_argument("-o", "--output", required=True, help="output HTML path")
    args = ap.parse_args(argv)

    try:
        html = generate(args.config, args.output)
    except ConfigError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    print(f"wrote {args.output} ({len(html)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
