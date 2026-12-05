# Notebook Video · 中文讲课视频技能

<div align="center">

**把一个知识点变成一支 16:9 中文讲课视频：手账页承载真东西、组件负责讲清，线稿可选；引擎虚拟镜头跟着讲，一条命令出片，客观门禁自动修。**

[![Release](https://img.shields.io/badge/release-v3.10.0-0969da)](https://github.com/hyt315/notebook-video/releases/tag/v3.10.0)
[![License: Apache 2.0](https://img.shields.io/badge/License-Apache_2.0-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-555)](references/technique.md#cross-platform-compatibility)
[![Themes](https://img.shields.io/badge/themes-flat%20%7C%20cel%20%7C%20journal%20%7C%20papercut%20%7C%20archive-ff7a59)](references/themes/system.md)
[![Output](https://img.shields.io/badge/output-2560%C3%971440%20%7C%2016%3A9%2030fps-0ea5e9)](references/technique.md#environment-matrix)
[![Validate](https://github.com/hyt315/notebook-video/actions/workflows/validate.yml/badge.svg)](https://github.com/hyt315/notebook-video/actions/workflows/validate.yml)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-1f6feb)](SKILL.md)

中文 | [English](README.en.md)

</div>

---

## 这是什么

`notebook-video` 是一个 **Agent Skill**（一个带 `SKILL.md` 的文件夹）。装进 Claude Code、Codex、Cursor 等 AI 助手后，
你说「做一支讲哈希表的科普视频」，它就按这里的蓝图、模板和门禁，用 **React + TypeScript + [Remotion](https://www.remotion.dev/)**
做出一支 30 秒到数分钟的中文讲课视频，并交付 MP4 和整套可改的源码工程。

- **草稿纸讲解**：画面上没有笔，讲到哪，长到哪——每样东西在旁白讲到它时才出现，文字左→右展开，线稿按部位描出，圈注随讲随画；同一时刻最多 2 样在长（规则见 references/draftpaper.md#reveal-rules）。
- **手账页承载，不是幻灯片**：镜头只有两种——**手账页**（贴一张真实档案图版 / 藏品照片，配放大镜、手写标注和朱印）
  和**组件**（控制台、代码差异、清单、数字行、柱条、结论条……）。**线稿是可选项**，只用来画「标本示意图」：
  一条讲不清概念的剪贴画，比不画更糟——所以它退回页内小图（`content.figure`，画宽 ≤19%），不再当镜头主角。
- **镜头会跟着讲**：引擎级虚拟摄影机由 `compose-story` 结合内容调度推近（`push-in`）、拉远（`pull-back`）、横移（`pan-follow`）与定机（`still`），讲到哪个词就高亮并引导焦点，换章与手作路线默认走真翻页（`CURL_FRAMES` = 22 帧），同章内组件按节奏交替 `slide` / `fade`，支持单镜覆盖。
- **蓝图与黄金样例**：7 个融合配方决定「线稿摆哪、卡片多大」，作者只填内容；10 个讲课蓝图（5 个组件路线 + 5 个手作结构族）逐镜写好该用的骨架与组件，加上黄金样例、短流程和一条命令；能客观判断的问题，引擎直接自动修。

- **一本手账一张纸、评审先于成片**：手作皮肤默认 `bgMode: "chapter"`（每章一张纸，章内沿用；`"film"` 全片一张、`"shot"` 逐镜轮换），
  装饰重的背景（`busy`）不进常规镜；`resolve-shots` 从实际镜头表自动生成 `storyboard.md`，独立评审按 [references/rubric.md](references/rubric.md) 的评审卡打分，分数显示在 `renders/report.md` 首屏；
  手作皮肤没做评审时 `make-video --render` 给一条 P1 提示、照常渲染（`--skip-review` 关掉提示）；没有跑 TTS 时按读速 `--cps`（组件默认 `READ_CPS` = 4.5 字/秒，手作估算 6.5 字/秒）估计字幕时间；正式片用 `notebook-video tts` 拿词级时间。

- **背景库**：每个手作皮肤再加 8 张、flat / cel 各加 5 张亮底背景（横线本、宣纸、窗花、古地图、胶片、网点、mesh 渐变……），
  不写就按镜头角色自动轮换、相邻两镜不重复；每张都登记了来源与许可（Paper Shaders 离线预渲、Commons 公有领域 / CC0 纹理、确定性程序生成），
  门禁核对亮底与字幕区对比度。见 [references/media.md#background-library](references/media.md#background-library)。

- **先想"用什么东西演"**：导演层（隐喻先行 → 媒介即隐喻 → 顿悟点的原生动作 → 三候选结构，`treatment.json` 有门禁）；
  三套亮底手作皮肤（`journal` 手账水彩 / `papercut` 红色剪纸 / `archive` 档案灯台）和 craft 材质组件（压感墨线、"写出来"的中文、水彩晕染、剪纸、放大镜）；
  每个选题先搜 **Wikimedia Commons / Openverse** 的真实素材，许可自动过滤、署名自动上屏。

只有一种画布：**16:9**（缺省交付 2560×1440，即 `make-video` 的 `--scale=1`；加 `--scale=0.75` 输出 1920×1080；设计坐标 1920×1080，原生 30 fps）。五套皮肤：`flat`（默认，安静的现代教育插画风）、`cel`（粗描边漫画风），以及手作皮肤 `journal` / `papercut` / `archive`。

## 核心特性

| 能力 | 说明 |
| --- | --- |
| **手账页 + 组件** | 两种镜头交替：手账页承载真东西（档案图版、放大镜、手写、朱印），组件负责讲清；线稿可选（仅标本示意图，`content.figure` ≤19% 画宽）；`validate-fusion` 按「手账页 + 组件」配比核对 |
| **组件场景** | 4 种骨架（Stage / Split / Zoom / Corridor）+ 组件库（`ConsoleWindow`、`DiffView`、`HighlightCode`、`StatRow`、`Funnel`、`ProgressRing`、`KineticNumber`、`StampSeal`、`VerdictBar` 等），配色全部走主题 token |
| **引擎虚拟镜头** | 结合内容与节奏编排 `push-in` / `pull-back` / `pan-follow` / `still`；关键词聚光；翻页与同章 `slide` / `fade` 交替；背景视差与自动避让不切字 |
| **对拍音效** | 9 个语义音效（6 个代码合成 + 3 个 Kenney RPG Audio CC0 真录音，`public/sfx/lib/`），**默认无 BGM**（只有 `treatment.sound.music.use=true` 才加载音乐床）；每条 cue 带 `gain` / `offsetMs` 并提前起播落地视觉帧（±1 帧）；`validate-silence` 核对句间静音 |
| **真实素材** | 截图 / ≤10 秒录屏 / 动图放进 `MediaFrame`（与组件同一套卡片外观，可选浏览器 / 窗口 / 手机外壳，区域推近、描框、旁注、署名徽章）；`prepare-media` 一键转码，`validate-media` 拦糊图与许可缺失 |
| **蓝图与黄金样例** | 7 个融合配方 + 10 个蓝图（5 个组件路线 + 5 个手作结构族），每镜的 `$components` 写明骨架与组件；黄金样例 `examples/`（含 `examples/recipes/`）；未填的 `<<占位符>>` 直接报错 |
| **一条命令** | `make-video.mjs`：resolve-shots → 门禁 → tsc → 单浏览器 `--stills` 静帧接触表或 1440p 整片渲染 → `renders/report.md`（首屏含客观摘要与评审卡）；Windows 有 `make-video.cmd` |
| **跨工程共享缓存** | `deps-cache.mjs` 与 `browser-exec.mjs` 按锁文件哈希与校验和自动复用用户级缓存（`NOTEBOOK_VIDEO_CACHE_DIR`）中的 `node_modules`、`npm-cache`、已有 `chrome-headless-shell` 渲染浏览器与字体，多片并行或连续新建不重复下载（`NOTEBOOK_VIDEO_SHARED_DEPS=0` 可关闭链接复用） |
| **交付不只是一个 mp4** | 整片渲完自动再出 `renders/captions.srt`（画面里那套断句，不是重新识别）、`renders/poster.jpg`（取 `treatment.signature_shot` 的落定帧，且不画字幕）与 `renders/publish.md`（按工程实际使用的背景与素材生成 AI 披露声明）。单独重出：`poster` / `export-srt` / `deliver` |
| **改完能对比** | `eval-project 旧工程 新工程` 把片子拆成可比的数据（镜长分布、版式 / 介质 / 转场 / 运镜意图种类、运镜覆盖、字幕密度、空场读数）并给 Δ。**不打分**：阈值只在门禁里存一处 |
| **先看 30 秒再渲全片** | `notebook-video preview <工程>` 只渲一段（缺省前 30 秒、半分辨率）并出接触片和响度读数；`--shot=S6` 只看一镜。改一版看一版不必等整片。30 秒片段的耗时随机器差异很大，首次还要加上打包时间 |
| **全片一镜不漏** | `notebook-video sweep <工程>` 每镜截一张落定态、拼成一张体检表（`renders/sweep-sheet.jpg`），八镜约 60 秒跑完，判空场用的是渲染期同一套阈值。`preview` 只看开头，片子长了尾巴容易漏——这一步补的就是它 |
| **门禁与自动修** | 硬门禁只管客观问题（取景切字、字号地板（`validate-typography` 按渲染布局计算，要读的字 ≥64 设计 px，不依赖 OCR）、对比度 ≥4.5:1、字幕每行 ≤16 字、字幕读速硬上限 `CPS_MAX` ≤9 加权字/秒（无配音排时长基准 `READ_CPS` = 4.5 字/秒）、叠层 ≤5% 建议 / >30% 拦截、帧流畅度 / A-V 偏移 / 曝光 / 画面静止、音画同步、音效电平），能修的自动修；主观项只给建议 |
| **确定可复现** | 所有动画都是帧号的纯函数（不用 `Math.random`、CSS 动画、计时器）；运行时不调用生图模型、不联网取图（预置静态背景与素材均登记许可与 sha256） |

## 近期变化（[v3.10.0](https://github.com/hyt315/notebook-video/releases/tag/v3.10.0)）

- **五套皮肤差异化视觉升级**：`auto.tsx` 为 `flat`（同色硬影 + 演播室代码框）、`cel`（四边 `4px` 粗墨框 + 网点 + 黄底漫画标签与斜线网纹柱）、`journal`（纸纤维 + 水彩晕染与手绘笔触/弧线）、`papercut`（`0px` 直角红双线框 + 菱形角标与方印）和 `archive`（`2px` 冷静方角 + 裁切对位线与刻度尺）建立各自独立的表现语言，并修复卡片上边框丢失、节点胶带裁切与双红线重叠。
- **组件与图表精细化**：`codebox`/`codeline` 启用 Shiki 关键字加粗与注释斜体 + 整行聚光底带；`bars` 补齐共享 X 轴基线与水平参考线；`define` 术语卡独立分层、`compare` 数值支持滚动计数与居中方向徽标、`quiz` 升级字母徽章与右对齐判定胶囊、`TipView` 启用方向指向角。
- **排版、首镜与复合单位修复**：`lay_bars`/`lay_code`/`lay_quiz` 补齐防溢出联动缩放；`clean_unit` 支持 `MB/s`、`GB/s`、`km/h`、`帧/秒` 等复合速率单位并对未知 `/` 单位显式报错；`lay_page` 在 `page: "ink"` 缺 `big` 时自动回退渲染 `title` 手写大字。
- **发布披露与自检加固**：`writePublishNotes()` 改为仅统计工程实际使用的 AI 背景与素材，消除手工/档案片误报；`tests/test_first_run.py` 隔离本机共享字体缓存，确保离线错误测试可重复通过。
- **单源常量、门禁与文档对齐**：`CPS_MIN`/`CPS_MAX` 与 `CODE_TITLE_MAX_PX` 收口至 `contract.json`；抽取 `skill_text_policy.py` 并为校验/打包脚本接入目录剪枝；精简重复门禁，重写 `SKILL.md` 触发描述并补全引擎字段文档。

完整逐版改动见仓库 [CHANGELOG.md](https://github.com/hyt315/notebook-video/blob/main/CHANGELOG.md)。

## 快速开始

### 1. 安装技能

把这句话发给你的 AI 助手即可：

> 请安装 notebook-video 技能：克隆 `https://github.com/hyt315/notebook-video` 到你的 skills 目录（如 `~/.claude/skills/notebook-video` 或 `~/.agents/skills/notebook-video`），并确认安装成功。

或者手动安装：

| 平台 | 用户级 | 项目级 |
| --- | --- | --- |
| Claude Code | `git clone https://github.com/hyt315/notebook-video.git ~/.claude/skills/notebook-video` | `.claude/skills/notebook-video` |
| Codex | `git clone https://github.com/hyt315/notebook-video.git ~/.codex/skills/notebook-video` | `.codex/skills/notebook-video` |
| Cursor | `git clone https://github.com/hyt315/notebook-video.git ~/.cursor/skills/notebook-video` | `.cursor/skills/notebook-video` |
| 通用 Agents | `git clone https://github.com/hyt315/notebook-video.git ~/.agents/skills/notebook-video` | `.agents/skills/notebook-video` |

GitHub CLI 2.90+ 也可以：`gh skill install hyt315/notebook-video notebook-video --agent claude-code --scope user`

### 2. 准备环境

- **Node.js 20+**、**Python 3**、**ffmpeg / ffprobe**（抽帧、转码、响度）
- 多视频工程会自动复用本机已有与用户级共享缓存中的 `node_modules`、渲染浏览器（`chrome-headless-shell`）及字体（按校验和/锁文件匹配，缺时按需下载一次并持久复用）
- 第一次用前体检并准备渲染用的 Chromium：

```bash
node scripts/notebook-video.mjs check-deps
node scripts/notebook-video.mjs fonts   # 首次自动下载 LXGW 文楷 Lite（约 28 MB）与 Clash Display（Fontshare，许可不允许随仓库分发），固定版本 + sha256 校验；new-project 也会自动调用；离线时 Clash 回落 Space Grotesk 并给 P1 提示
```

### 3. 出片

```bash
# 1) 建工程（复制模板；--style=flat 或 cel / journal / papercut / archive）
node scripts/notebook-video.mjs new-project ./my-video --style=flat

# 2) 按 blueprints/ 或 examples/ 写好 my-story.json 后先出静帧接触表：
node scripts/make-video.mjs my-story.json ./my-video --stills

# 3) 生成真实中文配音并重排时间轴：
node scripts/notebook-video.mjs tts ./my-video

# 4) 确认报告与静帧后渲染交付成片（默认 2560×1440）：
node scripts/make-video.mjs ./my-video --render ./my-video/final.mp4
```

**Windows**（cmd / PowerShell）用同一条 `node` 命令，或者：

```bat
scripts\notebook-video.cmd new-project .\my-video --style=flat
scripts\make-video.cmd my-story.json .\my-video --stills
scripts\notebook-video.cmd tts .\my-video
scripts\make-video.cmd .\my-video --render .\my-video\final.mp4
```

如走手写场景逃生舱，修改 `manifests/shots.json`、`src/scenes.tsx` 与 `src/film.ts` 后直接执行 `make-video ./my-video --stills` / `--render`。

读输出：`✓ 自动修` = 引擎替你改了什么；`· 建议` 不拦；`✗` 才需要改，每条都写了怎么改。

## 蓝图与镜头长什么样

每镜只改 `<<…>>` 里的内容，`$components` 告诉模型用什么：

```json
{
  "role": "hook",
  "layout": "statement",
  "lines": ["<<一句反常识的现象，含 {{关键词}}>>", "<<一句追问>>"],
  "content": {"text": "<<屏上那句话（≤16 字）>>", "sub": "<<可选副句>>"},
  "$components": {"skeleton": "Stage", "components": ["Callout", "StampBanner", "FitTextBox"]}
}
```

`{{关键词}}` 是同步点：讲到这个词时，镜头推近、组件高亮、音效落在同一帧。填好的完整样例见 [`examples/`](examples/)（哈希表概念、缓存代码改动、SSD 对比 HDD、Git PR 真实截图）。

两条路线：

- **手写组件场景（逃生舱：逐镜手调版面）**：工程目录里的 `shots.json` + `scenes.tsx`，照模板自带的 8 镜示例片改。手册：[references/scenes.md#handwritten-scenes](references/scenes.md#handwritten-scenes)。
- **story.json + 蓝图（主路线）**：`node scripts/make-video.mjs examples/concept-hash-table.story.json ./draft --stills`，由 `compose-story.py` 自动排版、定时、算镜头。说明：[references/technique.md#auto-engine](references/technique.md#auto-engine)。

## 真实素材

观众以后要在某个界面上操作（比如 GitHub 的 PR 页）时，放真截图比重画更有用：

```bash
python scripts/prepare-media.py ./my-video --add pr.png --id pr-page --region diff 0.01 0.31 0.69 0.17
```

```tsx
<MediaFrame f={f} id="pr-page" x={200} y={200} w={1060} h={662} focus="diff" focusAt={b[1]} />
```

- 录屏会被转成 H.264 恒定 30 fps、缺省去音轨；`--trim` 截取片段。
- 来源优先级：用户文件 > 自己截的官方页面 > CC0 / CC-BY / Pexels / Unsplash；网络素材必须写 `url` / `license` / `credit`，署名徽章自动上屏。没有兼容许可就用组件重画。
- `validate-media` 会拦：文件缺失、放大超过 1.5 倍（会糊）、编码 / 帧率不对、许可或署名缺失、引用了不存在的区域。

详见 [references/media.md#real-media](references/media.md#real-media)。

### 先搜 Wikimedia Commons / Openverse

```bash
python scripts/commons-search.py search "Hooke Micrographia cork" --project ./my-video
python scripts/commons-search.py add ./my-video "File:Micrographia Schem 11.jpg" --id hooke-plate
python scripts/commons-search.py credits ./my-video   # → CREDITS.md
```

免 key、只用标准库；只收公有领域 / CC0 / CC BY（CC BY-SA 默认排除——"相同方式共享"会波及整条片子），署名由 `ArchivePhoto` / `PinnedPhoto` / `LoupeMedia` 强制上屏。
详见 [references/media.md#commons-media](references/media.md#commons-media)。

## 主题

| 皮肤 | 风格与适用题材 | 选法 |
| --- | --- | --- |
| `flat`（默认） | 天空 / 奶油底面、圆角卡片与语义同色硬影、演播室代码框，适合产品讲解、软件工程与工具教程 | `--style=flat` |
| `cel` | 米白漫画纸、粗黑墨边硬影、网点与黄底漫画标签、红蓝黄三原色，适合高频概念、机制拆解与强节奏对比 | `--style=cel` |
| `journal` | 博物学家手账：暖白棉纸纹理、和纸胶带、水彩晕染与手绘笔触/弧线，朱砂唯一强调，适合自然科学、观察发现与实验记录 | `--style=journal` |
| `papercut` | 红色窗花剪纸：米色宣纸纹理、`0px` 直角红双线阴刻、菱形角标与方印、朱红无框字幕，适合对称结构、编码容错与一变多演化 | `--style=papercut` |
| `archive` | 档案灯台：冷白背光台面、裁切对位线、精密标尺与秒表计时盘、一个信号色加放大镜，适合历史考据、源码溯源与真实文献 | `--style=archive` |

五套皮肤的字幕统一为底部居中 **70 设计像素**（1440p 下 93.3 px）无框纯文字配纸色柔光晕，合并左上紧凑章节徽标的常驻屏幕遮挡 ≤ 5%；手作皮肤同时下载 Noto Serif SC Bold（约 12 MB，校验 `sha256`）用于手账大字，并要求写导演层 `manifests/treatment.json`
（[references/director.md#director-method](references/director.md#director-method)），组件见 [references/components.md#craft-kit](references/components.md#craft-kit)，风格配方见 [references/director.md#style-recipes](references/director.md#style-recipes)。

每套皮肤有 8–11 张亮底背景，按 `bgMode` 轮换：`film` 全片一张 / `chapter` 每章一张（手作皮肤默认）/ `shot` 每镜一张（flat、cel 默认），中央约 70% 是内容安全区。清单与许可见 [references/media.md#background-library](references/media.md#background-library)。文字色有专门的 `*Ink` 安全色，保证对比度。规格：[references/themes/system.md](references/themes/system.md)、[references/themes/flat.md](references/themes/flat.md)、[references/themes/cel.md](references/themes/cel.md)、[references/themes/journal.md](references/themes/journal.md)、[references/themes/papercut.md](references/themes/papercut.md)、[references/themes/archive.md](references/themes/archive.md)。

## 门禁一览

| 阶段 | 检查 | 典型拦截 |
| --- | --- | --- |
| 构建期（Python） | `resolve-shots`、`validate-composition`、`validate-shot-motion`、`validate-presentation`、`validate-typography`、`validate-caption-sync`、`validate-semantic-breaks`、`validate-elem-kinds`、`validate-treatment`、`validate-opening`、`validate-facts`、`validate-layering`、`validate-visual-plan`、`validate-fusion`、`validate-glyphs`、`validate-silence`、`validate-audio-levels`、`validate-backgrounds`、`validate-media` | 内容太小、对比度不足、字幕超 16 字或超速、叠层超限、主题物缺席、缺口或元素分支、导演层招牌镜不达标、开场第 0 帧空白、事实出处矛盾、句间不安静或音效偏离、背景/素材权限与清晰度异常 |
| 渲染期（浏览器内） | `OverlapGate`、`ClippingGate`、`CanvasBoundsGate`、`CardFitGate`、`CaptionFitGate`、`FillGate`、`SlotGuard`、`MascotGate`、`AssetGate` | 文字碰撞、图形被裁、越出画布、卡片/字幕溢出、吉祥物遮挡、字体或素材加载失败 |
| 成片 | `validate-video`、`validate-motion-gaps`、`validate-opening`、`validate-silence`、`validate-ocr` | 尺寸/编码/bt709 色彩、CFR 掉帧卡顿、A/V 偏移、帧级曝光死黑/死白、超长静止、第 0 帧空白、句间底噪 |
| 技能自检 | `validate-skill-consistency`、`selftest`、`negative-gate-check`、`dev/check-examples`、`dev/check-test-collection`、`dev/purity-smoke` | 文档写了不存在的组件、断链；每道门禁喂坏输入必须拦住；正例过门禁、负例被拦；测试文件没被收集；连续渲与单帧渲画面不同 |

门禁结果（含渲染期浏览器门禁）统一写进 `renders/gates.json`：P0 只表示拦片，P1 进报告「建议（不拦）」；相邻同骨架 / 同版式、运镜配额、缺 `$asks` 这类审美与结构项只记 P1。帧参数是必填类型，由 `tsc` 检查；跨语言常量只在模板 `src/contract.json` 一处。

细节：[references/checks.md#composition-gate](references/checks.md#composition-gate)、[references/checks.md#presentation-gate](references/checks.md#presentation-gate)、[references/checks.md#quality-checklist](references/checks.md#quality-checklist)。

## 项目结构

```text
notebook-video/
├── SKILL.md                     # 技能入口：5 步流程（Agent 读这个）
├── manifest.json                # 名称、版本、许可
├── blueprints/                  # 10 个讲课蓝图（组件路线 5 + 手作结构族 5）
├── examples/                    # 正例 story.json（CI 要求全部过门禁）、真实素材样例、弱模型测试；negative/ 故意的负例；cell-notebook/ 仅文档
├── assets/
│   ├── lecture-template/        # 唯一的工程模板（Remotion + React + TS）
│   │   ├── src/                 # 引擎（index / cinema / sfx）、组件、主题、门禁、custom/ 逃生口；showcase-entry 是组件样张的独立入口
│   │   ├── manifests/           # shots.json、字幕、素材清单
│   │   ├── public/              # 字体、背景（WebP）、音效库 sfx/、真实素材 media/
│   │   └── scripts/             # 可选 TTS 适配、变速后处理
│   └── fonts/                   # LXGW 文楷 Lite（OFL-1.1）与 Clash Display（ITF FFL）的下载缓存，不入库，首次使用时自动下载
├── scripts/                     # make-video、notebook-video CLI、render-stills、deps-cache / browser-exec、compose / resolve、各门禁、自检；Windows 入口只有 notebook-video.cmd / make-video.cmd
│   └── dev/                     # 维护者工具（一条命令全检 test-all.py、音效库与背景库构建；不进发布包）
├── references/                  # 作者手册与规格（讲稿、评审卡、镜头、版式、主题、线稿、配方、音效、字幕、门禁、跨平台），11 篇 + themes/ 6 篇
├── tests/                       # 离线单元测试（少数在缺可选依赖或未设 NV_ONLINE=1 时跳过）（背景 / 蓝图 / 运镜 / 字幕 / 素材 / 融合配方 / TTS / 静音 / 门禁 / 评审 …）
└── CHANGELOG.md · CONTRIBUTING.md · NOTICE · DEPENDENCIES.md · REUSE.toml（逐文件许可）· LICENSE
```

## 常见问题与限制

- **自带配音吗？** 带一条 TTS 命令，不带声音模型。`notebook-video tts <工程>` 默认走 edge-tts（需联网），也可以 `--engine=file` 直接给录音；两种情况都支持词级对齐、可读音模糊兜底与句间静音切镜（录音对齐可选装 `faster-whisper`，没装时基于静音起止边界与字/标点权重切分），并检查口语符号与音频削波。没有真实旁白时 `--render` 会停下，不静音出片。
- **新建多个视频工程会反复下载依赖和浏览器吗？** 不会。`deps-cache.mjs` 与 `browser-exec.mjs` 会在用户级缓存目录（`NOTEBOOK_VIDEO_CACHE_DIR`）按 `package-lock.json` 哈希集中缓存并目录链接复用 `node_modules` 与 `npm-cache`，并优先扫描复用本机或共享目录中已有的 `chrome-headless-shell` 与校验过 `sha256` 的字体；仅首次缺失时下载安装一次（可用 `NOTEBOOK_VIDEO_SHARED_DEPS=0` 停用共享依赖链接）。
- **要用生图模型吗？** 运行时不调用生图模型、不联网取图；维护期预置的背景素材全部在 `manifests/backgrounds.json` 登记来源、生成方法、许可与 `sha256`。画面由组件绘制；图来自用户、Wikimedia Commons / Openverse 或其他授权来源，需要真实界面时用截图 / 录屏。
- **能做竖屏或 4:3 吗？** 不能，只有 16:9；早期的 4:3 / 3:4 画布、`paper` / `sticker` 皮肤与 `--classic` 示例工程已删除，旧工程不再支持。
- **题目需要一张专属的图怎么办？** 照 `src/custom/RequestLane.tsx` 写一个组件，在 `src/custom/index.ts` 注册即可。
- **story.json 和手写场景一样好看吗？** 接近但不等同：`auto.tsx` 已按五套皮肤定制卡片、代码框、柱状图、大数字与测验题卡的专属视觉语言。默认推荐走 `story.json` + 蓝图；要逐镜手调复杂交互版面时再改写成手写组件场景。
- **渲染慢吗？** 先用 `--stills` 看静帧（单浏览器会话一次打包出图）；整片缺省按 `2560×1440` 交付（`--scale=0.75` 可降回 `1920×1080`）。
- **仓库里有演示视频吗？** 没有。为保持仓库轻量，演示成片不入库；用 `--stills` 在本地出静帧即可看到效果。

## 制作技能上传包

不要把整个工作目录直接打包（`.git`、缓存和本地工程都不是技能运行内容）。用白名单打包器（Windows 下将命令中的 `python3` 替换为 `python`）：

```bash
python scripts/package-skill.py --check-only   # 只检查清单与 SKILL.md 本地链接
python scripts/package-skill.py                # 生成 dist/notebook-video-skill.zip
python scripts/package-skill.py --include-fonts --output dist/notebook-video-offline.zip
```

默认包只含入口、运行脚本、模板、蓝图、核心示例与参考资料；不含 `.git`、测试（`tests/`）、维护脚本（`scripts/dev/`）、负例/回归/弱模型测试样例、`CHANGELOG.md` 等发行管理文件、缓存、渲染产物及按需下载的大字体。需要完全离线运行时再使用 `--include-fonts`（Clash Display 的许可不允许再分发，任何包都不带它）。

## 参与贡献

欢迎 Issue 与 Pull Request，流程见仓库 [CONTRIBUTING.md](https://github.com/hyt315/notebook-video/blob/main/CONTRIBUTING.md)。提交前请跑：

```bash
python3 scripts/dev/test-all.py   # 一条命令：单测 + selftest + 负向抽查 + validate-skill + 链接 + reuse lint（没装就跳过）
```

版本记录见仓库 [CHANGELOG.md](https://github.com/hyt315/notebook-video/blob/main/CHANGELOG.md)，安全问题见 [SECURITY.md](https://github.com/hyt315/notebook-video/blob/main/SECURITY.md)。

## 开源协议

[Apache License 2.0](LICENSE)。所用字体（LXGW 文楷 Lite，OFL-1.1，从官方 Release 自动下载，可用 `NOTEBOOK_VIDEO_FONT_BASE_URL` 指定镜像，或手动放进 `assets/fonts/`；Clash Display，ITF Free Font License，从 Fontshare 自动下载，镜像用 `NOTEBOOK_VIDEO_CLASH_BASE_URL`）、音效（CC0）与第三方依赖的授权与归属见 [NOTICE](NOTICE) 与 [DEPENDENCIES.md](DEPENDENCIES.md)。

> **关于 Remotion 的许可**：本仓库的 Apache-2.0 只覆盖本仓库的代码。渲染引擎 [Remotion](https://www.remotion.dev/license) 是 **source-available（源码可见）而非开源**许可：
> 个人、非营利组织与 **不超过 3 名员工**的营利公司可免费使用（含商用）；**4 人及以上的营利公司需购买 Remotion 公司许可**。
> 生成的工程里带有 `REMOTION-LICENSE-NOTICE.md`。用 Commons / Openverse 下载的素材各自保留原许可，见工程的 `CREDITS.md`。
