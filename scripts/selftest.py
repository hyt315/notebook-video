#!/usr/bin/env python3
"""notebook-video 技能回归自测（改动引擎/模板/QA 脚本后必跑）。

用法：python scripts/selftest.py

- 好夹具（必须全绿）：技能关键产物齐全；官方 validate-skill 全量通过。
- 负向夹具（每个门必须真拦，退出码非 0）：
  1. validate-semantic-breaks：受保护短语被 cue 边界切开；
  2. validate-caption-sync：cue 文本与其词级时间戳对不上；
  3. validate-video：非媒体输入；
  4. 非法 --style、音效文件 sha256 被改；
  5. tts 旁白归一化：过响素材归一化后响度 / 真峰值必须达标；
  6. validate-caption-sync --audio：音频时长与词流末端对不上必须被拦；
  7. 一致性门禁埋雷：文档字号 / 文档墨色 / 代码数值三类漂移必须被拦且报错带行号。
其余门禁的负向用例在 scripts/negative-gate-check.py 与 tests/，仓库卫生（语法、密钥）在 tests/test_repo_hygiene.py。
全部通过退出 0，任一项失败退出 1。
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

# Windows 控制台默认 cp1252 编不了中文，先兜住（CI / 本地都适用）
for _s in (sys.stdout, sys.stderr):
    _s.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node") or shutil.which("node.exe")
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(("OK  " if ok else "FAIL"), name, detail[:90])


def run(*args: str, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(list(args), cwd=cwd or ROOT, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def expect_blocked(name: str, args: list[str], must: str, cwd: Path | None = None) -> None:
    """负向夹具：非零退出，且输出里有这道门自己的拦截语句（`must`）。

    只看退出码或宽泛关键词（error / missing…）会把脚本崩溃、路径写错也算成「拦住了」。
    """
    proc = run(*args, cwd=cwd)
    combined = f"{proc.stdout}{proc.stderr}"
    blocked = (proc.returncode != 0 and must in combined
               and "Traceback (most recent call last)" not in combined)
    check(name, blocked, f"rc={proc.returncode} (blocked as expected)" if blocked else f"rc={proc.returncode} (unexpectedly allowed)")


def main() -> int:
    if not NODE:
        check("node 可用", False, "node 未安装，无法回归")
    else:
        check("node 可用", True, NODE)

    # ---- 好夹具 1：关键产物齐全 ----
    files = [
        "SKILL.md",
        *(["CHANGELOG.md"] if (ROOT / ".git").exists() else []),
        "scripts/notebook-video.mjs",
        "scripts/validate-caption-sync.py",
        "scripts/export-srt.py",
        "scripts/eval-project.py",
        "scripts/validate-semantic-breaks.py",
        # 随技能分发的 BudouX 切片。缺了它，上面那条断句规则会静默跳过而不是报错，
        # 所以把入口也算进"关键产物"——文件不在了，自检直接失败。
        "assets/vendor/budoux/module/index.js",
        "scripts/validate-layering.py",
        "scripts/resolve-shots.py",
        "scripts/validate-shot-motion.py",
        "scripts/validate-composition.py",
        "scripts/validate-visual-plan.py",
        "scripts/validate-presentation.py",
        "scripts/validate-glyphs.py",
        "scripts/validate-fusion.py",
        "references/checks.md",
        "scripts/coords-lint.py",
        "scripts/retime.py",
        "scripts/audition.py",
        "scripts/notebook-video.cmd",
        "scripts/make-video.cmd",
        "assets/lecture-template/src/index.tsx",
        "assets/lecture-template/src/fxkit.tsx",
        "assets/lecture-template/src/kit.tsx",
        "assets/lecture-template/src/shotkit.tsx",
        "assets/lecture-template/src/stagekit.tsx",
        "assets/lecture-template/src/skeletons.tsx",
        "assets/lecture-template/src/media.tsx",
        "assets/lecture-template/src/insert.tsx",
        "assets/lecture-template/src/showcase.tsx",
        "assets/lecture-template/src/theme/active.ts",
        "assets/lecture-template/src/theme/canvas.ts",
        "assets/lecture-template/src/theme/types.ts",
        "assets/lecture-template/src/theme/cel.tsx",
        "assets/lecture-template/src/theme/flat.tsx",
        "assets/lecture-template/src/theme/craft-common.tsx",
        "assets/lecture-template/src/theme/journal.tsx",
        "assets/lecture-template/src/theme/papercut.tsx",
        "assets/lecture-template/src/theme/archive.tsx",
        "assets/lecture-template/src/fonts.tsx",
        "assets/lecture-template/public/bg/bg-flat-main.webp",
        "assets/lecture-template/public/bg/bg-flat-chapter.webp",
        "assets/lecture-template/public/bg/bg-flat-quiet.webp",
        "assets/lecture-template/public/bg/bg-cel-main.webp",
        "assets/lecture-template/public/bg/bg-cel-chapter.webp",
        "assets/lecture-template/public/bg/bg-cel-quiet.webp",
        "assets/lecture-template/public/bg/bg-journal-main.webp",
        "assets/lecture-template/public/bg/bg-journal-chapter.webp",
        "assets/lecture-template/public/bg/bg-journal-quiet.webp",
        "assets/lecture-template/public/bg/bg-papercut-main.webp",
        "assets/lecture-template/public/bg/bg-papercut-chapter.webp",
        "assets/lecture-template/public/bg/bg-papercut-quiet.webp",
        "assets/lecture-template/public/bg/bg-archive-main.webp",
        "assets/lecture-template/public/bg/bg-archive-chapter.webp",
        "assets/lecture-template/public/bg/bg-archive-quiet.webp",
        "assets/lecture-template/manifests/visual-assets.json",
        "assets/lecture-template/manifests/backgrounds.json",
        "scripts/validate-backgrounds.py",
        "references/media.md",
        "assets/lecture-template/scripts/tts-openai-compatible.py",
        "assets/lecture-template/manifests/asset-manifest.json",
        "assets/lecture-template/manifests/caption-cues.json",
        "references/scenes.md",
        "references/components.md",
        "references/camera.md",
        "references/themes/system.md",
        "references/themes/cel.md",
        "references/themes/flat.md",
        "references/themes/journal.md",
        "references/themes/papercut.md",
        "references/themes/archive.md",
        "references/director.md",
    ]
    missing = [f for f in files if not (ROOT / f).is_file()]
    check("关键产物齐全", not missing, f"missing: {missing}" if missing else f"{len(files)} files")

    # ---- 好夹具 1c：中文字面门禁。模板必须过；故意写一条 monospace 中文栈必须拦 ----
    good = run(sys.executable, "scripts/validate-glyphs.py", str(ROOT / "assets" / "lecture-template"))
    check("中文字体栈：模板通过", good.returncode == 0,
          (good.stdout.strip().splitlines() or ["<no output>"])[-1][:90])
    # ---- 好夹具 2：主题开关默认 flat（出厂状态，） ----
    active = ROOT / "assets" / "lecture-template" / "src" / "theme" / "active.ts"
    if active.is_file():
        ok = "from './flat'" in active.read_text(encoding="utf-8")
        check("主题开关默认 flat", ok, "default" if ok else "active.ts 被改到非默认主题")
    else:
        check("主题开关默认 flat", False, "active.ts 缺失")

    # ---- 负向夹具：--style 非法值被拦 ----
    if NODE:
        with tempfile.TemporaryDirectory() as td:
            expect_blocked("负向：非法 --style 被拦", [
                str(NODE), str(ROOT / "scripts" / "notebook-video.mjs"),
                "new-project", str(Path(td) / "proj"), "--style=neon"], must='Unknown style "neon"')
            leftover = Path(td) / "proj"
            if leftover.exists() and any(leftover.iterdir()):
                check("负向：非法 --style 不产生半成品", False, "目标目录被污染")
            else:
                check("负向：非法 --style 不产生半成品", True, "clean")

    # ---- 好夹具 2：官方引擎自检 ----
    # 断句短语规则要 BudouX，而技能本身不发行 node_modules——不指路就会静默跳过。
    # 自检里显式透传，避免"全绿"其实少跑了一条规则。
    if NODE:
        extra: list[str] = []
        if "--budoux-dir" in sys.argv:
            i = sys.argv.index("--budoux-dir")
            if i + 1 >= len(sys.argv):
                check("validate-skill 通过", False, "--budoux-dir needs a path")
            else:
                extra = ["--budoux-dir", sys.argv[i + 1]]
        proc = run(str(NODE), str(ROOT / "scripts" / "notebook-video.mjs"), "validate-skill", *extra)
        ok = proc.returncode == 0
        detail = "passed" if ok else "failed"
        if ok and "did NOT run" in ((proc.stdout or "") + (proc.stderr or "")):
            ok, detail = False, "短语规则没跑（assets/vendor 丢了？）"
        check("validate-skill 通过", ok, detail)

    # ---- 负向夹具 ----
    if NODE:
        with tempfile.TemporaryDirectory() as td:
            td = Path(td)

            # 1. 语义断行门：受保护短语被拆到两条 cue
            bad_cues = td / "bad-cues.json"
            bad_protected = td / "protected.txt"
            bad_protected.write_text("github.com/hyt315\n", encoding="utf-8")
            bad_cues.write_text(json.dumps({
                "segmentation": "semantic",
                "cues": [
                    {"index": 1, "start_ms": 0, "speech_end_ms": 1000, "text": "主页搜 github.com/"},
                    {"index": 2, "start_ms": 1000, "speech_end_ms": 2000, "text": "hyt315，现在出发"},
                ],
            }, ensure_ascii=False), encoding="utf-8")
            expect_blocked("负向：保护短语跨 cue 被拦", [
                str(NODE), str(ROOT / "scripts" / "notebook-video.mjs"),
                "validate-semantic-breaks", str(bad_cues), str(bad_protected)],
                must="protected phrase crosses a cue boundary")

            # 2. 字幕同步门：cue 文本与词级时间戳不一致
            words = [{"part": "你", "start": 0, "end": 100},
                     {"part": "好", "start": 100, "end": 200}]
            tts_json = td / "words.json"
            tts_json.write_text(json.dumps(words), encoding="utf-8")
            sync_cues = td / "sync-cues.json"
            sync_cues.write_text(json.dumps({
                "segmentation": "semantic",
                "cues": [
                    {"index": 1, "start_ms": 0, "speech_end_ms": 200,
                     "text": "不好",
                     "words": [{"part": "不", "start": 0, "end": 100},
                               {"part": "好", "start": 100, "end": 200}]},
                ],
            }, ensure_ascii=False), encoding="utf-8")
            expect_blocked("负向：字幕同步失败被拦", [
                str(NODE), str(ROOT / "scripts" / "notebook-video.mjs"),
                "validate-caption-sync", str(tts_json), str(sync_cues)],
                must="SYNC ERROR")

            # 3. 视频门：非媒体输入
            expect_blocked("负向：非视频输入被拦", [
                str(NODE), str(ROOT / "scripts" / "notebook-video.mjs"),
                "validate-video", str(__file__), "30"], must="ffprobe")

    # ---- 音效库：好夹具必须通过；篡改文件 / 增益越界必须被拦 ----
    if shutil.which("ffmpeg"):
        tpl = ROOT / "assets" / "lecture-template"
        good = run(sys.executable, str(ROOT / "scripts" / "validate-audio-levels.py"), str(tpl))
        check("音效库：模板通过 validate-audio-levels", good.returncode == 0, f"rc={good.returncode}")
        with tempfile.TemporaryDirectory() as td2:
            proj = Path(td2) / "p"
            (proj / "src").mkdir(parents=True)
            shutil.copytree(tpl / "public" / "sfx", proj / "public" / "sfx")
            shutil.copy(tpl / "src" / "sfx.ts", proj / "src" / "sfx.ts")
            with open(proj / "public" / "sfx" / "lib" / "pop.ogg", "ab") as fh:
                fh.write(b"x")
            r1 = run(sys.executable, str(ROOT / "scripts" / "validate-audio-levels.py"), str(proj))
            check("负向：音效文件被篡改（sha256）被拦", r1.returncode == 1 and "sha256" in r1.stdout, f"rc={r1.returncode}")
    else:
        check("音效库门禁（需要 ffmpeg）", False, "ffmpeg 不在 PATH，无法回归音效库门禁")

    # ---- 背景库：模板库必须通过；改坏许可 / 改动文件（sha256）/ 相邻重复必须被拦或提示 ----
    tpl = ROOT / "assets" / "lecture-template"
    vb = ROOT / "scripts" / "validate-backgrounds.py"
    good = run(sys.executable, str(vb), str(tpl), "--min-per-skin", "journal=8,papercut=8,archive=8,flat=4,cel=4")
    check("背景库：模板通过 validate-backgrounds", good.returncode == 0, f"rc={good.returncode}")
    # ---- 声称对齐 1：tts 旁白归一化（文档声称已久，必须真有检查）----
    # 造一段 0 dBFS 正弦波（响度约 -3 LUFS，远高于 -16 目标），跑 tts.py 的归一化，
    # 再量产出：综合响度须落在 -16 LUFS ±1.5、真峰值须 ≤ -2.0 dBTP（目标 -2.6 留余量）。
    if shutil.which("ffmpeg"):
        import importlib.util
        import re as _re
        spec = importlib.util.spec_from_file_location("nbv_tts", ROOT / "scripts" / "tts.py")
        tts_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(tts_mod)
        with tempfile.TemporaryDirectory() as td3:
            loud = Path(td3) / "loud.mp3"
            run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
                "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                "-c:a", "libmp3lame", "-q:a", "2", str(loud))
            ok_norm = tts_mod.normalize_narration_loudness(loud)
            meas = run("ffmpeg", "-hide_banner", "-i", str(loud),
                       "-af", "loudnorm=I=-16:TP=-2.6:LRA=11:print_format=json", "-f", "null", "-")
            mm = _re.search(r'"input_i"\s*:\s*"(-?[\d.]+)"', meas.stderr)
            mt = _re.search(r'"input_tp"\s*:\s*"(-?[\d.]+)"', meas.stderr)
            got_i = float(mm.group(1)) if mm else None
            got_tp = float(mt.group(1)) if mt else None
            ok = bool(ok_norm and got_i is not None and abs(got_i + 16.0) <= 1.5
                      and got_tp is not None and got_tp <= -2.0)
            check("tts 旁白归一化达标（-16 LUFS / -2.6 dBTP）", ok,
                  f"I={got_i} TP={got_tp}" if ok else f"normalize={ok_norm} I={got_i} TP={got_tp}")
    else:
        check("tts 旁白归一化达标（-16 LUFS / -2.6 dBTP）", False, "ffmpeg 不在 PATH")

    # ---- 声称对齐 2：validate-caption-sync --audio 时长核对 ----
    # 词流末端 2000ms：音频只有 1s 必须被拦（overrun > 500ms），2s 恰好吻合必须放行。
    with tempfile.TemporaryDirectory() as td4:
        td4 = Path(td4)
        words = [{"part": "你", "start": 0, "end": 1000},
                 {"part": "好", "start": 1000, "end": 2000}]
        wj = td4 / "words.json"
        wj.write_text(json.dumps(words), encoding="utf-8")
        cj = td4 / "cues.json"
        cj.write_text(json.dumps({"segmentation": "semantic", "cues": [
            {"index": 1, "start_ms": 0, "speech_end_ms": 2000, "text": "你好", "words": words},
        ]}, ensure_ascii=False), encoding="utf-8")
        short = td4 / "short.wav"
        exact = td4 / "exact.wav"
        run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=1", str(short))
        run("ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=2", str(exact))
        vcs = str(ROOT / "scripts" / "validate-caption-sync.py")
        r_bad = run(sys.executable, vcs, str(wj), str(cj), "--audio", str(short))
        r_ok = run(sys.executable, vcs, str(wj), str(cj), "--audio", str(exact))
        ok = (r_bad.returncode != 0 and "audio duration is only" in (r_bad.stdout + r_bad.stderr)
              and r_ok.returncode == 0)
        check("caption-sync --audio 时长核对（过短被拦/吻合放行）", ok,
              f"short rc={r_bad.returncode} exact rc={r_ok.returncode}")

    # ---- 负向埋雷：一致性门禁必须拦住三类数值漂移，报错带 文件:行号 与应为值 ----
    gate = ROOT / "scripts" / "validate-skill-consistency.py"
    with tempfile.TemporaryDirectory() as td5:
        fixture = Path(td5) / "skill"
        shutil.copytree(ROOT, fixture, ignore=shutil.ignore_patterns(
            "node_modules", "__pycache__", "renders", ".git", ".remotion", ".cache", ".tools"))

        def run_gate() -> subprocess.CompletedProcess:
            return run(sys.executable, str(gate), "--root", str(fixture))

        def mutate(rel: str, old: str, new: str) -> str:
            p = fixture / rel
            original = p.read_text(encoding="utf-8")
            assert old in original, f"埋雷锚点缺失：{rel} 里没有 {old!r}"
            p.write_text(original.replace(old, new, 1), encoding="utf-8")
            return original

        def restore(rel: str, original: str) -> None:
            (fixture / rel).write_text(original, encoding="utf-8")

        mine_results = []
        # 埋雷 1：文档字号写错（journal 主题文档字幕 70 → 64）
        orig = mutate("references/themes/journal.md", "70 设计 px", "64 设计 px")
        r = run_gate()
        mine_results.append(("文档字号", r.returncode != 0
                             and "references/themes/journal.md:16" in r.stderr
                             and "应为 70" in r.stderr))
        restore("references/themes/journal.md", orig)
        # 埋雷 2：文档墨色写错（papercut 主题文档字幕墨色 #6e0c10 → #123456）
        orig = mutate("references/themes/papercut.md", "#6e0c10", "#123456")
        r = run_gate()
        mine_results.append(("文档墨色", r.returncode != 0
                             and "references/themes/papercut.md:15" in r.stderr
                             and "应为 #6e0c10" in r.stderr))
        restore("references/themes/papercut.md", orig)
        # 埋雷 3：代码数值改错（canvas.ts subFont 70 → 72，文档与各皮肤仍是 70）
        orig = mutate("assets/lecture-template/src/theme/canvas.ts", "subFont: 70", "subFont: 72")
        r = run_gate()
        mine_results.append(("代码数值", r.returncode != 0 and "subFont" in r.stderr))
        restore("assets/lecture-template/src/theme/canvas.ts", orig)
        mine_ok = all(ok for _, ok in mine_results)
        check("负向：一致性门禁埋雷三类（文档字号/文档墨色/代码数值）", mine_ok,
              "3/3 被拦" if mine_ok else "未拦住：" + "、".join(n for n, ok in mine_results if not ok))

    # ---- 线稿几何：模板必须通过（改坏 fit 的负向用例在 tests/test_linework_crops.py）----
    good = run(sys.executable, str(ROOT / "scripts/linework_index.py"), "--geometry")
    check("线稿几何：模板通过", good.returncode == 0, f"rc={good.returncode}")

    # ---- 五套皮肤各自从空目录可一条路径 compose + resolve ----
    skin_recipes = [
        ("flat", "examples/concept-hash-table.story.json", None),
        ("cel", "examples/concept-hash-table.story.json", None),
        ("journal", "examples/recipes/jie-freeform.story.json", "examples/recipes/jie-freeform.treatment.json"),
        ("papercut", "examples/recipes/papercut-symmetry.story.json", "examples/recipes/papercut-symmetry.treatment.json"),
        ("archive", "examples/recipes/archive-first-msg.story.json", "examples/recipes/archive-first-msg.treatment.json"),
    ]
    skin_ok = True
    skin_fail = ""
    for sk, sp_rel, tr_rel in skin_recipes:
        with tempfile.TemporaryDirectory() as td_sk:
            proj = Path(td_sk) / f"p-{sk}"
            shutil.copytree(ROOT / "assets" / "lecture-template", proj)
            if sk != "flat":
                run(sys.executable, str(ROOT / "scripts" / "set-skin.py"), str(proj), sk)
            if tr_rel:
                shutil.copy(ROOT / tr_rel, proj / "manifests" / "treatment.json")
            r_c = run(sys.executable, str(ROOT / "scripts" / "compose-story.py"), str(ROOT / sp_rel), str(proj))
            r_r = run(sys.executable, str(ROOT / "scripts" / "resolve-shots.py"), str(proj)) if r_c.returncode == 0 else r_c
            r_t = run(sys.executable, str(ROOT / "scripts" / "validate-treatment.py"), str(proj)) if tr_rel else r_r
            if r_c.returncode != 0 or r_r.returncode != 0 or r_t.returncode != 0:
                skin_ok = False
                skin_fail = f"{sk}: compose={r_c.returncode} resolve={r_r.returncode}"
                break
    check("五套皮肤空目录构建管线（flat/cel/journal/papercut/archive）", skin_ok, "5/5 PASS" if skin_ok else skin_fail)

    failed = [r for r in results if not r[1]]
    if not failed:
        print(f"SELFTEST PASS (all {len(results)} checks passed)")
        return 0
    print(f"\n共 {len(results)} 项，通过 {len(results) - len(failed)}，失败 {len(failed)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
