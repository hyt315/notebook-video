#!/usr/bin/env python3
"""P1-14 / P1-29 的剩余可测项：首次运行会遇到什么。

清单里挂着的两条：
- **P1-14**：看门狗杀父之后，子进程树有没有一起走（Windows 上是 taskkill /T 的活）。
- **P1-29**：字体下载失败 / 断网时，报错能不能指名「缺什么、去哪补、怎么换镜像」；
  `new-project` 在干净目录里的首跑产物齐不齐。

这两条以前都是"改完没验"。这里各给一个可重复跑的实证。
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "scripts" / "notebook-video.mjs"
SMOKE = ROOT / "scripts" / "dev" / "kill-tree-smoke.mjs"
FONTS = ROOT / "assets" / "fonts"


def node(*args: str, env: dict | None = None) -> tuple[int, str]:
    r = subprocess.run(["node", str(CLI), *args], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=env or os.environ.copy())
    return r.returncode, (r.stdout or "") + (r.stderr or "")


class ProcessTreeTest(unittest.TestCase):
    def test_grandchild_dies_with_parent(self):
        # 真起三段进程：本测试 → 父（模拟 render）→ 孙（模拟 Chrome），用产品代码的 killTree。
        r = subprocess.run(["node", str(SMOKE)], capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        out = (r.stdout or "") + (r.stderr or "")
        self.assertEqual(r.returncode, 0, f"进程树没杀干净：\n{out[-1200:]}")
        self.assertIn("没有留孤儿", out)


class FontDownloadFailureTest(unittest.TestCase):
    """断网/镜像挂掉时，报错必须能照着修。"""

    @classmethod
    def setUpClass(cls):
        # 字体是**按需下载**、不入库（.gitignore 里有 assets/fonts/*.ttf）。
        # 干净克隆 / CI 上没有字体文件，这两条用例无从下手——先记下基线，没有就跳过。
        cls.baseline = sorted(p.name for p in FONTS.glob("*.ttf")) + sorted(p.name for p in FONTS.glob("*.otf"))

    def test_missing_font_offline_gives_actionable_error(self):
        if not self.baseline:
            self.skipTest("字体按需下载、不入库：这棵树上没有字体，无从模拟「下载失败」")
        moved: list[tuple[Path, Path]] = []
        try:
            for f in sorted(FONTS.glob("*.ttf")) + sorted(FONTS.glob("*.otf")):
                bak = f.with_name(f.name + ".pytest-bak")
                f.rename(bak)
                moved.append((f, bak))
            with tempfile.TemporaryDirectory(prefix="nv-font-cache-") as empty_cache:
                env = os.environ.copy()
                env["NOTEBOOK_VIDEO_FONT_BASE_URL"] = "http://127.0.0.1:9/nope"   # 一定连不上
                env["NOTEBOOK_VIDEO_CACHE_DIR"] = empty_cache                     # 隔绝本机共享字体缓存
                rc, out = node("fonts", env=env)
            self.assertNotEqual(rc, 0, "字体缺失 + 连不上，却返回了成功")
            # 三条信息缺一不可：缺哪个文件、去哪下、怎么换镜像
            self.assertIn("Font download failed", out)
            self.assertIn("manually", out)
            self.assertIn("NOTEBOOK_VIDEO_FONT_BASE_URL", out)
            self.assertNotIn("Traceback", out, "打印了 JS 栈而不是可读错误")
        finally:
            for f, bak in moved:
                if bak.exists():
                    bak.replace(f)
            # 恢复断言放在同一个用例里：否则「没恢复」会被下一条的跳过条件吃掉
            now = sorted(p.name for p in FONTS.glob("*.ttf")) + sorted(p.name for p in FONTS.glob("*.otf"))
            self.assertEqual(now, self.baseline, "字体没恢复 —— 后面所有渲染都会因缺字体失败")

    def test_fonts_are_restored(self):
        # 全量跑完之后再核一次：任何一条用例把字体搬走没搬回来，这里都会红
        if not self.baseline:
            self.skipTest("字体按需下载、不入库：没有可核对的对象")
        now = sorted(p.name for p in FONTS.glob("*.ttf")) + sorted(p.name for p in FONTS.glob("*.otf"))
        self.assertEqual(now, self.baseline, "字体清单和开跑前不一致 —— 有用例搬走没搬回")


def _fonts_ready() -> bool:
    return all((FONTS / n).is_file() for n in ("LXGWWenKaiLite-Regular.ttf", "LXGWWenKaiLite-Medium.ttf"))


@unittest.skipUnless(_fonts_ready() or os.environ.get("NV_ONLINE") == "1",
                     "new-project 首跑要下载 LXGW 字体（约 28 MB）：单测默认离线，设 NV_ONLINE=1 才联网跑；"
                     "或先 `node scripts/notebook-video.mjs fonts` 备好字体")
class NewProjectFirstRunTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        cls.proj = Path(cls._td.name) / "proj"
        env = os.environ.copy()
        if os.environ.get("NV_ONLINE") != "1":
            # 单测默认离线：Clash Display（按需从 Fontshare 下载）指向一定连不上的镜像，走 P1 回落路径
            env["NOTEBOOK_VIDEO_CLASH_BASE_URL"] = "http://127.0.0.1:9/nope"
        r = subprocess.run(["node", str(CLI), "new-project", str(cls.proj)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        cls.rc, cls.out = r.returncode, (r.stdout or "") + (r.stderr or "")

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def test_first_run_succeeds(self):
        self.assertEqual(self.rc, 0, f"new-project 首次运行失败：\n{self.out[-1200:]}")

    def test_required_files_exist(self):
        # new-project 给的是**可渲染的工程骨架**；story.json 由作者写（不是首跑产物）。
        for rel in ("src/index.tsx", "src/theme/active.ts", "manifests/visual-assets.json",
                    "package.json", "scripts/tts-openai-compatible.py"):
            self.assertTrue((self.proj / rel).is_file(), f"首跑缺 {rel}")

    def test_skill_entry_is_callable_from_the_new_project(self):
        # 首跑最常见的坑：工程建好了，但 skill 的脚本不认它。这里跑一次只读的校验。
        r = subprocess.run(["node", str(CLI), "validate-visual-plan", str(self.proj)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        self.assertEqual(r.returncode, 0,
                         f"新建工程过不了 validate-visual-plan：\n{(r.stdout or '')[-800:]}{(r.stderr or '')[-800:]}")


if __name__ == "__main__":
    unittest.main()
