"""Tests for generate.py using only the standard library."""
import contextlib
import io
import json
import pathlib
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import generate  # noqa: E402


def base_config():
    return {
        "title": "测试课件",
        "subtitle": "拖动滑杆看变化",
        "variables": [
            {"id": "a", "label": "量 A", "min": 0, "max": 10, "step": 1, "unit": "cm", "value": 5},
            {"id": "b", "label": "量 B", "min": 1, "max": 4, "step": 0.5, "unit": "kg", "value": 2},
        ],
        "formula": {"double": "a * 2", "total": "double + b"},
        "readout": "A = {a:0}，双倍 = {double:1}，合计 = {total:2}",
        "question": "A 加倍，双倍会怎么变？",
        "answer": "也会加倍。",
    }


class GenerateTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = pathlib.Path(tmp.name)

    def write_config(self, cfg, name="config.json"):
        path = self.tmp / name
        text = cfg if isinstance(cfg, str) else json.dumps(cfg, ensure_ascii=False)
        path.write_text(text, encoding="utf-8")
        return path

    def run_cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            code = generate.main([str(arg) for arg in args])
        return code, stdout.getvalue(), stderr.getvalue()

    def generate_ok(self, cfg):
        config_path = cfg if isinstance(cfg, pathlib.Path) else self.write_config(cfg)
        output = self.tmp / "out.html"
        code, stdout, stderr = self.run_cli(config_path, "-o", output)
        self.assertEqual(code, 0, stderr)
        self.assertTrue(output.is_file())
        return output.read_text(encoding="utf-8"), stdout

    def assert_generate_fails(self, cfg, *fragments):
        output = self.tmp / "bad.html"
        code, stdout, stderr = self.run_cli(self.write_config(cfg), "-o", output)
        self.assertEqual(code, 1, f"expected failure, stdout={stdout!r}")
        self.assertEqual(stdout, "", "失败时不应打印成功信息")
        self.assertFalse(output.exists(), "失败时不应写出 HTML 文件")
        self.assertIn("错误", stderr)
        for fragment in fragments:
            self.assertIn(fragment, stderr)
        return stderr


class NormalGenerationTest(GenerateTestCase):
    def test_writes_title_subtitle_question_and_answer(self):
        html, _ = self.generate_ok(base_config())
        self.assertIn("<title>测试课件</title>", html)
        self.assertIn("<h1>测试课件</h1>", html)
        self.assertIn("拖动滑杆看变化", html)
        self.assertIn("A 加倍，双倍会怎么变？", html)
        self.assertIn("也会加倍。", html)

    def test_embeds_sliders_with_min_max_step(self):
        html, _ = self.generate_ok(base_config())
        self.assertIn("const VARS = ", html)
        self.assertIn('"id": "a"', html)
        self.assertIn('"label": "量 A"', html)
        self.assertIn('"min": 0', html)
        self.assertIn('"max": 10', html)
        self.assertIn('"step": 0.5', html)
        self.assertIn('"unit": "cm"', html)
        self.assertIn('type="range"', html)
        self.assertIn('min="${v.min}"', html)
        self.assertIn('max="${v.max}"', html)
        self.assertIn('step="${v.step||1}"', html)

    def test_slider_step_defaults_to_one_when_omitted(self):
        cfg = base_config()
        del cfg["variables"][0]["step"]
        html, _ = self.generate_ok(cfg)
        self.assertIn("step=\"${v.step||1}\"", html)
        self.assertNotIn('"step": 1', html)

    def test_embeds_formula_and_readout(self):
        html, _ = self.generate_ok(base_config())
        self.assertIn("const FORMULA = ", html)
        self.assertIn('"double": "a * 2"', html)
        self.assertIn('"total": "double + b"', html)
        self.assertIn("const READOUT = ", html)
        self.assertIn("{a:0}", html)
        self.assertIn("{double:1}", html)
        self.assertIn("toFixed", html)

    def test_answer_is_folded_behind_button(self):
        html, _ = self.generate_ok(base_config())
        self.assertIn(".ans{display:none", html)
        self.assertIn('id="ans"', html)
        self.assertIn("看答案", html)
        self.assertIn('<div class="ans" id="ans">也会加倍。</div>', html)

    def test_stdout_reports_output_path_and_size(self):
        html, stdout = self.generate_ok(base_config())
        self.assertIn("wrote", stdout)
        self.assertIn(f"({len(html)} bytes)", stdout)

    def test_generate_returns_same_html_it_writes(self):
        cfg_path = self.write_config(base_config())
        output = self.tmp / "direct.html"
        html = generate.generate(cfg_path, output)
        self.assertEqual(output.read_text(encoding="utf-8"), html)

    def test_committed_example_html_matches_generator(self):
        for json_path in sorted((ROOT / "examples").glob("*.json")):
            with self.subTest(example=json_path.name):
                expected = json_path.with_suffix(".html").read_text(encoding="utf-8")
                html, _ = self.generate_ok(json_path)
                self.assertEqual(html, expected)


