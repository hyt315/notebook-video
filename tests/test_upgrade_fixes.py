#!/usr/bin/env python3
"""针对排版修复、复合单位校验、发布 AI 声明与门禁净值收口的单元测试。"""
from __future__ import annotations

import importlib.util
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
TPL = ROOT / "assets" / "lecture-template"
sys.path.insert(0, str(SCRIPTS))


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader
    spec.loader.exec_module(mod)
    return mod


layout = load("layout_upgrade", SCRIPTS / "story_layout.py")
cs = load("cs_upgrade", SCRIPTS / "compose-story.py")
vt = load("vt_upgrade", SCRIPTS / "validate-treatment.py")
vc = load("vc_upgrade", SCRIPTS / "validate-composition.py")
vf = load("vf_upgrade", SCRIPTS / "validate-facts.py")
C = json.loads((TPL / "src" / "contract.json").read_text(encoding="utf-8"))


class P:
    def __init__(self):
        self.errors, self.fixes, self.hints = [], [], []

    def err(self, m): self.errors.append(m)
    def fix(self, m): self.fixes.append(m)
    def hint(self, m): self.hints.append(m)


def _run_publish_notes(project: Path) -> str:
    """从 scripts/notebook-video.mjs 抽取真实的 collectUsedAiImages / writePublishNotes 并执行。"""
    src = (SCRIPTS / "notebook-video.mjs").read_text(encoding="utf-8")
    start = src.index("const readJson = ")
    end = src.index("// ----------------------------------------------------------------------\n// CLI：参数解析与命令分发")
    snippet = (
        "const fs = require('fs');\n"
        "const path = require('path');\n"
        + src[start:end]
        + f"\nwritePublishNotes({json.dumps(str(project))});\n"
    )
    r = subprocess.run(["node", "-e", snippet], capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stdout + r.stderr
    return (project / "renders" / "publish.md").read_text(encoding="utf-8")


class LayoutGeometryFixes(unittest.TestCase):
    def test_lay_code_head_prevents_title_overlap_at_68px(self):
        p = P()
        els = layout.lay_code(
            p,
            "S2",
            {"title": "app.py", "lang": "python", "code": "def load(user_id):\n    return db.query(user_id)"},
            None,
        )
        codebox = next(e for e in els if e["kind"] == "codebox")
        first_line = next(e for e in els if e["id"] == "L1")
        size = codebox["size"]
        title_px = min(size, int(C["CODE_TITLE_MAX_PX"]))
        expected_head = max(90, int(22 + title_px * 1.2 + 10))
        self.assertGreaterEqual(first_line["y"] - codebox["y"], expected_head)
        self.assertEqual(codebox["h"], round(expected_head + 2 * size * 1.55 + 30, 1))

    def test_lay_bars_clears_title_and_foot_with_unit(self):
        for story_rel, shot_idx in (
            ("examples/recipes/jie-component.story.json", 1),
            ("examples/code-change-cache.story.json", 1),
        ):
            story = json.loads((ROOT / story_rel).read_text(encoding="utf-8"))
            all_shots = [sh for ch in story["chapters"] for sh in ch["shots"]]
            sh = all_shots[shot_idx]
            p = P()
            els = layout.lay_bars(p, f"S{shot_idx + 1}", sh["content"], "a")
            self.assertFalse(p.errors, p.errors)
            title = next(e for e in els if e["id"] == "title")
            bars = [e for e in els if e["kind"] == "bar"]
            band_bottom = layout.BAND["y"] + layout.BAND["h"]
            for b in bars:
                self.assertGreaterEqual(b["y"], title["y"] + title["h"], (story_rel, b, title))
                self.assertGreaterEqual(b["foot"], round(b["size"] * 1.35))
                self.assertLessEqual(b["y"] + b["h"], band_bottom + 0.5)

    def test_lay_quiz_fits_band_and_shrinks_timer_font(self):
        p = P()
        els = layout.lay_quiz(
            p,
            "S4",
            {
                "question": "这是一道占满两行高度的测试题干，用来验证四个选项不会超出底部边界",
                "options": ["选项 A", "选项 B", "选项 C", "选项 D"],
                "answer": 1,
            },
            None,
        )
        self.assertFalse(p.errors, p.errors)
        band_bottom = layout.BAND["y"] + layout.BAND["h"]
        opts = [e for e in els if e["kind"] == "option"]
        self.assertEqual(len(opts), 4)
        self.assertLessEqual(opts[-1]["y"] + opts[-1]["h"], band_bottom + 0.5)
        timer = next(e for e in els if e["kind"] == "timer")
        self.assertLessEqual(timer["size"], 44)


class UnitAndHammerFixes(unittest.TestCase):
    def test_clean_unit_allows_compound_whitelist_and_blocks_unknown_slash(self):
        for ok in ("MB/s", "位", "Mbps", "帧/秒", "%", "公里"):
            p = P()
            got = layout.clean_unit(p, "S1", ok)
            self.assertEqual(got, ok)
            self.assertFalse(p.errors, (ok, p.errors))
            self.assertFalse(p.hints, (ok, p.hints))

        for bad in ("MB/秒", "公斤燃料 / 公斤干重"):
            p = P()
            got = layout.clean_unit(p, "S1", bad)
            self.assertEqual(got, "")
            self.assertTrue(p.errors, (bad, p.errors))

    def test_hammer_16_chars_no_hint_17_chars_hints(self):
        base = {
            "title": "测试锤子句",
            "theme": "flat",
            "protect": ["第一句"],
            "subject_of_film": "software",
            "subject_why": "test",
            "chapters": [{
                "title": "c",
                "shots": [
                    {"layout": "statement", "$asks": "q1", "lines": ["第一句。"], "content": {"text": "关键词"}},
                    {"layout": "statement", "recipe": "hammer", "$asks": "q2", "lines": ["第二句。"], "content": {"text": "一二三四五六七八九十甲乙丙丁戊己"}},
                ],
            }],
        }
        p16 = cs.Problems()
        s16 = json.loads(json.dumps(base))
        comp16 = cs.compose(s16, p16)
        self.assertIsNotNone(comp16)
        cs.build(s16, comp16, p16)
        self.assertFalse(any("纸上「" in h for h in p16.hints), p16.hints)

        p17 = cs.Problems()
        s17 = json.loads(json.dumps(base))
        s17["chapters"][0]["shots"][1]["content"]["text"] = "一二三四五六七八九十甲乙丙丁戊己庚"
        comp17 = cs.compose(s17, p17)
        self.assertIsNotNone(comp17)
        cs.build(s17, comp17, p17)
        self.assertTrue(any("纸上「" in h for h in p17.hints), p17.hints)


class PublishNotesAiCheck(unittest.TestCase):
    def _mkproj(self, skin: str, resolved_shots: list[dict], extra_assets: list[dict] | None = None, media_items: list[dict] | None = None) -> Path:
        td = Path(tempfile.mkdtemp(prefix="nv-pub-"))
        self.addCleanup(shutil.rmtree, td, True)
        (td / "src" / "theme").mkdir(parents=True)
        (td / "manifests").mkdir(parents=True)
        (td / "src" / "theme" / "active.ts").write_text(f"import {{THEME}} from './{skin}';\nexport {{THEME}};\n", encoding="utf-8")
        shutil.copyfile(TPL / "manifests" / "backgrounds.json", td / "manifests" / "backgrounds.json")
        va = json.loads((TPL / "manifests" / "visual-assets.json").read_text(encoding="utf-8"))
        if extra_assets:
            va["assets"].extend(extra_assets)
        (td / "manifests" / "visual-assets.json").write_text(json.dumps(va, ensure_ascii=False), encoding="utf-8")
        (td / "manifests" / "shots.resolved.json").write_text(
            json.dumps({"theme": skin, "duration": 300, "shots": resolved_shots}, ensure_ascii=False),
            encoding="utf-8",
        )
        if media_items is not None:
            (td / "manifests" / "media.json").write_text(json.dumps({"items": media_items}, ensure_ascii=False), encoding="utf-8")
        return td

    def test_journal_procedural_no_ai_false_positive(self):
        proj = self._mkproj("journal", [{"id": "S1", "bg": "main", "bgFile": "bg/bg-journal-main.webp"}])
        md = _run_publish_notes(proj)
        self.assertIn("未检测到 AI 合成配音或已登记的 AI 生成图片", md)

    def test_flat_library_paper_shaders_no_ai_false_positive(self):
        proj = self._mkproj("flat", [{"id": "S1", "bg": "flat/grid", "bgFile": "bg/lib/flat-grid.webp"}])
        md = _run_publish_notes(proj)
        self.assertIn("未检测到 AI 合成配音或已登记的 AI 生成图片", md)

    def test_flat_legacy_ai_bg_reports_only_used(self):
        proj = self._mkproj("flat", [{"id": "S1", "bg": "main"}])
        md = _run_publish_notes(proj)
        self.assertIn("1 张图片由 AI 生成（bg-flat-main）", md)
        self.assertNotIn("bg-cel-", md)

    def test_custom_ai_asset_and_media_reported(self):
        proj = self._mkproj(
            "journal",
            [{"id": "S1", "bg": "main", "bgFile": "bg/bg-journal-main.webp"}],
            extra_assets=[{"id": "hero-ai", "path": "public/illustrations/hero.png", "source_type": "ai-generated"}],
            media_items=[{"id": "m-ai", "file": "m.png", "source": "ai-generated"}],
        )
        md = _run_publish_notes(proj)
        self.assertIn("2 张图片由 AI 生成（hero-ai、m-ai）", md)


class GateCleanupFixes(unittest.TestCase):
    def test_treatment_skips_medium_why_false_positive_and_component_early_return(self):
        td = Path(tempfile.mkdtemp(prefix="nv-tr-"))
        self.addCleanup(shutil.rmtree, td, True)
        (td / "src" / "theme").mkdir(parents=True)
        (td / "manifests").mkdir()
        (td / "src" / "theme" / "active.ts").write_text("import {THEME} from './journal';\nexport {THEME};\n", encoding="utf-8")
        (td / "manifests" / "shots.resolved.json").write_text(json.dumps({"duration": 600, "shots": [{"id": "S1"}]}), encoding="utf-8")
        (td / "manifests" / "media.json").write_text(json.dumps({"items": [{"id": "cork"}]}), encoding="utf-8")
        (td / "manifests" / "commons-log.json").write_text(json.dumps({"searches": [{"query": "cork"}]}), encoding="utf-8")
        t = {
            "topic": "t", "question": "q",
            "metaphor": {"idea": "m", "why_unique": "u"},
            "medium": {"skin": "journal", "why": "journal 比 flat 更适合展示真实档案"},
            "native_move": {"what": "w", "at_sec": 5, "why_only_this_medium": "m"},
            "candidates": [{"id": "A", "family": "mystery", "shape": "s"}, {"id": "B", "family": "scale-ladder", "shape": "s"}, {"id": "C", "family": "mystery", "shape": "s"}],
            "chosen": "A", "chosen_why": "w", "logline": "l",
            "arc": {"setup": "s", "turn": "t", "ending": "e"}, "turn_to_you_sec": 8,
            "ending_echo": {"opening_image": "o", "one_change": "c"},
            "benchmark": {"works": ["x"], "learn": ["a"], "not_learn": ["b"]},
            "shots": [{"id": "S1", "framing": "近", "move": "push-in", "why": "w"}],
            "signature_shot": "S1",
            "commons": {"queries": ["cork"], "used": ["cork"]},
            "facts": [{"claim": "1", "url": "https://example.com", "quote": "q"}],
        }
        (td / "manifests" / "treatment.json").write_text(json.dumps(t, ensure_ascii=False), encoding="utf-8")
        hard, soft, _ = vt.check(td)
        self.assertFalse(any("在论证" in x for x in soft), soft)

        # 组件皮肤复用模板示例片 treatment.json 只报 1 条 P1，P0=0
        (td / "src" / "theme" / "active.ts").write_text("import {THEME} from './flat';\nexport {THEME};\n", encoding="utf-8")
        shutil.copyfile(TPL / "manifests" / "treatment.json", td / "manifests" / "treatment.json")
        (td / "manifests" / "fusion.json").write_text("{}", encoding="utf-8")
        rc = vt.main([str(td)])
        self.assertEqual(rc, 0)
        hard2, soft2, _ = vt.check(td)
        self.assertEqual(len(hard2), 1)
        self.assertEqual(soft2, [])

    def test_validate_facts_absolutes_only_in_review_and_json(self):
        td = Path(tempfile.mkdtemp(prefix="nv-facts-abs-"))
        self.addCleanup(shutil.rmtree, td, True)
        story = {"chapters": [{"shots": [{"id": "S1", "content": {"text": "这是工程实践的最佳做法"}}]}]}
        (td / "story.json").write_text(json.dumps(story, ensure_ascii=False), encoding="utf-8")
        r_def = subprocess.run([sys.executable, str(SCRIPTS / "validate-facts.py"), str(td), "--json"],
                               capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r_def.returncode, 0, r_def.stdout + r_def.stderr)
        data = json.loads(r_def.stdout)
        self.assertEqual(data["p1"], [])
        self.assertTrue(data["absolutes"])

        r_rev = subprocess.run([sys.executable, str(SCRIPTS / "validate-facts.py"), str(td), "--review"],
                               capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r_rev.returncode, 0)
        self.assertIn("绝对化说法审读", r_rev.stdout)

    def test_validate_composition_accepts_pageflip(self):
        self.assertIn("pageflip", vc.TRANSITIONS)


class VisualExpressivenessContracts(unittest.TestCase):
    def test_lay_page_ink_falls_back_to_title_when_big_missing(self):
        p = P()
        els = layout.lay_page(
            p,
            "S1",
            {
                "page": "ink",
                "ink": {"draw": "lib:chiplog", "label": "对称校验位结构", "parts": ["hull", "line"]},
                "title": "缺一角也能补回",
                "stamp": "纠错",
            },
            None,
        )
        self.assertFalse(p.errors, p.errors)
        big = next((e for e in els if e["kind"] == "lettering"), None)
        self.assertIsNotNone(big)
        self.assertEqual(big["text"], "缺一角也能补回")

    def test_auto_visual_contracts(self):
        auto_src = (TPL / "src" / "auto.tsx").read_text(encoding="utf-8")
        # paperCard 绝不用 borderTop: undefined 覆盖四边边框
        pc_block = auto_src[auto_src.index("const paperCard:"):auto_src.index("const CardTexture")]
        self.assertNotIn("borderTop:", pc_block)
        # codeline 使用 Shiki 的 italic / bold 词法样式
        line_block = auto_src[auto_src.index("case 'codeline':"):auto_src.index("case 'panel':")]
        self.assertIn("t.bold", line_block)
        self.assertIn("t.italic", line_block)
        # number 只画一条按皮肤定制的底线（关闭 KineticNumber 内置双线）
        num_block = auto_src[auto_src.index("case 'number':"):auto_src.index("case 'bar':")]
        self.assertIn("bar={false}", num_block)


if __name__ == "__main__":
    unittest.main()
