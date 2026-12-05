#!/usr/bin/env python3
"""Audit skill files for obsolete renderer residue, stale render inputs, or contract mismatches."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from skill_text_policy import (  # noqa: E402
    DOC_ONLY_PROCESS_WORDS,
    INTERNAL_VERSION,
    PROCESS_WORDS,
    VERSION_OK_NEAR,
    process_word_hits,
)

# 默认根目录 = 本脚本所在技能的根；`--root DIR` 可指向一份夹具副本
# （负向抽查要能"喂一份写坏了的技能"，见 scripts/negative-gate-check.py 的 P 用例）。
SKILL = Path(__file__).resolve().parent.parent
if '--root' in sys.argv:
    SKILL = Path(sys.argv[sys.argv.index('--root') + 1]).resolve()

# 断句短语规则要 BudouX。技能自带一份（`assets/vendor/budoux/`，Apache-2.0，80 KB 中文切片），
# 所以新克隆的仓库里这条规则也能真跑；`build-semantic-captions.py` 的 find_budoux_root 会兜底到它。
# 工程里装了 node_modules 时优先用工程那份（版本跟 package-lock.json 走）。
#   python scripts/validate-skill-consistency.py --budoux-dir <某工程的 node_modules>   # 覆盖自带那份
# 最终结论里会写 `phrase rule: enforced (BudouX from …)` 或 `... did NOT run`，后者说明 vendor 丢了。
BUDOUX_DIR = None
if '--budoux-dir' in sys.argv:
    _i = sys.argv.index('--budoux-dir')
    if _i + 1 >= len(sys.argv):
        raise SystemExit('--budoux-dir needs a path')
    BUDOUX_DIR = sys.argv[_i + 1]
IGNORED_PARTS = {"node_modules", ".git", ".cache", ".tools", "renders", "__pycache__", ".remotion"}
TEXT_SUFFIXES = {'.md', '.py', '.sh', '.cmd', '.mjs', '.json', '.yaml', '.yml', '.tsx', '.cjs'}


# 出厂皮肤（与 scripts/notebook-video.mjs 的 THEME_IDS 一致）。
THEME_IDS = ('flat', 'cel', 'journal', 'papercut', 'archive')


def iter_skill_files(root: Path):
    """遍历技能目录内的所有文件，进入 IGNORED_PARTS 前先剪枝。"""
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if d not in IGNORED_PARTS)
        for name in sorted(filenames):
            yield Path(dirpath) / name


def reusable_file(path: Path) -> bool:
    rel = path.relative_to(SKILL)
    return path.is_file() and not any(part in IGNORED_PARTS for part in rel.parts)


# ---------------------------------------------------------------------------
# 文档反引号里的 PascalCase 名字必须能在源码里找到定义
#
# 为什么加这一条：文档里写了不存在的组件名 / 已删件名，是一整类"会误导执行 AI"的缺陷，
# 只查相对链接的检查拦不住。这一条是同构检查：**文档写了不存在的名字 → 直接报错**。
#
# 判据与边界：
#   · 真值来源 = 模板/示例工程的源码里**定义过的一切标识符**（含未导出的）∪ manifests 里的字符串取值
#     （骨架名 `Stage`/`Corridor` 这类是数据不是标识符）∪ 白名单（外部库 / 平台 API / 文献人名）。
#   · `CHANGELOG.md` **不查**：它是历史记录，按历史处理（写已删组件的名字是它的职责）。
#   · 白名单只装"本来就不属于本仓库的东西"，每类都写了理由；**不要为了消红把自家组件名塞进来**。
#   · **提到已删除的名字时不要加反引号**：本技能里反引号 = "这是可直接使用的标识符"。
#     写"X 已删除"这类对照时用纯文本写名字，检查就不会误报，读者也不会以为它还能用。
# ---------------------------------------------------------------------------
DOC_IDENT_SKIP_FILES = {"CHANGELOG.md", "CHANGELOG-legacy.md"}
DOC_IDENT_WHITELIST = {
    # 字体镜像环境变量：scripts/notebook-video.mjs 的 FONT_SETS 按表读 process.env[mirrorEnv]
    "NOTEBOOK_VIDEO_FONT_BASE_URL", "NOTEBOOK_VIDEO_SERIF_URL", "NOTEBOOK_VIDEO_CLASH_BASE_URL",
    # 平台 / 框架 API（Remotion、React、Web）
    'Composition', 'Sequence', 'Series', 'AbsoluteFill', 'Audio', 'Video', 'Img', 'Still', 'Player',
    'DelayRender', 'ContinueRender', 'CancelRender', 'Interpolate', 'Spring', 'Easing', 'Random',
    'CurrentFrame', 'UseCurrentFrame', 'React', 'ReactDOM', 'JSX', 'TSX', 'HTML', 'CSS', 'SVG', 'DOM',
    'API', 'URL', 'CLI', 'JSON', 'YAML', 'CSV', 'TSV', 'PNG', 'JPG', 'JPEG', 'WEBP', 'MP4', 'MOV',
    'OTF', 'TTF', 'WOFF', 'XML', 'PNPM', 'NPM', 'NodeJS', 'Node', 'GPU', 'CPU', 'RAM', 'ID', 'UI',
    # 依赖与库
    'Remotion', 'Radix', 'KaTeX', 'RoughJS', 'BudouX', 'PrismLight', 'Prism', 'TypeScript', 'Chrome',
    'FFmpeg', 'FFprobe', 'TrueType', 'Typekit', 'Tailwind', 'Emotion', 'Panda', 'Mantine', 'Chakra',
    'HeroUI', 'DaisyUI', 'Storybook', 'Lottie', 'GIF', 'WebP', 'LineBreaker', 'Fflate', 'Lucide',
    'Feather', 'Tabler', 'Simple', 'Icons', 'OpenSCAD',
    'Shiki', 'CodeHike', 'LinePath', 'AreaClosed', 'Area', 'Bar', 'GridRows', 'AxisLeft', 'AxisBottom',  # 第三方库的 API 名
    # 规范 / 标准 / 许可
    'WCAG', 'OFL', 'MIT', 'ISC', 'Apache', 'MPL', 'UAX', 'CJK', 'SDH', 'TTS', 'ASR', 'LLM', 'AI',
    'BM25', 'EEG', 'ANN', 'SaaS', 'PDF', 'PDFs', 'PPT', 'VIP', 'IDE', 'LRU',
    # 文献 / 出处（调研里引用的作者与刊物，不是本仓库的名字）
    'Mayer', 'Yantis', 'Jonides', 'Gleicher', 'Zikmund', 'Itti', 'Koch', 'Rosenholtz', 'Semizer',
    'Fyfield', 'Klepsch', 'Schmitz', 'Seufert', 'Heliyon', 'ERIC', 'Netflix', 'Foliojs', 'Manim',
    'Motion', 'Canvas', 'AWSM', 'CTML',
    # 本技能自己的非源码标识符（数据字段 / 门禁名 / composition id / 常量）
    'STRUCTURAL', 'DURATION', 'MODES', 'CanvasMode', 'ThemePalette', 'NotebookVideoFilm',
    'NotebookVideoShowcase', 'CardFitFixture', 'CardFitGate', 'CaptionFitGate', 'OverlapGate',
    'SlotGuard', 'AssetGate', 'CameraRig', 'CAM_KEYS_L', 'CAM_KEYS_P',  # 后三者是"已删除"的对照物
    'Overlays', 'TSV', 'YAML', 'ENV', 'NFC', 'PIL', 'PNG', 'Range', 'RangeError',
    'HTTPS_PROXY', 'PATH', 'TTS_API_BASE', 'TTS_API_KEY', 'TTS_MODEL', 'TTS_VOICE', 'TTS_STYLE_PROMPT',
    'REMOTION_CONCURRENCY', 'REMOTION_BROWSER_EXECUTABLE',  # 环境变量，不是源码标识符
    'Chloe', 'Dean', 'Mia', 'Milo', 'TransitionSeries',      # 供应商音色名 / Remotion API
    'FiZoomOut', 'LuZoomOut',                                 # react-icons 的两个字形名（政策里做字节级对照）
    'DeepSeek', 'Opus',                                       # 模型名
    'NOTICE', 'UNLICENSED', 'Vulkan', 'VK_ICD_FILENAMES',      # 仓库文件名 / npm 许可字段 / Chromium feature / Vulkan loader 环境变量（references/camera.md#fx-effects）
    # —— 以下名字在文档里**只允许以"已删除/历史对照"的身份出现**（写它们的用途是告诉读者"别再用"）——
    'BackgroundMute', 'CameraRig', 'SceneContribute', 'SceneShip', 'SceneSkills',
    'Film4x3', 'Film3x4',                                        # 删除的 4:3 / 3:4 Composition
    'ElderPhone', 'FamilyShield', 'Robot', 'Scammer', 'SrcIcon',   # 已删除的竖屏示例题材插画命名，从来不是模板组件
}


def doc_defined_names() -> set[str]:
    """本仓库"真实存在过"的标识符集合：模板源码 ∪ **脚本里的常量与函数** ∪ manifests 字符串取值。

    ⚠️ 第三项是必须的：文档会**正当**引用脚本常量（`BEAT_LATE_FRAMES`、`BEAT_TIGHT_FRAMES` 这类门禁口径），
    只扫 TS 源码会把它们当成"文档编出来的名字"报 P0（假阳性）。
    """
    names: set[str] = set()
    for f in (SKILL / 'scripts').glob('*.py'):
        t = f.read_text(encoding='utf-8', errors='ignore')
        names |= set(re.findall(r'^([A-Za-z_][\w]*)\s*=', t, re.M))   # 模块级常量/变量
        names |= set(re.findall(r'^def\s+([A-Za-z_][\w]*)', t, re.M)) # 函数名
    # Node 脚本（fx-browser.mjs 有导出常量与环境变量）：`export const NAME`、`env.NAME` / `process.env.NAME` 都是真名字。
    for f in (SKILL / 'scripts').glob('*.mjs'):
        t = f.read_text(encoding='utf-8', errors='ignore')
        names |= set(re.findall(r'export\s+(?:const|function|class)\s+([A-Za-z_$][\w$]*)', t))
        names |= set(re.findall(r'\benv\.([A-Z][A-Z0-9_]+)', t))
    roots = [SKILL / 'assets' / 'lecture-template' / 'src']
    for root in roots:
        if not root.is_dir():
            continue
        for f in list(root.rglob('*.ts')) + list(root.rglob('*.tsx')):
            t = f.read_text(encoding='utf-8', errors='ignore')
            names |= set(re.findall(r'(?:export\s+)?(?:const|function|class|type|interface|let|var)\s+([A-Za-z_$][\w$]*)', t))
            # 多声明 const（`const BASE_FPS=30,FPS=30,TIMELINE_SCALE=1,...`）：只取第一个名字会漏掉后面所有。
            # 逐行扫，避免在正则里写换行转义。
            for line in t.splitlines():
                if 'const ' not in line or '=' not in line:
                    continue
                head = line.split('const ', 1)[1]
                for part in head.split(';', 1)[0].split(','):
                    m2 = re.match(r'\s*([A-Za-z_$][\w$]*)\s*=', part)
                    if m2:
                        names.add(m2.group(1))
            # Remotion 合成 id（`<Composition id="NotebookVideoCraftSheet" …/>`）也是文档会引用的真名字：
            # references/components.md#craft-kit 写了 `NotebookVideoCraftSheet`，只认 TS 声明会误报"文档编出来的名字"。
            names |= set(re.findall(r'<Composition\s+id="([A-Za-z_$][\w$]*)"', t))
            for m in re.finditer(r'export\s*\{([^}]*)\}', t):
                for part in m.group(1).split(','):
                    tok = part.strip().split(' as ')[-1].strip()
                    if tok:
                        names.add(tok)
    for man in (SKILL / 'assets' / 'lecture-template' / 'manifests').glob('*.json'):
        try:
            data = json.loads(man.read_text(encoding='utf-8'))
        except Exception:
            continue
        stack = [data]
        while stack:
            node = stack.pop()
            if isinstance(node, dict):
                stack.extend(node.values())
            elif isinstance(node, list):
                stack.extend(node)
            elif isinstance(node, str) and re.fullmatch(r'[A-Z][A-Za-z0-9]{1,30}', node):
                names.add(node)
    cpath = SKILL / 'assets' / 'lecture-template' / 'src' / 'contract.json'
    if cpath.is_file():
        try:
            names |= {k for k in json.loads(cpath.read_text(encoding='utf-8')).keys() if not k.startswith('_')}
        except Exception:
            pass
    return names


def check_doc_identifiers() -> list[str]:
    defined = doc_defined_names()
    problems: list[str] = []
    docs = [SKILL / 'SKILL.md', SKILL / 'README.md', SKILL / 'README.en.md']
    docs += [p for p in (SKILL / 'references').rglob('*.md')]
    docs += [p for p in (SKILL / 'agents').glob('*.yaml')]
    for doc in docs:
        if not doc.is_file() or doc.name in DOC_IDENT_SKIP_FILES:
            continue
        text = doc.read_text(encoding='utf-8', errors='ignore')
        bad = sorted({
            m.group(1) for m in re.finditer(r'`([A-Z][A-Za-z0-9_$]{2,})`', text)
            if m.group(1) not in defined and m.group(1) not in DOC_IDENT_WHITELIST
        })
        if bad:
            problems.append(
                f"doc names not found in source: {doc.relative_to(SKILL)} -> {', '.join(bad[:8])}"
                + (f" (+{len(bad) - 8})" if len(bad) > 8 else "")
            )
    return problems


# ---------------------------------------------------------------------------
# 枚举集合双真源交叉校验：模板源码 vs validate-composition.py 的判据集合。
# 两侧各自独立存在（脚本读不到工程运行副本，也不该去读），漂移只会红在这一条上。
# ---------------------------------------------------------------------------
def check_enum_dual_source() -> list[str]:
    problems: list[str] = []
    vc = (SKILL / 'scripts' / 'validate-composition.py').read_text(encoding='utf-8', errors='ignore')
    rs = (SKILL / 'scripts' / 'resolve-shots.py').read_text(encoding='utf-8', errors='ignore')
    for name, ts_rel in (('TRANSITIONS', 'assets/lecture-template/src/insert.tsx'),
                         ('SKELETONS', 'assets/lecture-template/src/skeletons.tsx')):
        ts = (SKILL / ts_rel).read_text(encoding='utf-8', errors='ignore')
        m_ts = re.search(rf'export const {name} = \[([^\]]*)\] as const', ts)
        m_py = re.search(rf'^{name} = \{{([^}}]*)\}}', vc, re.M)
        if not (m_ts and m_py):
            problems.append(f"enum dual-source parse failed: {name} in {ts_rel} or scripts/validate-composition.py")
            continue
        ts_set = set(re.findall(r"'([^']+)'", m_ts.group(1)))
        py_set = set(re.findall(r'"([^"]+)"', m_py.group(1)))
        if ts_set != py_set:
            problems.append(f"{name} set drift: {ts_rel} {sorted(ts_set)} vs scripts/validate-composition.py {sorted(py_set)}")
        if name == 'TRANSITIONS':
            m_rs = re.search(r'^TRANSITIONS = \(([^)]*)\)', rs, re.M)
            if not m_rs:
                problems.append("enum dual-source parse failed: TRANSITIONS in scripts/resolve-shots.py")
            else:
                rs_set = set(re.findall(r'"([^"]+)"', m_rs.group(1)))
                if rs_set != ts_set:
                    problems.append(f"TRANSITIONS set drift: {ts_rel} {sorted(ts_set)} vs scripts/resolve-shots.py {sorted(rs_set)}")
    return problems


# ---------------------------------------------------------------------------
# 画布参数集双真源交叉校验：validate-visual-plan.py 的 CANVAS_MODES（python 判据侧）
# vs 模板 src/theme/canvas.ts 的 MODES（TS 运行时真源）。check_enum_dual_source 比的是
# 字符串集合；这里比的是**数值对集合**——按 compW（输出画布宽，两共同有的锁键）配对，
# 逐字段比 design 宽高 / 字幕安全宽 / 边距 / 底距。任一侧改数值而另一侧忘跟 → 红。
# ---------------------------------------------------------------------------
CANVAS_NUMERIC_FIELDS = (  # (validate-visual-plan.py 键, canvas.ts 键)
    ('design_width', 'designW'),
    ('design_height', 'designH'),
    ('subtitle_safe_width', 'safe'),
    ('subtitle_margin', 'subMar'),
    ('subtitle_bottom', 'subBottom'),
)


def check_canvas_mode_dual_source() -> list[str]:
    problems: list[str] = []
    vp = (SKILL / 'scripts' / 'validate-visual-plan.py').read_text(encoding='utf-8', errors='ignore')
    ct = (SKILL / 'assets' / 'lecture-template' / 'src' / 'theme' / 'canvas.ts').read_text(encoding='utf-8', errors='ignore')
    # py 侧：`    2560: {"label": "16:9", "design_width": 1920, ...},`
    py: dict[int, dict[str, int]] = {}
    for m in re.finditer(r'^\s*(\d+):\s*\{([^\n]*)\},?\s*$', vp, re.M):
        body = m.group(2)
        nums = {k: int(v) for k, v in re.findall(r'"(\w+)":\s*(\d+)', body)}
        if 'design_width' in nums:
            py[int(m.group(1))] = nums
    # ts 侧：`  '16:9': {compW: 2560, compH: 1440, designW: 1920, ...},`
    ts: dict[int, dict[str, int]] = {}
    for m in re.finditer(r"'([^']+)':\s*\{([^}]*)\}", ct):
        nums = {k: int(v) for k, v in re.findall(r'\b(\w+):\s*(\d+)\b', m.group(2))}
        if 'compW' in nums:
            ts[nums['compW']] = nums
    if not py or not ts:
        problems.append('canvas dual-source parse failed: CANVAS_MODES in scripts/validate-visual-plan.py '
                        'or MODES in assets/lecture-template/src/theme/canvas.ts')
        return problems
    if set(py) != set(ts):
        problems.append(f"canvas mode set drift: validate-visual-plan.py {sorted(py)} vs canvas.ts {sorted(ts)}")
        return problems
    for width in sorted(py):
        for py_key, ts_key in CANVAS_NUMERIC_FIELDS:
            if py_key not in py[width] or ts_key not in ts[width]:
                problems.append(f"canvas dual-source parse failed: compW {width} missing {py_key}/{ts_key}")
                continue
            if py[width][py_key] != ts[width][ts_key]:
                problems.append(
                    f"canvas mode numeric drift: compW {width} {py_key}={py[width][py_key]} vs "
                    f"{ts_key}={ts[width][ts_key]} (scripts/validate-visual-plan.py vs src/theme/canvas.ts)")
    return problems


def check_skill_description() -> list[str]:
    """SKILL.md 的 description ≤ 1024 字符（Agent Skills 规范上限），且纯标量里不能有「: 」。

    纯标量若含未加引号的冒号空格或超长，严格 YAML 解析会直接失败。
    """
    try:
        text = (SKILL / 'SKILL.md').read_text(encoding='utf-8')
    except OSError as exc:
        return [f'SKILL.md 读不到：{exc}']
    fm = re.match(r'---\n(.*?)\n---\n', text, re.S)
    if not fm:
        return ['SKILL.md 没有 frontmatter']
    m = re.search(r'^description:\s?(.*)$', fm.group(1), re.M)
    if not m:
        return ['SKILL.md frontmatter 里没有 description:']
    d = m.group(1)
    problems = []
    if len(d) > 1024:
        problems.append(f'SKILL.md description {len(d)} 字符 > 1024（规范上限）')
    if d[:1] not in ('"', "'", '|', '>') and (': ' in d or ' #' in d):
        problems.append('SKILL.md description 是不加引号的纯标量，含「: 」或「 #」会让 YAML 解析失败')
    return problems


def check_readme_release_link() -> list[str]:
    """核对 README 与 CHANGELOG 版本引用与 manifest.json 单源一致。"""
    mpath = SKILL / 'manifest.json'
    if not mpath.is_file():
        return []
    try:
        ver = str(json.loads(mpath.read_text(encoding='utf-8')).get('version') or '').strip()
    except Exception as exc:
        return [f'manifest.json parse failed: {exc}']
    if not ver:
        return []
    problems: list[str] = []
    for name in ('README.md', 'README.en.md'):
        p = SKILL / name
        if not p.is_file():
            continue
        m = re.search(r'releases/tag/v(\d+\.\d+\.\d+)', p.read_text(encoding='utf-8', errors='ignore'))
        if m and m.group(1) != ver:
            problems.append(f"release link drift: {name}: v{m.group(1)} != manifest {ver}")
    cl = SKILL / 'CHANGELOG.md'
    if cl.is_file():
        m = re.search(r'^## \[(\d+\.\d+\.\d+)\]', cl.read_text(encoding='utf-8', errors='ignore'), re.M)
        if m and m.group(1) != ver:
            problems.append(f"changelog version drift: CHANGELOG.md: [{m.group(1)}] != manifest {ver}")
    return problems


def check_process_words() -> list[str]:
    problems = []
    docs = [SKILL / 'SKILL.md'] + sorted((SKILL / 'references').rglob('*.md'))
    docs += sorted(p for p in (SKILL / '.github').rglob('*')
                   if p.is_file() and p.suffix.lower() in ('.yml', '.yaml', '.md'))
    docs += sorted((SKILL / 'blueprints').glob('*.json'))
    docs += sorted((SKILL / 'agents').glob('*.yaml'))
    vendor_readme = SKILL / 'assets' / 'vendor' / 'README.md'
    if vendor_readme.is_file():
        docs.append(vendor_readme)
    dev_ex = {'negative', 'regress', 'weak-model-test'}
    if (SKILL / 'examples').is_dir():
        for p in sorted((SKILL / 'examples').rglob('*')):
            if p.is_file() and p.suffix.lower() in ('.md', '.json') and not (dev_ex & set(p.relative_to(SKILL / 'examples').parts)):
                docs.append(p)
    for doc in docs:
        if not doc.is_file():
            continue
        for hit in process_word_hits(doc.read_text(encoding='utf-8', errors='ignore'), include_doc_words=True):
            problems.append(f'process wording in {doc.relative_to(SKILL)}:{hit}'
                            '（随包文件只保留现行规则，不写版本史/测试记录/事故复述）')
    return problems



def check_contract_numeric_consistency() -> list[str]:
    """检查文档中引用的 contract.json 常量数值是否与 src/contract.json 一致。"""
    cpath = SKILL / 'assets' / 'lecture-template' / 'src' / 'contract.json'
    if not cpath.is_file():
        return ['missing contract.json: assets/lecture-template/src/contract.json']
    contract = json.loads(cpath.read_text(encoding='utf-8'))
    scalars: dict[str, float] = {
        k: float(v) for k, v in contract.items()
        if isinstance(v, (int, float)) and not isinstance(v, bool)
    }
    # 脚本里的模块级数值常量（如 CAP_MAX_TEXT = 10）同样会被文档以 `NAME`（值）引用；
    # 同名常量在不同脚本里取值不同时无法判定真源，跳过。
    script_consts: dict[str, set[float]] = {}
    const_re = re.compile(r'^([A-Z][A-Z0-9_]{2,})\s*=\s*(-?\d+(?:\.\d+)?)\s*(?:#.*)?$')
    for py in sorted((SKILL / 'scripts').glob('*.py')):
        for line in py.read_text(encoding='utf-8', errors='ignore').splitlines():
            m = const_re.match(line)
            if m:
                script_consts.setdefault(m.group(1), set()).add(float(m.group(2)))
    origin = {k: 'contract.json' for k in scalars}
    for k, vals in script_consts.items():
        if k not in scalars and len(vals) == 1:
            scalars[k] = next(iter(vals))
            origin[k] = 'scripts/*.py'
    if not scalars:
        return []
    key_alt = '|'.join(sorted(scalars, key=len, reverse=True))
    # 匹配 `KEY` = 1.35 / `KEY`（4.5） / `KEY`: 16 / `KEY`（40%） 等紧邻数值写法
    pat = re.compile(
        rf'`({key_alt})`\s*(?:=|==|:|：|为|约|≤|>=|<=|\(|（)\s*(\d+(?:\.\d+)?)(%)?',
    )
    problems: list[str] = []
    docs = [SKILL / 'SKILL.md', SKILL / 'README.md', SKILL / 'README.en.md']
    docs += sorted((SKILL / 'references').rglob('*.md'))
    for doc in docs:
        if not doc.is_file() or doc.name in DOC_IDENT_SKIP_FILES:
            continue
        for lineno, line in enumerate(doc.read_text(encoding='utf-8', errors='ignore').splitlines(), 1):
            for m in pat.finditer(line):
                key, raw, pct = m.group(1), m.group(2), m.group(3)
                expected = scalars[key]
                actual = float(raw) / 100.0 if pct else float(raw)
                if abs(actual - expected) > 1e-6:
                    exp_s = str(int(expected)) if expected.is_integer() else str(expected)
                    problems.append(
                        f"contract numeric drift: {doc.relative_to(SKILL)}:{lineno} "
                        f"`{key}`={raw}{pct or ''} != {origin[key]} {exp_s}"
                    )
    return problems


# ---------------------------------------------------------------------------
# 主题文档数值一致性：文档里写死的字幕字号 / 字幕墨色 / 面板墨色，必须与模板源码一致。
#
# 为什么加这一条：此前门禁只核代码与代码之间的数值（canvas.ts subFont vs 各皮肤
# subtitleSize），不读散文。字幕字号从 64 涨到 70 的那一版，五篇主题文档与 README
# 全部漏跟、selftest 全绿也没拦住——文档漂移是这类包最常见的静默错误。
#
# 真源（全部现解析，不在本脚本里再写一份数值）：
#   · 字幕字号 = `src/theme/canvas.ts` 的 `subFont`；1440p 换算 = subFont × `scale`。
#   · 字幕墨色 = 各皮肤 tsx 里 `PaperSubtitle({... ink})`，没写时回退 palette.ink。
#   · 面板墨色 = 各皮肤 tsx 的第一处 `ink:`（palette.ink，与 validate-backgrounds 的口径相同）。
# 判据与边界：
#   · 只核「字幕行」：同一行里出现 字幕 / subtitle / caption 才查这一行的字号与墨色，
#     避免误伤镂空、章节标等其它元素的设计 px 数字。
#   · 带比较符的地板说法不查（「要读的字 ≥64 设计 px」是字号门禁地板 READ_MIN，
#     不是字幕字号）：数字前紧邻 ≥ > ≤ < 或「不足/低于/高于/至少」等词时跳过。
#   · 报错格式钉死：相对路径:行号 + 文档写的值 + 真源文件 + 应为值，
#     改错的人看一眼就知道改哪一行、改成什么（负向用例在 selftest.py 的埋雷段）。
# ---------------------------------------------------------------------------
_SUB_SIZE_RE = re.compile(r'(\d+)\s*设计\s*(?:px|像素)|(\d+)\s*design-px')
_SUB_DERIVED_RES = (
    re.compile(r'=\s*([\d.]+)\s*px\s*@\s*1440'),
    re.compile(r'`([\d.]+)\s*px`\s*@\s*1440p'),
    re.compile(r'1440p\s*下\s*([\d.]+)\s*px'),
)
_FLOOR_PREFIX_RE = re.compile(r'(?:≥|>|≤|<|不足|低于|高于|至少|不少于|不低于)\s*$')
_HEX_RE = re.compile(r'#[0-9a-fA-F]{6}\b')
_PALETTE_INK_RE = re.compile(r"`ink`\s*`?(#[0-9a-fA-F]{6})`?")


def _theme_doc_truth() -> tuple[int, float, dict[str, str], dict[str, str]] | None:
    """解析真源：(subFont, scale, palette_ink{skin}, subtitle_ink{skin})；任一处解析不到返回 None。"""
    theme_dir = SKILL / 'assets' / 'lecture-template' / 'src' / 'theme'
    canvas = theme_dir / 'canvas.ts'
    if not canvas.is_file():
        return None
    ct = canvas.read_text(encoding='utf-8', errors='ignore')
    m_sub = re.search(r'\bsubFont:\s*(\d+)', ct)
    m_scale = re.search(r'\bscale:\s*(\d+(?:\.\d+)?)\s*/\s*(\d+(?:\.\d+)?)', ct)
    if not m_sub or not m_scale:
        return None
    palette_ink: dict[str, str] = {}
    subtitle_ink: dict[str, str] = {}
    for skin in THEME_IDS:
        tsx_path = theme_dir / f'{skin}.tsx'
        if not tsx_path.is_file():
            return None
        tsx = tsx_path.read_text(encoding='utf-8', errors='ignore')
        mp = re.search(r"\bink:\s*'(#[0-9a-fA-F]{6})'", tsx)
        if not mp:
            return None
        palette_ink[skin] = mp.group(1).lower()
        ms = re.search(r"PaperSubtitle\(\{[^}]*\bink:\s*'(#[0-9a-fA-F]{6})'", tsx)
        subtitle_ink[skin] = (ms.group(1) if ms else mp.group(1)).lower()
    return int(m_sub.group(1)), float(m_scale.group(1)) / float(m_scale.group(2)), palette_ink, subtitle_ink


def check_theme_doc_consistency() -> list[str]:
    truth = _theme_doc_truth()
    if truth is None:
        return ['theme doc check parse failed: subFont/scale in assets/lecture-template/src/theme/canvas.ts '
                'or ink in theme tsx files']
    sub_font, scale, palette_ink, subtitle_ink = truth
    derived = sub_font * scale
    canvas_rel = 'assets/lecture-template/src/theme/canvas.ts'
    problems: list[str] = []

    docs: list[tuple[Path, str | None]] = []
    themes_dir = SKILL / 'references' / 'themes'
    for skin in THEME_IDS:
        docs.append((themes_dir / f'{skin}.md', skin))
    docs.append((themes_dir / 'system.md', None))
    for extra in (SKILL / 'SKILL.md', SKILL / 'README.md', SKILL / 'README.en.md'):
        docs.append((extra, None))
    if (SKILL / 'references').is_dir():
        for p in sorted((SKILL / 'references').rglob('*.md')):
            if p.parent != themes_dir:
                docs.append((p, None))

    for doc, skin in docs:
        if not doc.is_file():
            continue
        rel = doc.relative_to(SKILL)
        for lineno, line in enumerate(doc.read_text(encoding='utf-8', errors='ignore').splitlines(), 1):
            low = line.lower()
            is_subtitle_line = ('字幕' in line) or ('subtitle' in low) or ('caption' in low)
            if is_subtitle_line:
                for m in _SUB_SIZE_RE.finditer(line):
                    raw = m.group(1) or m.group(2)
                    if _FLOOR_PREFIX_RE.search(line[:m.start()]):
                        continue          # 地板口径（READ_MIN），不是字幕字号
                    if int(raw) != sub_font:
                        problems.append(
                            f"doc subtitle size drift: {rel.as_posix()}:{lineno}: 文档写字幕 {raw} 设计 px，"
                            f"应为 {sub_font}（真源 {canvas_rel} 的 subFont）")
                    for d_re in _SUB_DERIVED_RES:
                        for dm in d_re.finditer(line):
                            if abs(float(dm.group(1)) - derived) > 0.05:
                                problems.append(
                                    f"doc subtitle size drift: {rel.as_posix()}:{lineno}: 文档写 1440p 下 {dm.group(1)} px，"
                                    f"应为 {derived:.1f}（{canvas_rel} 的 subFont {sub_font} × scale）")
                ink_truth = subtitle_ink.get(skin) if skin else None
                if skin is None and 'papercut' in low:
                    ink_truth = subtitle_ink['papercut']
                if ink_truth:
                    for hm in _HEX_RE.finditer(line):
                        if hm.group(0).lower() != ink_truth:
                            src = (f"assets/lecture-template/src/theme/{skin}.tsx 的 PaperSubtitle ink"
                                   if skin else "assets/lecture-template/src/theme/papercut.tsx 的 PaperSubtitle ink")
                            problems.append(
                                f"doc subtitle ink drift: {rel.as_posix()}:{lineno}: 文档写字幕墨色 {hm.group(0)}，"
                                f"应为 {ink_truth}（真源 {src}）")
            if skin:
                for pm in _PALETTE_INK_RE.finditer(line):
                    if pm.group(1).lower() != palette_ink[skin]:
                        problems.append(
                            f"doc palette ink drift: {rel.as_posix()}:{lineno}: 文档写 `ink` {pm.group(1)}，"
                            f"应为 {palette_ink[skin]}（真源 assets/lecture-template/src/theme/{skin}.tsx 的 palette.ink）")
    return problems


def check_linework_geometry() -> list[str]:
    """线稿取景框必须盖得住图形，生成的缺省框必须与 library.ts 同步。

    两个错误都只在画面里出现、不报错：fit 小于内容 → 特写只剩半边；crops.ts 落后于库 →
    选中新部位时框住的是别处。后者是"生成物没重跑"，和 shots.ts 与 shots.json 不同步是同一类。
    """
    sys.path.insert(0, str(SKILL / 'scripts'))
    import linework_index as li  # 延迟导入：--root 夹具里可能没有 scripts/

    problems: list[str] = []
    errors, _notes = li.geometry_problems()
    problems.extend(f'linework geometry: {e}' for e in errors)
    crops = SKILL / 'assets' / 'lecture-template' / 'src' / 'linework' / 'crops.ts'
    if not crops.is_file():
        problems.append(f'缺少 {crops.relative_to(SKILL)}（跑 python scripts/linework_index.py --write-crops）')
    elif crops.read_text(encoding='utf-8') != li.render_part_crops(li.part_crops()):
        problems.append('src/linework/crops.ts 与 library.ts 不同步（跑 python scripts/linework_index.py --write-crops）')
    return problems


def main() -> None:
    problems: list[str] = []
    text_files = [
        p for p in iter_skill_files(SKILL)
        if p.suffix.lower() in TEXT_SUFFIXES and not p.name.startswith('validate-')
    ]
    joined = '\n'.join(p.read_text(encoding='utf-8', errors='ignore') for p in text_files)
    # 「旧渲染器残留」检查只针对运行时代码与文档；开发期工具目录 scripts/dev/（若存在）
    # 可以用 Pillow 生成位图，所以 PIL 系 token 的扫描范围排除它。
    runtime_joined = '\n'.join(p.read_text(encoding='utf-8', errors='ignore') for p in text_files
                                if p.relative_to(SKILL).parts[:2] != ('scripts', 'dev'))
    for token in ('from PIL', 'import PIL', 'Pillow', 'build-caption-timing.py', 'aesthetic-candidate-project',
                  'candidate-awaiting-render-approval', 'new-aesthetic-candidate.sh',
                  'validate-aesthetic-candidate.py', 'locked-style-contract-v7-candidate.json',
                  'warm-ivory-remotion-2k30-v8-performance'):
        if token in (runtime_joined if 'PIL' in token or token == 'Pillow' else joined):
            problems.append(f"obsolete token remains: {token}")

    for forbidden_path in (
        SKILL / 'assets' / 'aesthetic-candidate-project',
        SKILL / 'references' / 'locked-style-contract-v7-candidate.json',
        SKILL / 'scripts' / 'new-aesthetic-candidate.sh',
        SKILL / 'scripts' / 'validate-aesthetic-candidate.py',
    ):
        if forbidden_path.exists():
            problems.append(f"obsolete dual-track path remains: {forbidden_path.relative_to(SKILL)}")

    # 暖象牙纸面示例工程与旧双轨检查保持移除。
    for removed in (SKILL / 'assets' / 'example-project', SKILL / 'scripts' / 'validate-official-example.py'):
        if removed.exists():
            problems.append(f"removed example project is back: {removed.relative_to(SKILL)}")

    if (SKILL / 'CANDIDATE-VALIDATION.md').exists():
        problems.append('one-run environment validation report remains inside the reusable skill')

    # 「泄漏进源码」= 会被提交的目录。本机 npm ci 装出来的 node_modules 在 .gitignore 里，
    # 不进包、不进仓库，不该判红——否则任何人照着 README 装一次依赖，自检就挂。
    # git 不可用或不在仓库里时保持旧行为（一律算泄漏）。
    def shipped(path: Path) -> bool:
        try:
            r = subprocess.run(['git', '-C', str(SKILL), 'check-ignore', '-q', str(path)],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return r.returncode != 0          # 0 = 被忽略 → 不算泄漏
        except Exception:
            return True

    generated_dirs = ('node_modules', '.tools', '.cache', 'renders', '.remotion')
    generated_set = set(generated_dirs)
    leaked_by_name: dict[str, Path] = {}
    for dirpath, dirnames, _filenames in os.walk(SKILL):
        dirnames[:] = sorted(d for d in dirnames if d != '.git')
        kept = []
        for d in dirnames:
            if d in generated_set:
                p = Path(dirpath) / d
                if d not in leaked_by_name and shipped(p):
                    leaked_by_name[d] = p
            else:
                kept.append(d)
        dirnames[:] = kept
    for generated_dir in generated_dirs:
        if generated_dir in leaked_by_name:
            problems.append(f"generated dependency/cache directory leaked into source: {leaked_by_name[generated_dir].relative_to(SKILL)}")

    required_cross_platform = (
        SKILL / 'scripts' / 'notebook-video.mjs',
        SKILL / 'scripts' / 'notebook-video.cmd',
        SKILL / 'scripts' / 'make-video.mjs',
        SKILL / 'scripts' / 'make-video.cmd',
        SKILL / 'scripts' / 'package-project.py',
        SKILL / 'DEPENDENCIES.md',
        SKILL / 'references' / 'technique.md',
        SKILL / 'references' / 'director.md',
        SKILL / 'scripts' / 'validate-visual-plan.py',
    )
    for required in required_cross_platform:
        if not required.is_file():
            problems.append(f"missing cross-platform entry: {required.relative_to(SKILL)}")

    # Theme pack integrity: five locked skins (flat default, cel, and the craft skins
    # journal / papercut / archive) plus the engine contract and docs.
    theme_dir = SKILL / 'assets' / 'lecture-template' / 'src' / 'theme'
    for theme_file in ('types.ts', 'canvas.ts', 'cel.tsx', 'flat.tsx', 'active.ts',
                       'craft-common.tsx', 'journal.tsx', 'papercut.tsx', 'archive.tsx'):
        if not (theme_dir / theme_file).is_file():
            problems.append(f"missing theme pack file: assets/lecture-template/src/theme/{theme_file}")
    for theme_doc in ('themes/system.md', 'themes/cel.md', 'themes/flat.md',
                      'themes/journal.md', 'themes/papercut.md', 'themes/archive.md'):
        if not (SKILL / 'references' / theme_doc).is_file():
            problems.append(f"missing theme contract doc: references/{theme_doc}")
    if theme_dir.is_dir():
        active = (theme_dir / 'active.ts').read_text(encoding='utf-8', errors='ignore')
        if "from './flat'" not in active:
            problems.append("theme switch active.ts must ship defaulting to './flat'")
        # 每个主题三张锁定背景（main / chapter / quiet），文件名与 theme/*.tsx 的 BACKGROUNDS 表一致。
        for theme_id in THEME_IDS:
            src_text = (theme_dir / f'{theme_id}.tsx').read_text(encoding='utf-8', errors='ignore') if (theme_dir / f'{theme_id}.tsx').is_file() else ''
            for variant in ('main', 'chapter', 'quiet'):
                rel = f'bg/bg-{theme_id}-{variant}.webp'
                if not (SKILL / 'assets' / 'lecture-template' / 'public' / rel).is_file():
                    problems.append(f"missing theme background: assets/lecture-template/public/{rel}")
                if f"'{rel}'" not in src_text:
                    problems.append(f"theme {theme_id}.tsx does not map variant {variant} to '{rel}'")
        # 背景库：manifest 在、每张图在、每个手作皮肤 ≥ 8 张 / flat、cel ≥ 4 张新增库背景、
        # 门禁里的皮肤墨色与 theme/*.tsx 的 palette.ink 一致（完整的 sha256 / 许可 / 对比度由 validate-backgrounds.py 查）。
        bg_lib = SKILL / 'assets' / 'lecture-template' / 'manifests' / 'backgrounds.json'
        if not bg_lib.is_file():
            problems.append('missing background library manifest: assets/lecture-template/manifests/backgrounds.json')
        else:
            entries = json.loads(bg_lib.read_text(encoding='utf-8')).get('backgrounds', [])
            try:
                sys.path.insert(0, str(SKILL / 'scripts'))
                import importlib.util as _ilu
                _vb_spec = _ilu.spec_from_file_location('vb_quota', SKILL / 'scripts' / 'validate-backgrounds.py')
                _vb_mod = _ilu.module_from_spec(_vb_spec)
                _vb_spec.loader.exec_module(_vb_mod)
                need = dict(_vb_mod.DEFAULT_MIN_PER_SKIN)
            except Exception:
                need = {'journal': 8, 'papercut': 8, 'archive': 8, 'flat': 4, 'cel': 4}
            for skin, n in need.items():
                have = sum(1 for e in entries if e.get('skin') == skin and not e.get('legacy'))
                if have < n:
                    problems.append(f"background library: {skin} has {have} library backgrounds, needs >= {n}")
            for e in entries:
                if not (SKILL / 'assets' / 'lecture-template' / str(e.get('file', ''))).is_file():
                    problems.append(f"background library file missing: assets/lecture-template/{e.get('file')}")
            vb_text = (SKILL / 'scripts' / 'validate-backgrounds.py').read_text(encoding='utf-8', errors='ignore') if (SKILL / 'scripts' / 'validate-backgrounds.py').is_file() else ''
            for theme_id in THEME_IDS:
                tsx = (theme_dir / f'{theme_id}.tsx').read_text(encoding='utf-8', errors='ignore') if (theme_dir / f'{theme_id}.tsx').is_file() else ''
                m = re.search(r"\bink:\s*'(#[0-9a-fA-F]{6})'", tsx)
                if m and f'"{theme_id}": "{m.group(1).lower()}"' not in vb_text.lower():
                    problems.append(f"validate-backgrounds.py INK[{theme_id}] must equal {theme_id}.tsx palette.ink {m.group(1)}")
                ms = re.search(r"PaperSubtitle\(\{[^}]*\bink:\s*'(#[0-9a-fA-F]{6})'", tsx)
                if ms and f'"{theme_id}": "{ms.group(1).lower()}"' not in vb_text.lower():
                    problems.append(f"validate-backgrounds.py SUBTITLE_INK[{theme_id}] must equal {theme_id}.tsx PaperSubtitle ink {ms.group(1)}")
            canvas_ts = (theme_dir / 'canvas.ts').read_text(encoding='utf-8', errors='ignore') if (theme_dir / 'canvas.ts').is_file() else ''
            mc_sub = re.search(r"\bsubFont:\s*(\d+)", canvas_ts)
            if mc_sub:
                sub_px = mc_sub.group(1)
                for theme_id in THEME_IDS:
                    tsx = (theme_dir / f'{theme_id}.tsx').read_text(encoding='utf-8', errors='ignore') if (theme_dir / f'{theme_id}.tsx').is_file() else ''
                    ma = re.search(r"\bsubtitleSize:\s*(\d+)", tsx)
                    if ma and ma.group(1) != sub_px:
                        problems.append(f"{theme_id}.tsx subtitleSize={ma.group(1)} != canvas.ts subFont={sub_px}")
                    mp = re.search(r"PaperSubtitle\(\{[^}]*\bsize:\s*(\d+)", tsx)
                    if mp and mp.group(1) != sub_px:
                        problems.append(f"{theme_id}.tsx PaperSubtitle size={mp.group(1)} != canvas.ts subFont={sub_px}")
                vp_txt = (SKILL / 'scripts' / 'validate-presentation.py').read_text(encoding='utf-8', errors='ignore') if (SKILL / 'scripts' / 'validate-presentation.py').is_file() else ''
                mvp = re.search(r"\bsub_size\s*=\s*(\d+)\.0", vp_txt)
                if mvp and mvp.group(1) != sub_px:
                    problems.append(f"validate-presentation.py sub_size={mvp.group(1)} != canvas.ts subFont={sub_px}")
        for removed in ('paper.tsx', 'sticker.tsx'):
            if (theme_dir / removed).exists():
                problems.append(f"removed theme file is back: assets/lecture-template/src/theme/{removed}")

    with tempfile.TemporaryDirectory(prefix='notebook-video-package-test-') as temp:
        root = Path(temp)
        project = root / 'project'
        (project / 'src').mkdir(parents=True)
        (project / 'renders').mkdir()
        (project / 'node_modules' / 'example').mkdir(parents=True)
        (project / 'src' / 'index.tsx').write_text('export {};\n', encoding='utf-8')
        (project / 'renders' / 'temporary.mp4').write_bytes(b'temporary render')
        (project / 'node_modules' / 'example' / 'index.js').write_text('module.exports = {};\n', encoding='utf-8')
        archive = root / 'project.zip'
        subprocess.run(
            [sys.executable, str(SKILL / 'scripts' / 'package-project.py'), str(project), str(archive)],
            check=True,
            stdout=subprocess.DEVNULL,
        )
        with zipfile.ZipFile(archive) as packaged:
            names = set(packaged.namelist())
        if 'src/index.tsx' not in names:
            problems.append('packager omitted editable source')
        if any(name.startswith(('renders/', 'node_modules/')) for name in names):
            problems.append('packager included renders or node_modules')

    active_docs = [SKILL / 'SKILL.md', SKILL / 'references' / 'audio-captions.md', SKILL / 'references' / 'director.md']
    for doc in active_docs:
        text = doc.read_text(encoding='utf-8')
        for obsolete_command in ('python3 scripts/', 'bash "$SKILL_DIR/scripts/', 'scripts/new-project.sh`'):
            if obsolete_command in text:
                problems.append(f"platform-specific command remains in {doc.relative_to(SKILL)}: {obsolete_command}")

    repo_only_docs = {'CHANGELOG.md', 'CONTRIBUTING.md', 'SECURITY.md', 'CODE_OF_CONDUCT.md', 'MAINTAINING.md'}
    has_git = (SKILL / '.git').exists()
    for p in iter_skill_files(SKILL):
        if p.suffix.lower() != '.md':
            continue
        if p.relative_to(SKILL).parts[:2] == ('docs', 'history'):
            continue                      # 归档的历史记录：链接按当时的目录结构写，不再维护
        is_root_readme = p.parent == SKILL and p.name in ('README.md', 'README.en.md')
        text = p.read_text(encoding='utf-8')
        for match in re.finditer(r'\[[^\]]+\]\(([^)]+)\)', text):
            link = match.group(1).split('#')[0]
            if not link or '://' in link or link.startswith('mailto:'):
                continue
            if not has_git and is_root_readme and link.lstrip('./') in repo_only_docs:
                continue
            if not (p.parent / link).resolve().exists():
                problems.append(f"broken link: {p.relative_to(SKILL)} -> {link}")

    problems.extend(check_doc_identifiers())
    problems.extend(check_skill_description())
    problems.extend(check_readme_release_link())
    problems.extend(check_process_words())
    problems.extend(check_enum_dual_source())
    problems.extend(check_canvas_mode_dual_source())
    problems.extend(check_linework_geometry())
    problems.extend(check_contract_numeric_consistency())
    problems.extend(check_theme_doc_consistency())

    if problems:
        for problem in problems:
            print(f"CONSISTENCY ERROR: {problem}", file=sys.stderr)
        raise SystemExit(len(problems))

    lecture = SKILL / 'assets' / 'lecture-template'
    lecture_cues = lecture / 'manifests' / 'caption-cues.json'

    subprocess.run([sys.executable, str(SKILL / 'scripts' / 'validate-layering.py'), str(lecture / 'manifests' / 'asset-manifest.json')], check=True)
    subprocess.run([sys.executable, str(SKILL / 'scripts' / 'validate-visual-plan.py'), str(lecture)], check=True)
    subprocess.run([sys.executable, str(SKILL / 'scripts' / 'validate-caption-sync.py'), str(lecture / 'audio' / 'narration.mp3.json'), str(lecture_cues)], check=True)
    semantic_cmd = [sys.executable, str(SKILL / 'scripts' / 'validate-semantic-breaks.py'),
                    str(lecture_cues), str(lecture / 'manifests' / 'protected-caption-phrases.txt')]
    if BUDOUX_DIR:
        semantic_cmd += ['--budoux-dir', BUDOUX_DIR]
    semantic = subprocess.run(semantic_cmd, capture_output=True, text=True)
    sys.stdout.write(semantic.stdout)
    sys.stderr.write(semantic.stderr)
    if semantic.returncode != 0:
        raise SystemExit(semantic.returncode)
    # 子进程在缺模型时会打印 "phrase rule: SKIPPED" 并仍然 rc=0——那是跳过，不是通过。
    phrase_skipped = 'phrase rule: SKIPPED' in (semantic.stdout + semantic.stderr)

    verdict = ('Skill-wide consistency validation passed: lecture template valid (flat + cel + journal/papercut/archive, '
               '3 backgrounds each + background library), no obsolete renderer residue, removed example project, '
               'stale render inputs or contract mismatch')
    if phrase_skipped:
        verdict += ('\n  ↳ BUT the semantic phrase rule did NOT run (BudouX not found): mechanical rules + protected '
                    'phrase list only. Point it at a node_modules with --budoux-dir <dir> to enforce the phrase rule.')
    if "--json" in sys.argv:
        print(json.dumps({
            "status": "pass",
            "read_only": True,
            "problems_count": len(problems),
            "templates_validated": ["lecture-template"],
            # 机器消费者也要能分辨"全跑过"和"短语规则跳过"
            "semantic_phrase_rule": "skipped_no_budoux" if phrase_skipped else "enforced",
        }, indent=2))
    else:
        print(verdict)


if __name__ == '__main__':
    main()