class MissingRequiredFieldTest(GenerateTestCase):
    def test_each_required_key_reports_its_name(self):
        for key in ("title", "variables", "formula", "readout"):
            with self.subTest(missing=key):
                cfg = base_config()
                del cfg[key]
                self.assert_generate_fails(cfg, "缺少必填字段", key)

    def test_empty_variables_list(self):
        cfg = base_config()
        cfg["variables"] = []
        self.assert_generate_fails(cfg, "variables", "非空数组")

    def test_empty_formula_object(self):
        cfg = base_config()
        cfg["formula"] = {}
        self.assert_generate_fails(cfg, "formula", "非空对象")

    def test_empty_formula_expression(self):
        cfg = base_config()
        cfg["formula"] = {"double": "   "}
        self.assert_generate_fails(cfg, "double", "表达式为空")

    def test_empty_readout(self):
        cfg = base_config()
        cfg["readout"] = "  "
        self.assert_generate_fails(cfg, "readout", "非空字符串")

    def test_blank_title(self):
        cfg = base_config()
        cfg["title"] = "   "
        self.assert_generate_fails(cfg, "title")

    def test_top_level_must_be_object(self):
        self.assert_generate_fails([1, 2, 3], "顶层必须是一个 JSON 对象")


class SliderValidationTest(GenerateTestCase):
    def test_min_must_be_less_than_max(self):
        cfg = base_config()
        cfg["variables"][0]["min"] = 10
        cfg["variables"][0]["max"] = 10
        self.assert_generate_fails(cfg, "min", "max", "第 1 个滑杆")

    def test_value_must_be_within_range(self):
        cfg = base_config()
        cfg["variables"][0]["value"] = 99
        self.assert_generate_fails(cfg, "超出 min/max 范围")

    def test_step_must_be_positive(self):
        for step in (0, -2):
            with self.subTest(step=step):
                cfg = base_config()
                cfg["variables"][0]["step"] = step
                self.assert_generate_fails(cfg, "step", "必须大于 0")

    def test_numeric_fields_reject_strings(self):
        for field in ("min", "max", "value", "step"):
            with self.subTest(field=field):
                cfg = base_config()
                cfg["variables"][0][field] = "10"
                self.assert_generate_fails(cfg, field, "必须是数字")

    def test_numeric_fields_reject_booleans(self):
        cfg = base_config()
        cfg["variables"][0]["min"] = True
        self.assert_generate_fails(cfg, "min", "必须是数字")

    def test_each_variable_field_is_required(self):
        for field in ("id", "label", "min", "max", "value"):
            with self.subTest(field=field):
                cfg = base_config()
                del cfg["variables"][1][field]
                self.assert_generate_fails(cfg, "第 2 个滑杆", "缺少字段", field)

    def test_duplicate_variable_ids(self):
        cfg = base_config()
        cfg["variables"][1]["id"] = "a"
        self.assert_generate_fails(cfg, "重复", "唯一")

    def test_invalid_variable_id(self):
        cfg = base_config()
        cfg["variables"][0]["id"] = "2a"
        self.assert_generate_fails(cfg, "合法标识符")

    def test_formula_name_must_not_clash_with_variable(self):
        cfg = base_config()
        cfg["formula"] = {"a": "a * 2"}
        self.assert_generate_fails(cfg, "重名")

    def test_formula_must_be_defined_before_use(self):
        cfg = base_config()
        cfg["formula"] = {"total": "double + b", "double": "a * 2"}
        self.assert_generate_fails(cfg, "total", "double", "后面")

    def test_readout_must_reference_known_names(self):
        cfg = base_config()
        cfg["readout"] = "A = {aa:0}"
        self.assert_generate_fails(cfg, "不存在的量", "aa")


class BadInputTest(GenerateTestCase):
    def test_missing_config_file(self):
        output = self.tmp / "out.html"
        code, stdout, stderr = self.run_cli(self.tmp / "nope.json", "-o", output)
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertFalse(output.exists())
        self.assertIn("找不到配置文件", stderr)

    def test_invalid_json(self):
        path = self.write_config('{"title": "x",}')
        output = self.tmp / "out.html"
        code, stdout, stderr = self.run_cli(path, "-o", output)
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertFalse(output.exists())
        self.assertIn("JSON 格式有误", stderr)
        self.assertIn("行", stderr)

    def test_config_path_is_directory(self):
        directory = self.tmp / "confdir"
        directory.mkdir()
        output = self.tmp / "out.html"
        code, _, stderr = self.run_cli(directory, "-o", output)
        self.assertEqual(code, 1)
        self.assertIn("不是文件", stderr)

    def test_unwritable_output_reports_clear_error(self):
        output = self.tmp / "missing-dir" / "out.html"
        code, stdout, stderr = self.run_cli(self.write_config(base_config()), "-o", output)
        self.assertEqual(code, 1)
        self.assertEqual(stdout, "")
        self.assertIn("无法写入输出文件", stderr)


if __name__ == "__main__":
    unittest.main()
