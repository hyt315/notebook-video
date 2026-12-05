import React, {useEffect} from 'react';
import {Easing, cancelRender, getInputProps, interpolate} from 'remotion';
import {THEME} from './theme/active';
import {isHandmadeMedium} from './theme/medium';
import {KineticNumber, countUp, drawOn} from './cinema';
import {REDUCED_MOTION} from './reduced-motion';
import {GROW_VAR, REVEAL_BLEED, revealClip} from './glyph-snap';
import {STORY} from './story';
import {CUSTOM} from './custom';
import {MediaFrame} from './media-frame';
import {highlightTokens} from './components/shiki';
import {SketchLayer} from './linework/sketch';
import type {SketchSpec} from './linework/types';
import {HandLettering, HandNote, InkCircle, InkPath, Underline} from './craft/ink';
import {Seal} from './craft/paper';
import {ArchivePhoto, LoupeMedia} from './craft/media';
import {FibreOverlay} from './theme/craft-common';
import CONTRACT from './contract.json';

const G = CONTRACT.GROW;  // 展开时长参数，scripts/story_acts.py grow_dur 读同一份

// ============================================================================
// auto.tsx · 内容驱动的镜头渲染器（AutoShot）
//
// story.json（纯内容）→ scripts/compose-story.py（排版 / 关键词 / 相机 / 自动修）→ src/story.ts → 这里画。
// 本层只负责「画」，几何全部在 compose-story 里算好（门禁也在那里跑），所以弱模型写不坏版面。
//
// 克制原则：
//   · 出现（草稿纸）：沿阅读方向左→右展开，线性；不淡入、不上浮、不回弹。见 references/draftpaper.md#reveal-rules
//   · 强调 = 底色带 + 左侧标记条 + 加粗（不只靠颜色，色弱观众也看得出）；同时只强调一个元素，其余略暗。
//   · 文字色一律走主题的 *Ink 变体（WCAG AA ≥4.5:1），原色只做填充 / 描边。
//   · 帧的纯函数：没有任何 useState / 随机 / 实时动画。
// ============================================================================

const C = THEME.palette;
const clamp = {extrapolateLeft: 'clamp' as const, extrapolateRight: 'clamp' as const};

export type Elem = {
  id: string; kind: string; x: number; y: number; w: number; h: number; text: string; size: number; role: string;
  at: number; lines?: string[]; lh?: number; align?: string; [k: string]: any;
};
export type FocusOut = {id: string; at: number; until: number; term: string; sub: {x: number; y: number; w: number; h: number} | null; cam: boolean};
export type Tip = {term: string; x: number; y: number; w: number; h: number; lines: string[]; size: number; at: number; until: number; below: boolean};
export type StoryShot = {
  layout: string; variant: string; elements: Elem[]; focus: FocusOut[]; tips: Tip[];
  lines: number[]; lineEnds: number[]; think: number; custom: string | null; icons: number;
  /** 线稿层（compose 已把 acts 换算成本镜帧号，并给好画面方框） */
  sketch?: (SketchSpec & {box: {x: number; y: number; w: number; h: number}}) | null;
  /** 讲解层的圈注 / 下划线 / 引线 / 手写小字（design 坐标） */
  annotate?: Array<{kind: 'circle' | 'underline' | 'arrow' | 'note'; x: number; y: number; w: number; h: number; at: number; text?: string; seed: string}> | null;
};

/** 色调 → {填充, 文字安全色, 浅底}。文字永远用 ink（自动满足对比度）。 */
export const tone = (t?: string) => {
  switch (t) {
    case 'blue': return {fill: C.blue, ink: C.blueInk, light: C.blueLight};
    case 'green': return {fill: C.green, ink: C.greenInk, light: C.greenLight};
    case 'gold': return {fill: C.gold, ink: C.goldInk, light: C.orangeLight};
    case 'red': return {fill: C.red, ink: C.redInk, light: C.orangeLight};
    default: return {fill: C.orange, ink: C.orangeInk, light: C.orangeLight};
  }
};

/** 出现（草稿纸）：沿阅读方向左→右展开，线性，dur 帧；不淡入、不上浮、不缩放。见 references/draftpaper.md#reveal-rules
 *  reduced-motion：直接到位——元素仍按 `at` 出现（内容顺序不变），只是不动。 */
export const enter = (f: number, at: number, _rise = 14, dur = 18): React.CSSProperties => {
  if (REDUCED_MOTION) return {opacity: f >= at ? 1 : 0};
  const p = interpolate(f, [at, at + dur], [0, 1], {...clamp, easing: Easing.linear});
  if (p <= 0) return {opacity: 0};
  // 落定后不再裁切：展开用的 clip-path 只服务于「左→右长出来」。落定态若还留着
  // inset(… 0% …)，元素盒外的部分（卡片偏移影、强调描边、柔影）会被齐边切掉，
  // 画面上就是缺了右边的描边框、硬边的阴影块。
  if (p >= 1) return {};
  // 展开中带上 --nv-grow，GlyphSnap（src/glyph-snap.tsx）据此把展开边退到字与字之间，
  // 不再把字切成半个。
  // 展开边扫过「盒宽 + REVEAL_BLEED」：盒外的偏移影 / 柔影随展开边一起长出来，落定那一帧不再突然冒出一截。
  const style: React.CSSProperties = {clipPath: revealClip(`calc(${((1 - p) * 100).toFixed(2)}% - ${(p * REVEAL_BLEED).toFixed(2)}px)`)};
  if (p < 1) (style as Record<string, string>)[GROW_VAR] = p.toFixed(4);
  return style;
};
/** 展开时长：clamp(字数 × 4, 12, 45) 帧；没字的按宽度 / 40。与 scripts/story_acts.py grow_dur() 同一公式。 */
export const growDur = (e: {text?: string; lines?: string[]; w: number; kind?: string}) => {
  const n = ((e.lines ?? []).join('') || e.text || '').length;
  if (e.kind === 'codeline') return Math.max(G.min, Math.min(G.codelineMax, n > 0 ? Math.round(n * G.codelinePerChar) : G.min));
  return Math.max(G.min, Math.min(G.max, n > 0 ? n * G.perChar : Math.round(e.w / 40)));
};

/** 关键词强调权重（0..1）：说到这个词时 8 帧升起，until 后 12 帧落下。 */
export const hiWeight = (shot: StoryShot, id: string, f: number) => {
  let w = 0;
  for (const k of shot.focus) {
    if (k.id !== id || k.sub) continue;
    const up = interpolate(f, [k.at - 2, k.at + 6], [0, 1], clamp);
    const down = interpolate(f, [k.until, k.until + 12], [1, 0], clamp);
    w = Math.max(w, Math.min(up, down));
  }
  return w;
};
/** 当前是否有别的元素被强调（用于把其余元素轻微压暗：同屏焦点 ≤3）。 */
const anyHi = (shot: StoryShot, f: number) => Math.max(0, ...shot.focus.filter((k) => !k.sub).map((k) => Math.min(interpolate(f, [k.at - 2, k.at + 6], [0, 1], clamp), interpolate(f, [k.until, k.until + 12], [1, 0], clamp))));

const Lines: React.FC<{lines?: string[]; text: string; size: number; lh?: number; color?: string; weight?: number; align?: string}> = ({lines, text, size, lh = 1.35, color = C.ink, weight = 400, align}) => {
  // 中文行高下限 1.42：汉字字形（含标点、括号）在高过 lineHeight 时会直接压到上一行。
  // 46px 中文在 lh=1.32 时上下行仍会互压，1.42（= 65.3px）起两行彻底分开。这里统一兜底，不在每个调用点记魔法数。
  // 行高下限与排版端 SAFE_LH（scripts/story_text.py）同读 src/contract.json——
  // 排版按更小的 lh 算框高 → 下一行压进上一行的行盒（OverlapGate 硬拦）。
  const safeLh = Math.max(lh, CONTRACT.SAFE_LH);
  return (
  <div style={{position: 'relative', fontSize: size, lineHeight: safeLh, color, fontWeight: weight, textAlign: (align as any) ?? 'left', whiteSpace: 'nowrap'}}>
    {(lines ?? [text]).map((l, i) => <div key={i}>{l}</div>)}
  </div>
  );
};

// ---------------------------------------------------------------- 手作皮肤的纸感变体
// 手账纸上，compare 的 panel / flow 的 node 若是「白卡片 + 圆角 + 2px 边框」，
// 一眼就是贴上去的 PPT 组件。纸上的东西应该是：一张裁下的纸、一条和纸胶带、两条淡彩，
// 勾边用墨而不是 UI 描边。只在手作皮肤（THEME.craft 存在）下换，flat / cel 保持原样。
// 纸卡、胶带、倾角与墨圈只属于手作媒介。flat / cel 也声明 craft（线稿色、字体、转场），
// 但那是能力配置，不是“手作”；两者必须分开判断，否则中立皮肤也会长出纸卡。
const HANDMADE_MEDIUM = isHandmadeMedium(THEME);
const SKIN = THEME.id;
const IS_CEL = SKIN === 'cel';
const IS_FLAT = SKIN === 'flat';
const IS_JOURNAL = SKIN === 'journal';
const IS_PAPERCUT = SKIN === 'papercut';
const IS_ARCHIVE = SKIN === 'archive';
/** 纸片倾角：由元素 id 确定性算出（±0.8°），同一元素每一帧都一样。 */
const tiltOf = (id: string) => {
  let h = 0;
  for (let i = 0; i < id.length; i++) h = (h * 31 + id.charCodeAt(i)) % 1000;
  return ((h / 1000) * 2 - 1) * 0.8;
};
const PAPERCUT_SHADOW = `${THEME.paperShadow(0)}, inset 0 0 0 6px ${C.paper}, inset 0 0 0 9px ${C.orange}, inset 0 0 0 13px ${C.paper}, inset 0 0 0 14px ${C.orange}`;
const CEL_BORDER = `4px solid ${C.ink}`;
const CEL_SHADOW = `8px 8px 0 ${C.ink}`;
const flatShadow = (color: string, offset = 6) => `${offset}px ${offset}px 0 ${color}`;
const paperCard: React.CSSProperties = HANDMADE_MEDIUM ? {
  background: C.paper,
  borderRadius: 2,
  border: IS_ARCHIVE ? '1.5px solid rgba(29,35,40,0.24)' : IS_PAPERCUT ? '1px solid rgba(60,20,10,0.16)' : '1px solid rgba(70,50,25,0.22)',
  boxShadow: IS_PAPERCUT ? PAPERCUT_SHADOW : THEME.paperShadow(0),
} : {
  background: C.paper,
  borderRadius: IS_CEL ? 4 : Math.max(16, THEME.aesthetic.paperRadius),
  border: IS_CEL ? CEL_BORDER : '2px solid rgba(28,32,36,0.12)',
  boxShadow: IS_CEL ? CEL_SHADOW : THEME.paperShadow(0),
};
/** 卡片内的非文字皮肤装饰（必须放在文本节点之前，不触碰门禁的文本收集）。 */
const CardTexture: React.FC = () =>
  IS_JOURNAL || IS_PAPERCUT ? <FibreOverlay opacity={IS_JOURNAL ? 0.44 : 0.30} /> : null;
const CelHalftone: React.FC<{color?: string}> = ({color = C.ink}) => (
  <svg width={72} height={46} viewBox="0 0 72 46" data-gate-allow="decor" aria-hidden
    style={{position: 'absolute', right: 12, bottom: 10, pointerEvents: 'none', opacity: 0.16}}>
    {[
      [58, 38, 3.6], [44, 38, 3.0], [30, 38, 2.3], [16, 38, 1.7],
      [58, 25, 3.0], [44, 25, 2.3], [30, 25, 1.7],
      [58, 13, 2.2], [44, 13, 1.6],
    ].map(([cx, cy, r], i) => <circle key={i} cx={cx} cy={cy} r={r} fill={color} />)}
  </svg>
);
const ArchiveTicks: React.FC<{color?: string}> = ({color = 'rgba(29,35,40,0.26)'}) => (
  <div aria-hidden style={{position: 'absolute', inset: 7, pointerEvents: 'none'}}>
    <div style={{position: 'absolute', left: 0, top: 0, width: 10, height: 10, borderLeft: `1.5px solid ${color}`, borderTop: `1.5px solid ${color}`}} />
    <div style={{position: 'absolute', right: 0, top: 0, width: 10, height: 10, borderRight: `1.5px solid ${color}`, borderTop: `1.5px solid ${color}`}} />
    <div style={{position: 'absolute', left: 0, bottom: 0, width: 10, height: 10, borderLeft: `1.5px solid ${color}`, borderBottom: `1.5px solid ${color}`}} />
    <div style={{position: 'absolute', right: 0, bottom: 0, width: 10, height: 10, borderRight: `1.5px solid ${color}`, borderBottom: `1.5px solid ${color}`}} />
  </div>
);
const PapercutCorners: React.FC<{color?: string}> = ({color = C.orange}) => (
  <div aria-hidden style={{position: 'absolute', inset: 0, pointerEvents: 'none', opacity: 0.45}}>
    <div style={{position: 'absolute', left: 22, bottom: 20, width: 8, height: 8, background: color, transform: 'rotate(45deg)'}} />
    <div style={{position: 'absolute', right: 22, bottom: 20, width: 8, height: 8, background: color, transform: 'rotate(45deg)'}} />
  </div>
);
const FlatQuoteMark: React.FC<{color?: string}> = ({color = C.blue}) => (
  <svg width={44} height={30} viewBox="0 0 44 30" data-gate-allow="decor" aria-hidden
    style={{position: 'absolute', right: 24, bottom: 18, pointerEvents: 'none', opacity: 0.14}}>
    <rect x={4} y={4} width={14} height={22} rx={7} fill={color} />
    <rect x={24} y={4} width={14} height={22} rx={7} fill={color} />
  </svg>
);
const JournalBrushRule: React.FC<{p: number; color: string; strokeWidth?: number; style?: React.CSSProperties}> = ({p, color, strokeWidth = 4, style}) => {
  if (p <= 0.001) return null;
  return (
    <svg viewBox="0 0 400 14" preserveAspectRatio="none" data-gate-allow="decor" aria-hidden
      style={{height: 14, overflow: 'visible', pointerEvents: 'none', ...style}}>
      <path d="M 2 8 Q 130 3, 260 10 T 398 7" fill="none" stroke={color} strokeWidth={strokeWidth} strokeLinecap="round"
        vectorEffect="non-scaling-stroke" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - Math.min(1, p)} opacity={0.82} />
    </svg>
  );
};
/** 胶带：贴在纸片左上角，按档案 / 剪纸 / 手账材质分形态。 */
const Tape: React.FC<{color: string}> = ({color}) => (
  <div style={{
    position: 'absolute', left: -20, top: -13, width: IS_ARCHIVE ? 88 : 104, height: IS_ARCHIVE ? 24 : 28,
    backgroundColor: IS_ARCHIVE ? 'rgba(205,214,222,0.72)' : IS_PAPERCUT ? 'rgba(236,220,190,0.68)' : color,
    backgroundImage: 'linear-gradient(112deg, rgba(255,255,255,0.28) 0%, transparent 48%, rgba(70,50,25,0.08) 100%)',
    opacity: IS_PAPERCUT ? 0.65 : 0.80,
    transform: IS_ARCHIVE ? 'rotate(-1.5deg)' : IS_PAPERCUT ? 'rotate(-2deg)' : 'rotate(-3.5deg)',
    pointerEvents: 'none',
    boxShadow: '0 1px 3px rgba(70,50,25,0.18), inset 0 1px 0 rgba(255,255,255,0.34)',
    clipPath: IS_JOURNAL
      ? 'polygon(0 7%,5% 0,10% 8%,15% 0,85% 0,90% 8%,95% 0,100% 7%,100% 93%,95% 100%,90% 92%,85% 100%,15% 100%,10% 92%,5% 100%,0 93%)'
      : undefined,
  }} />
);
/** 纸片与分镜上的强调外框（按皮肤区分漫画硬线 / 手作墨线 / 扁平柔影）。 */
const InkFrame: React.FC<{w: number; t?: string; pad?: number; rad?: number}> = ({w, t, pad = 10, rad}) => {
  if (w <= 0.01) return null;
  const r = rad ?? (IS_PAPERCUT ? 0 : HANDMADE_MEDIUM ? 2 : IS_CEL ? 6 : THEME.aesthetic.paperRadius + pad);
  const tt = tone(t);
  return <div style={{
    position: 'absolute', inset: -pad, borderRadius: r, opacity: w, pointerEvents: 'none', boxSizing: 'border-box',
    border: IS_CEL ? `3.5px solid ${tt.fill}` : IS_ARCHIVE ? `2px solid ${tt.fill}` : `2.5px solid ${HANDMADE_MEDIUM ? tt.ink : tt.fill}`,
    boxShadow: IS_CEL ? `0 0 0 3px ${C.gold}` : HANDMADE_MEDIUM ? 'none' : `0 10px 28px rgba(0,0,0,${0.12 * w})`,
  }} />;
};

/** 组件皮肤下的强调框（配合镜头推近）。 */
const HiBox: React.FC<{w: number; t?: string; pad?: number; radius?: number}> = ({w, t, pad = 10, radius = 14}) => {
  if (w <= 0.01) return null;
  const tt = tone(t);
  const r = IS_PAPERCUT ? 0 : IS_ARCHIVE ? 2 : IS_CEL ? 5 : IS_JOURNAL ? 2 : radius;
  return <div style={{
    position: 'absolute', inset: -pad, borderRadius: r, opacity: w, boxSizing: 'border-box', pointerEvents: 'none',
    border: IS_CEL ? `3px solid ${tt.fill}` : `2px solid ${tt.fill}`,
    boxShadow: IS_CEL ? `0 0 0 3px ${C.gold}` : HANDMADE_MEDIUM ? 'none' : `0 0 0 4px ${tt.light}, 0 2px 6px rgba(20,25,30,${0.06 * w}), 0 10px 28px rgba(20,25,30,${0.11 * w})`,
  }} />;
};

const Box: React.FC<{e: Elem; f: number; dim: number; style?: React.CSSProperties; children: React.ReactNode; rise?: number}> = ({e, f, dim, style, children, rise}) => (
  <div data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, width: e.w, height: e.h, ...enter(f, e.at, rise, (e as any).reveal ? 1 : ((e as any).dur ?? growDur(e))), ...style}}>
    <div style={{position: 'absolute', inset: 0, opacity: dim}}>{children}</div>
  </div>
);

/** 逐字呈现：把一行字按字符切开，按帧一个个放出来。
 *
 * 为什么不是整块淡入：整块出现等于「这一句是一张图」，观众要等它浮上来才读；
 * 逐字出现是「这句话正在被写」，读到哪跟到哪。而且它天然把节奏锁在旁白上——
 * 一旦说得快，字也出得快，不需要另配一套时间轴。
 *
 * mode：type = 打字机（只显形，不动）；slide = 从上方滑下（位移 0.55em，6 帧落定）。
 * dur 是本句可用的帧数，per = dur / 字数，最慢 3 帧/字、最快 0.6 帧/字。
 */
const RevealText: React.FC<{lines: string[]; size: number; lh: number; color: string; weight: number;
  align?: string; f: number; at: number; dur: number; mode: 'type' | 'slide'}> = ({lines, size, lh, color, weight, align, f, at, dur, mode}) => {
  const chars = lines.reduce((n, l) => n + [...l].length, 0) || 1;
  const per = Math.max(0.6, Math.min(3, (dur || chars * 1.5) / chars));
  let k = 0;
  return (
    <div style={{position: 'relative', fontSize: size, lineHeight: Math.max(lh, CONTRACT.SAFE_LH), color, fontWeight: weight,
      textAlign: (align as any) ?? 'left', whiteSpace: 'nowrap'}}>
      {lines.map((l, i) => (
        <div key={i}>
          {[...l].map((ch) => {
            const q = (f - (at + k * per)) / (mode === 'slide' ? 6 : 1.2);
            k += 1;
            // reduced-motion：不逐字显现，整句一起到位（内容顺序不变，只是不动）
            const o = REDUCED_MOTION ? (f >= at ? 1 : 0) : Math.max(0, Math.min(1, q));
            if (o <= 0) return <span key={`${i}-${k}`} style={{opacity: 0}}>{ch}</span>;
            return <span key={`${i}-${k}`} style={{display: 'inline-block', opacity: mode === 'type' ? 1 : o,
              transform: mode === 'slide' ? `translateY(${(1 - Math.min(1, Math.max(0, q))) * -0.55}em)` : undefined}}>{ch}</span>;
          })}
        </div>
      ))}
    </div>
  );
};

/** 手划下划线：跟着旁白起笔，从第一个字划到最后一个字。
 *  纸上的强调是笔的动作（划、圈、加墨），不是相机的动作（放大）。
 *  讲到那一句时才起笔，之后常驻——不做来回跳，那是空动。 */
const InkRule: React.FC<{f: number; at: number; w: number; y: number; color: string}> = ({f, at, w, y, color}) => {
  const p = REDUCED_MOTION ? (f >= at ? 1 : 0) : interpolate(f, [at, at + 9], [0, 1], clamp);
  if (p <= 0) return null;
  const L = Math.max(24, w + 6);
  return (
    <svg width={L + 10} height={18} style={{position: 'absolute', left: -3, top: y, overflow: 'visible', pointerEvents: 'none'}} aria-hidden>
      <path d={`M2 8 C ${L * 0.28} 4, ${L * 0.62} 12, ${L} 6`} stroke={color} strokeWidth={4} fill="none"
        strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} opacity={0.85} />
    </svg>
  );
};

// ⚠ 泛型族（monospace）必须排在最后：CSS 里泛型族之后的名字会被整条忽略。
// 旧值 `…,monospace,Kai` 于是让 Kai 从未参与回退——Linux 渲染机上 Consolas/Menlo 都不在，
// monospace 落到 DejaVu Sans Mono（无 CJK 字面），代码注释里的中文就成了豆腐块。
const CODE_FONT = "'JetBrains Mono','DejaVu Sans Mono',Consolas,Menlo,Kai,monospace";
/** 代码行着色：整段交给 Shiki 按 codebox 的 lang 切词（多行字符串 / 注释跨行也对），取本行；不认识的语言为纯墨色。 */
const codeTokens = (shot: StoryShot, e: Elem) =>
  highlightTokens(shot.elements.filter((x) => x.kind === 'codeline').map((x) => x.text).join('\n'), shot.elements.find((x) => x.kind === 'codebox')?.lang ?? '')[(e.n ?? 1) - 1] ?? [];

/** 流程节点的步骤序号（五套皮肤各有辨识度），总高严格匹配 lay_flow 的 badge_h。 */
const StepBadge: React.FC<{n: number; size: number; hot: boolean}> = ({n, size, hot}) => {
  const num = String(n).padStart(2, '0');
  const h = Math.round(size * CONTRACT.SAFE_LH);
  const tagFont = Math.max(24, Math.round(size * 0.70));
  if (IS_CEL) {
    return (
      <div style={{display: 'flex', alignItems: 'center', gap: 12, height: h, marginBottom: 10, whiteSpace: 'nowrap'}}>
        <span style={{display: 'inline-block', padding: '5px 12px', borderRadius: 3, background: hot ? C.orangeInk : C.gold,
          border: `2.5px solid ${C.ink}`, boxShadow: `3px 3px 0 ${C.ink}`, color: hot ? C.white : C.ink,
          fontSize: tagFont, lineHeight: 1, fontWeight: 700, fontFamily: 'Clash,Space,Kai', fontVariantNumeric: 'tabular-nums'}}>{num}</span>
        <span style={{width: 28, height: 4, background: hot ? C.orange : C.ink}} />
      </div>
    );
  }
  if (IS_PAPERCUT) {
    return (
      <div style={{display: 'flex', alignItems: 'center', gap: 12, height: h, marginBottom: 10, whiteSpace: 'nowrap'}}>
        <span style={{display: 'inline-block', padding: '5px 11px', borderRadius: 0, background: hot ? C.orangeInk : C.blueInk,
          color: C.white, fontSize: tagFont, lineHeight: 1, fontWeight: 700, fontFamily: 'NotoSerifSC,Kai', fontVariantNumeric: 'tabular-nums'}}>{num}</span>
        <span style={{width: 28, height: 2, background: hot ? C.orange : C.blue}} />
      </div>
    );
  }
  if (IS_ARCHIVE) {
    return (
      <div style={{display: 'flex', alignItems: 'center', gap: 12, height: h, marginBottom: 10, fontSize: Math.round(size * 0.88),
        lineHeight: 1, fontWeight: 700, color: hot ? C.orangeInk : C.blueInk, fontFamily: 'Space,Kai', fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap'}}>
        <span>{num}</span>
        <span style={{width: 40, height: 2, background: hot ? C.orange : C.lineBlue}} />
      </div>
    );
  }
  if (IS_JOURNAL) {
    return (
      <div style={{display: 'flex', alignItems: 'center', gap: 12, height: h, marginBottom: 10, fontSize: size,
        lineHeight: 1, fontWeight: 700, color: hot ? C.orangeInk : C.blueInk, fontFamily: 'Kai', fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap'}}>
        <span style={{position: 'relative', display: 'inline-block'}}>
          {num}
          <JournalBrushRule p={1} color={hot ? C.orange : C.blue} strokeWidth={3} style={{position: 'absolute', left: -2, right: -4, bottom: -10, width: 'calc(100% + 6px)'}} />
        </span>
      </div>
    );
  }
  return (
    <div style={{display: 'flex', alignItems: 'center', gap: 12, height: h, marginBottom: 10, whiteSpace: 'nowrap'}}>
      <span style={{display: 'inline-block', padding: '5px 14px', borderRadius: 999, background: hot ? C.orangeLight : C.blueLight,
        color: hot ? C.orangeInk : C.blueInk, fontSize: tagFont, lineHeight: 1, fontWeight: 700, fontFamily: 'Clash,Space,Kai', fontVariantNumeric: 'tabular-nums'}}>{num}</span>
      <span style={{width: 28, height: 4, borderRadius: 2, background: hot ? C.orange : C.lineBlue}} />
    </div>
  );
};

/** 柱状图共享 X 轴基线与微淡水平参考线（放在所有柱子下层，标记为装饰不触碰文本门禁）。 */
const BarsBackdrop: React.FC<{bars: Elem[]; f: number}> = ({bars, f}) => {
  if (!bars.length) return null;
  const minX = Math.min(...bars.map((b) => Number(b.barX))) - 34;
  const maxX = Math.max(...bars.map((b) => Number(b.barX) + Number(b.barW))) + 34;
  const baseY = Math.max(...bars.map((b) => Number(b.base ?? (b.y + b.h - (b.foot ?? 52)))));
  const topY = Math.min(...bars.map((b) => Number(b.base ?? (b.y + b.h - (b.foot ?? 52))) - Number(b.barH)));
  const span = Math.max(40, maxX - minX);
  const plotH = Math.max(80, baseY - topY);
  const minAt = Math.min(...bars.map((b) => b.at));
  const p = REDUCED_MOTION ? (f >= minAt ? 1 : 0) : drawOn(f, minAt, 16);
  if (p <= 0) return null;
  const axisColor = IS_CEL ? C.ink : IS_PAPERCUT ? C.orange : IS_JOURNAL ? C.ink : C.line;
  const axisW = IS_CEL ? 3.5 : IS_ARCHIVE ? 1.5 : 2;
  return (
    <svg x={minX} y={topY - 8} width={span} height={plotH + 16} viewBox={`0 0 ${span} ${plotH + 16}`}
      data-gate-allow="decor" aria-hidden style={{position: 'absolute', left: minX, top: topY - 8, pointerEvents: 'none', overflow: 'visible'}}>
      {[0.33, 0.66, 1].map((r, i) => {
        const gy = Math.round(plotH + 8 - plotH * r);
        return <line key={i} x1={0} y1={gy} x2={span * p} y2={gy} stroke={C.line} strokeWidth={1}
          strokeDasharray={IS_CEL ? '8 6' : '5 6'} opacity={IS_ARCHIVE ? 0.24 : 0.16} />;
      })}
      {IS_JOURNAL
        ? <path d={`M 0 ${plotH + 8} Q ${span * 0.5} ${plotH + 11}, ${span} ${plotH + 7}`} fill="none" stroke={axisColor} strokeWidth={2.5}
            strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} opacity={0.55} />
        : <line x1={0} y1={plotH + 8} x2={span * p} y2={plotH + 8} stroke={axisColor} strokeWidth={axisW} strokeLinecap={IS_CEL || IS_PAPERCUT ? 'square' : 'round'} />}
    </svg>
  );
};

const ElemView: React.FC<{e: Elem; f: number; shot: StoryShot; all: Elem[]}> = ({e, f, shot}) => {
  const w = hiWeight(shot, e.id, f);
  const others = anyHi(shot, f);
  const dim = e.kind === 'codebox' || e.kind === 'media' ? 1 : 1 - 0.32 * Math.max(0, others - w);
  const tt = tone(e.tone);
  const bold = w > 0.5 ? 700 : undefined;
  switch (e.kind) {
    case 'text': {
      const color = e.role === 'muted' ? C.muted : C.ink;
      const weight = e.role === 'display' || e.role === 'title' ? 700 : e.role === 'accent' ? 700 : 400;
      const mk = (e as any).mark;
      const rv = (e as any).reveal;
      const body = rv === 'type' || rv === 'slide'
        ? <RevealText lines={e.lines ?? [e.text]} size={e.size} lh={e.lh ?? 1.35} color={e.role === 'accent' ? C.orangeInk : color}
            weight={bold ?? weight} align={e.align} f={f} at={(e as any).revealAt ?? e.at} dur={(e as any).revealDur ?? 30} mode={rv} />
        : <Lines lines={e.lines} text={e.text} size={e.size} lh={e.lh} color={e.role === 'accent' ? C.orangeInk : color} weight={bold ?? weight} align={e.align} />;
      return <Box e={e} f={f} dim={dim} rise={shot.layout === 'statement' ? 0 : 14}><HiBox w={w} />{body}
        {typeof mk === 'number' && <InkRule f={f} at={mk} w={e.w} y={e.h - 2} color={C.orangeInk} />}
      </Box>;
    }
    case 'card': case 'note': case 'quote': {
      const isTerm = e.id === 'term';
      const isNote = e.kind === 'note';
      const isQuote = e.kind === 'quote';
      const isStatement = shot.layout === 'statement' && e.kind === 'card';
      const accentColor = isNote ? C.orange : isQuote ? C.mutedBar : C.blue;
      const line1End = Math.max(e.at + 75, shot.lineEnds[0] ?? (e.at + 90));
      const railP = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : interpolate(f, [e.at, Math.max(e.at + 36, Math.round(line1End * 0.65))], [0, 1], clamp);
      const sweepP = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : interpolate(f, [e.at, line1End], [0, 1], clamp);
      const padX = e.pad ?? (isNote ? 22 : 28);
      const padTop = e.padY ?? (isNote ? 20 : padX);
      const cardLines = e.lines && e.lines.length > 0 ? e.lines : [e.text];
      const bg = isQuote ? (IS_FLAT ? 'rgba(28,32,36,0.035)' : IS_CEL ? C.paperBase : 'transparent')
        : isTerm ? (IS_FLAT ? C.skyTint : IS_CEL ? C.paperBase : C.paperWarm)
        : isNote && (IS_FLAT || IS_ARCHIVE || IS_JOURNAL) ? C.paperWarm : C.paper;
      const boxShadow = isQuote ? 'none'
        : IS_FLAT ? flatShadow(isNote ? C.orange : C.blue, isNote ? 5 : 6)
        : paperCard.boxShadow;
      const showBottomSweep = e.kind === 'card' && !isTerm && !IS_ARCHIVE && !IS_PAPERCUT && sweepP > 0.001;
      return <Box e={e} f={f} dim={dim}>
        <HiBox w={w} pad={4} radius={THEME.aesthetic.paperRadius + 4} />
        <div style={{...paperCard, position: 'absolute', top: 0, bottom: 0, left: 0, right: 0,
          background: bg,
          borderRadius: IS_PAPERCUT ? 0 : isQuote && IS_FLAT ? 12 : paperCard.borderRadius,
          border: isQuote ? 'none' : paperCard.border,
          boxShadow,
          paddingLeft: padX, paddingRight: padX, paddingTop: padTop, paddingBottom: isNote ? 20 : padX, boxSizing: 'border-box', overflow: 'hidden'}}>
          {!isQuote && <CardTexture />}
          {/* 顶部/左侧皮肤语义装饰（全部置于文本之前） */}
          {IS_CEL && !isQuote && !isNote && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 8, background: isTerm ? C.gold : accentColor, borderBottom: `2.5px solid ${C.ink}`}} />}
          {IS_CEL && isNote && <div aria-hidden style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 10, background: C.gold, borderRight: `2.5px solid ${C.ink}`}} />}
          {IS_CEL && !isQuote && <CelHalftone />}
          {IS_FLAT && e.kind === 'card' && isTerm && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 6, background: C.blue}} />}
          {IS_FLAT && (!isTerm || isQuote) && <div aria-hidden style={{position: 'absolute', left: isNote ? 0 : 10, top: isNote ? 0 : 14, width: isNote ? 7 : 5, height: isNote ? `${(railP * 100).toFixed(1)}%` : `calc(${(railP * 100).toFixed(1)}% - 28px)`, minHeight: isNote ? undefined : 0, borderRadius: isNote ? 0 : 3, background: isQuote ? C.blue : accentColor, opacity: isQuote ? 0.55 : 0.9}} />}
          {IS_JOURNAL && !isQuote && <div aria-hidden style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 28, background: `linear-gradient(90deg, ${isNote ? C.orangeLight : C.blueLight}, transparent)`, pointerEvents: 'none'}} />}
          {IS_JOURNAL && (isNote || isQuote) && <div aria-hidden style={{position: 'absolute', left: 0, top: isQuote ? 6 : 0, bottom: isQuote ? 6 : 0, width: 3.5, background: isQuote ? C.ink : C.orange, opacity: isQuote ? 0.45 : 0.85}} />}
          {IS_PAPERCUT && !isQuote && <PapercutCorners />}
          {IS_PAPERCUT && isNote && <div aria-hidden style={{position: 'absolute', left: 16, top: 18, bottom: 18, width: 3, background: C.orange, opacity: 0.78}} />}
          {IS_PAPERCUT && isQuote && <div aria-hidden style={{position: 'absolute', left: 0, top: 8, bottom: 8, width: 4, background: C.orange}} />}
          {IS_ARCHIVE && e.kind === 'card' && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 3, background: isTerm ? C.orange : C.blue}} />}
          {IS_ARCHIVE && e.kind === 'card' && <ArchiveTicks />}
          {IS_ARCHIVE && isNote && <div aria-hidden style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 3, background: C.orange}} />}
          {IS_ARCHIVE && isQuote && <div aria-hidden style={{position: 'absolute', left: 0, top: 6, bottom: 6, width: 4, borderLeft: `2px solid ${C.blue}`, borderRight: `1px solid ${C.blue}`, opacity: 0.6}} />}
          {IS_FLAT && isStatement && <FlatQuoteMark color={accentColor} />}
          {IS_PAPERCUT && isStatement && <div aria-hidden style={{position: 'absolute', left: padX, right: padX, bottom: 22, height: 2, background: C.orange, opacity: 0.35}} />}
          {/* 逐行显现 */}
          <div style={{position: 'relative', display: 'flex', flexDirection: 'column', gap: 4}}>
            {cardLines.map((ln, li) => {
              const lnAt = li === 0 ? e.at : Math.min(e.at + li * 12, (shot.lines[li] ?? (e.at + li * 16)));
              const lp = REDUCED_MOTION ? (f >= lnAt ? 1 : 0) : interpolate(f, [lnAt, lnAt + 14], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
              const riseY = REDUCED_MOTION ? 0 : (1 - lp) * 14;
              return <div key={li} style={{opacity: lp, transform: `translateY(${riseY.toFixed(1)}px)`}}>
                <Lines lines={[ln]} text={ln} size={e.size} lh={e.lh} color={isQuote ? C.muted : C.ink} weight={bold ?? (e.role === 'display' ? 700 : undefined)} align={e.align} />
              </div>;
            })}
          </div>
          {/* 节拍同步进度线：journal 用手绘笔触，cel/flat 用克制细轨 */}
          {showBottomSweep && (IS_JOURNAL
            ? <JournalBrushRule p={sweepP} color={accentColor} strokeWidth={3.5} style={{position: 'absolute', left: padX, right: padX, bottom: 14, width: `calc(100% - ${padX * 2}px)`}} />
            : <div style={{position: 'absolute', left: padX, right: padX, bottom: 16, height: IS_CEL ? 6 : 4, background: IS_CEL ? 'rgba(17,17,17,0.12)' : 'rgba(28,32,36,0.08)', border: IS_CEL ? `1.5px solid ${C.ink}` : undefined, borderRadius: IS_CEL ? 1 : 2, overflow: 'hidden'}}>
                <div style={{width: `${(sweepP * 100).toFixed(1)}%`, height: '100%', background: accentColor, borderRadius: IS_CEL ? 0 : 2}} />
              </div>
          )}
        </div>
      </Box>;
    }
    case 'number': {
      const barP = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : interpolate(f, [e.at + 4, e.at + 34], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
      const barW = Math.max(320, Math.min(820, e.w));
      return <div data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, opacity: dim, ...enter(f, e.at, 0, Math.max(G.min, Math.min(G.max, `${e.prefix ?? ''}${e.value}${e.unit ?? ''}`.length * G.perChar)))}}>
        <KineticNumber f={f} at={e.at} from={e.from_ ?? 0} to={e.value} decimals={e.decimals} prefix={e.prefix} suffix={e.unit} size={e.size} color={tt.fill} ink={tt.ink} dur={26} bar={false} numShadow={IS_CEL ? '4px 4px 0 rgba(17,17,17,0.14)' : undefined} />
        {IS_JOURNAL ? (
          <div style={{marginTop: 12, width: barW, height: 14}}>
            <JournalBrushRule p={barP} color={tt.fill} strokeWidth={5} style={{width: barW}} />
          </div>
        ) : IS_CEL ? (
          <div style={{marginTop: 12, width: barW, height: 14, borderRadius: 2, border: `3px solid ${C.ink}`, boxShadow: `4px 4px 0 ${C.ink}`, background: C.paper, overflow: 'hidden'}}>
            <div style={{width: `${(barP * 100).toFixed(1)}%`, height: '100%', background: tt.fill}} />
          </div>
        ) : IS_PAPERCUT ? (
          <div style={{marginTop: 14, width: barW}}>
            <div style={{width: `${(barP * 100).toFixed(1)}%`, height: 6, background: tt.fill}} />
            <div style={{marginTop: 3, width: `${(barP * 100).toFixed(1)}%`, height: 2, background: tt.fill, opacity: 0.45}} />
          </div>
        ) : IS_ARCHIVE ? (
          <div style={{position: 'relative', marginTop: 14, width: barW, height: 12}}>
            <div style={{position: 'absolute', left: 0, right: 0, top: 4, height: 2, background: 'rgba(29,35,40,0.16)'}} />
            <div style={{position: 'absolute', left: 0, top: 3, width: `${(barP * 100).toFixed(1)}%`, height: 4, background: tt.fill}} />
            {[0, 0.5, 1].map((t, i) => <div key={i} style={{position: 'absolute', left: `calc(${t * 100}% - 1px)`, top: 0, width: 1.5, height: 10, background: 'rgba(29,35,40,0.40)'}} />)}
          </div>
        ) : (
          <div style={{marginTop: 12, width: barW, height: 10, borderRadius: 5, background: C.gaugeTrack, overflow: 'hidden'}}>
            <div style={{width: `${(barP * 100).toFixed(1)}%`, height: '100%', background: tt.fill, borderRadius: 5}} />
          </div>
        )}
      </div>;
    }
    case 'bar': {
      const g = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : interpolate(f, [e.at + e.idx * 4, e.at + e.idx * 4 + 24], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
      const hot = e.hot || w > 0.3;
      const lx = e.barX - e.x;
      const foot = (e as any).foot ?? 52;
      const barRad = IS_PAPERCUT ? '0px' : IS_ARCHIVE || IS_JOURNAL ? '2px 2px 0 0' : IS_CEL ? '4px 4px 0 0' : '10px 10px 0 0';
      const barBg = hot ? C.orange : (IS_CEL || IS_PAPERCUT || IS_JOURNAL || IS_ARCHIVE ? C.blue : C.lineBlue);
      const barGrad = IS_FLAT
        ? (hot ? 'linear-gradient(180deg, rgba(255,255,255,0.24) 0%, transparent 45%, rgba(0,0,0,0.08) 100%)'
          : 'linear-gradient(180deg, rgba(255,255,255,0.22) 0%, transparent 65%)')
        : undefined;
      const papercutInset = IS_PAPERCUT && hot && e.barH >= 36 && e.barW >= 36
        ? `, inset 0 0 0 4px ${C.orange}, inset 0 0 0 6px ${C.paper}` : '';
      return <div data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, width: e.w, height: e.h, opacity: dim, ...enter(f, e.at, 0, 12)}}>
        {w > 0.01 && <div style={{position: 'absolute', left: lx - 4, width: e.barW + 8, bottom: foot - 2, height: e.barH + 6, borderRadius: barRad, pointerEvents: 'none', opacity: w, boxSizing: 'border-box',
          border: IS_CEL ? `3px solid ${C.gold}` : `2.5px solid ${C.orange}`,
          boxShadow: IS_CEL ? 'none' : HANDMADE_MEDIUM ? 'none' : `0 0 0 4px ${C.orangeLight}`}} />}
        <div style={{
          position: 'absolute', left: lx, width: e.barW, bottom: foot, height: e.barH, overflow: IS_CEL ? 'hidden' : undefined,
          clipPath: g < 0.999 ? `inset(${((1 - g) * 100).toFixed(2)}% -8px 0 -4px)` : undefined,
          backgroundColor: barBg, backgroundImage: barGrad,
          opacity: !hot && (IS_JOURNAL || IS_ARCHIVE) ? 0.78 : IS_JOURNAL ? 0.88 : 1,
          border: IS_CEL ? `3px solid ${C.ink}` : IS_JOURNAL ? `1.5px solid ${hot ? C.orangeInk : C.blueInk}` : undefined,
          borderBottom: IS_CEL ? 'none' : undefined,
          boxShadow: IS_CEL ? `5px 0 0 ${C.ink}` : IS_PAPERCUT ? `2px 0 0 rgba(60,20,10,0.20)${papercutInset}` : IS_FLAT && hot ? '0 6px 18px rgba(229,77,46,0.28), inset 0 2px 0 rgba(255,255,255,0.35)' : undefined,
          borderRadius: barRad,
        }}>
          {IS_CEL && hot && <div aria-hidden style={{position: 'absolute', inset: 0, pointerEvents: 'none', opacity: 0.14,
            backgroundImage: `repeating-linear-gradient(-45deg, ${C.ink} 0px, ${C.ink} 3px, transparent 3px, transparent 11px)`}} />}
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, bottom: foot + e.barH + 8, transform: `translateY(${(e.barH * (1 - g)).toFixed(2)}px)`, textAlign: 'center', fontSize: e.size, fontWeight: 700, opacity: g, fontFamily: 'Space,Kai', fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap'}}>
          <span style={{
            display: 'inline-block', padding: hot ? '1px 10px' : undefined,
            borderRadius: hot ? (IS_PAPERCUT ? 0 : IS_CEL ? 3 : 999) : undefined,
            background: hot ? (IS_CEL ? C.gold : IS_FLAT ? C.orangeLight : undefined) : undefined,
            border: hot && IS_CEL ? `2px solid ${C.ink}` : undefined,
            color: hot ? (IS_CEL ? C.ink : C.orangeInk) : C.ink,
          }}>{e.valueText}</span>
        </div>
        <div style={{position: 'absolute', left: 0, right: 0, bottom: 4, textAlign: 'center', fontSize: e.size, color: C.ink, fontWeight: bold ?? (hot ? 700 : 400), whiteSpace: 'nowrap'}}>{e.text}</div>
      </div>;
    }
    case 'codebox': {
      const langSize = Math.max(16, Math.round(Math.min(e.size, CONTRACT.CODE_TITLE_MAX_PX) * 0.62));
      const boxRadius = IS_PAPERCUT ? 0 : IS_ARCHIVE || IS_JOURNAL ? 2 : IS_CEL ? 4 : THEME.aesthetic.paperRadius;
      const boxBorder = IS_CEL ? CEL_BORDER : IS_PAPERCUT ? `2px solid ${C.orange}` : IS_ARCHIVE ? '1.5px solid rgba(29,35,40,0.26)' : IS_JOURNAL ? '1px solid rgba(70,50,25,0.24)' : '2px solid rgba(28,32,36,0.12)';
      const boxShadow = IS_CEL ? CEL_SHADOW : IS_FLAT ? flatShadow(C.blue, 6) : THEME.paperShadow(0);
      return <Box e={e} f={f} dim={1} rise={10}>
        <div style={{position: 'absolute', inset: 0, background: C.paper, border: boxBorder, borderRadius: boxRadius, overflow: 'hidden', boxShadow}}>
          <CardTexture />
          <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 76, background: C.paperWarm,
            borderBottom: IS_CEL ? `3px solid ${C.ink}` : IS_PAPERCUT ? `1.5px solid ${C.orange}` : '1px solid rgba(28,32,36,0.12)'}} />
          {IS_ARCHIVE && <ArchiveTicks />}
        </div>
        <div style={{position: 'absolute', left: 24, right: 24, top: 0, height: 76, display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 16}}>
          <div style={{display: 'flex', alignItems: 'center', gap: 10, minWidth: 0}}>
            {(IS_FLAT || IS_CEL) && [C.orange, C.gold, IS_CEL ? C.blue : C.green].map((dc, i) => (
              <span key={i} aria-hidden style={{width: 12, height: 12, borderRadius: 6, background: dc, flexShrink: 0, border: IS_CEL ? `2px solid ${C.ink}` : undefined}} />
            ))}
            {IS_ARCHIVE && <span aria-hidden style={{width: 10, height: 10, background: C.orange, flexShrink: 0}} />}
            {IS_PAPERCUT && <span aria-hidden style={{width: 10, height: 10, background: C.orange, transform: 'rotate(45deg)', flexShrink: 0}} />}
            {IS_JOURNAL && <span aria-hidden style={{width: 16, height: 3, borderRadius: 2, background: C.orangeInk, opacity: 0.8, flexShrink: 0}} />}
            <span style={{fontSize: Math.min(e.size, CONTRACT.CODE_TITLE_MAX_PX), color: IS_CEL ? C.ink : C.muted, fontWeight: IS_CEL ? 700 : 500,
              fontFamily: IS_JOURNAL ? 'Kai' : 'Space,Kai', letterSpacing: 0.3, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', marginLeft: 4}}>{e.text}</span>
          </div>
          {e.lang && (
            <span style={{
              flexShrink: 0, fontSize: langSize, fontWeight: 700, whiteSpace: 'nowrap', letterSpacing: 0.4,
              fontFamily: IS_PAPERCUT ? 'NotoSerifSC,Kai' : IS_JOURNAL ? 'Kai' : 'Space,Kai',
              padding: IS_JOURNAL ? '2px 4px' : '3px 13px',
              borderRadius: IS_PAPERCUT ? 0 : IS_CEL ? 3 : IS_ARCHIVE ? 2 : 999,
              background: IS_CEL ? C.gold : IS_FLAT ? C.blueLight : IS_ARCHIVE ? C.paper : 'transparent',
              color: IS_CEL ? C.ink : IS_PAPERCUT ? C.orangeInk : IS_ARCHIVE ? C.muted : C.blueInk,
              border: IS_CEL ? `2.5px solid ${C.ink}` : IS_PAPERCUT ? `1.5px solid ${C.orange}` : IS_ARCHIVE ? '1.5px solid rgba(29,35,40,0.28)' : IS_JOURNAL ? undefined : undefined,
              borderBottom: IS_JOURNAL ? `2px solid ${C.lineBlue}` : undefined,
              boxShadow: IS_CEL ? `3px 3px 0 ${C.ink}` : undefined,
            }}>{e.lang}</span>
          )}
        </div>
      </Box>;
    }
    case 'codeline': {
      // 代码行和别的文字一样左→右展开，时长取排程写进来的 dur（不再自己定 8 帧淡入）
      return <div data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, width: e.w, height: e.h, opacity: dim, ...enter(f, e.at, 0, (e as any).dur ?? growDur(e))}}>
        {w > 0.01 && <div aria-hidden style={{
          position: 'absolute', left: -16, right: -16, top: -2, bottom: -2, pointerEvents: 'none', opacity: w,
          borderRadius: IS_PAPERCUT || IS_ARCHIVE ? 0 : IS_CEL ? 3 : 8,
          background: IS_CEL ? 'rgba(255,230,41,0.34)' : C.orangeLight,
          border: IS_CEL ? `2px solid ${C.ink}` : undefined,
          borderLeft: IS_CEL ? `6px solid ${C.orange}` : `4px solid ${IS_JOURNAL ? C.orangeInk : C.orange}`,
          borderTop: IS_ARCHIVE ? '1px solid rgba(224,72,31,0.25)' : undefined,
          borderBottom: IS_ARCHIVE ? '1px solid rgba(224,72,31,0.25)' : undefined,
        }} />}
        <div style={{position: 'relative', fontFamily: CODE_FONT, fontSize: e.size, lineHeight: `${e.h}px`, whiteSpace: 'pre'}}>
          {codeTokens(shot, e).map((t, i) => (
            <span key={i} style={{color: t.color, fontWeight: w > 0.5 ? 700 : (t.bold ? 700 : 400), fontStyle: t.italic ? 'italic' : 'normal'}}>{t.content}</span>
          ))}
        </div>
      </div>;
    }
    case 'panel': {
      const morph = e.morphTo ? STORY_AFTER(shot) : null;
      const outP = morph ? interpolate(f, [morph.at, morph.at + 16], [1, 0], clamp) : 1;
      const isAfter = !!e.morph;
      const op = isAfter ? interpolate(f, [e.at, e.at + 16], [0, 1], clamp) : outP;
      const t2 = tone(e.tone);
      const countAt = REDUCED_MOTION ? e.at + 18 : f;
      const num = e.value != null ? countUp(countAt, e.at, Number(e.value), {dur: 18, decimals: e.decimals ?? 0}) : null;
      const en = enter(f, e.at, 14);
      // enter() 入场后只返回 {clipPath}、不带 opacity：此时按 1 计，保证 opacity 永远是有限数。
      // NaN 会被浏览器拒收并保留上一帧的值，画面就取决于之前渲过哪些帧（still 与连续渲不一致）。
      const enOp = typeof en.opacity === 'number' ? en.opacity : 1;
      const padTop = (HANDMADE_MEDIUM ? 30 : 26) + (e.padY ?? 0);
      return <div data-auto-el={e.id} {...(isAfter || e.morphTo ? {'data-gate-allow': 'morph'} : {})} style={{position: 'absolute', left: e.x, top: e.y, width: e.w, height: e.h, transform: `${en.transform ?? ''} rotate(${HANDMADE_MEDIUM && !isAfter ? tiltOf(e.id) : 0}deg)`, opacity: Math.min(enOp, op) * dim}}>
        <InkFrame w={w} pad={4} t={e.tone} />
        <div style={{...paperCard, position: 'absolute', top: 0, bottom: 0, left: 0, right: 0,
          borderRadius: IS_PAPERCUT ? 0 : paperCard.borderRadius,
          boxShadow: IS_FLAT ? flatShadow(t2.fill, 6) : paperCard.boxShadow,
          padding: HANDMADE_MEDIUM ? '30px 34px' : '26px 34px', paddingTop: padTop, boxSizing: 'border-box'}}>
          <div aria-hidden style={{position: 'absolute', inset: 0, overflow: 'hidden', borderRadius: IS_PAPERCUT ? 0 : paperCard.borderRadius, pointerEvents: 'none'}}>
            <CardTexture />
            {IS_FLAT && <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 108, background: `linear-gradient(180deg, ${t2.light} 0%, transparent 100%)`}} />}
            {IS_FLAT && <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 5, background: t2.fill}} />}
            {IS_CEL && <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 11, background: t2.fill, borderBottom: `3px solid ${C.ink}`}} />}
            {IS_CEL && <CelHalftone />}
            {IS_JOURNAL && <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 84, background: `linear-gradient(180deg, ${t2.light} 0%, transparent 100%)`, opacity: 0.6}} />}
            {IS_JOURNAL && <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 3, background: t2.fill}} />}
            {IS_PAPERCUT && <PapercutCorners color={t2.fill} />}
            {IS_ARCHIVE && <div style={{position: 'absolute', left: 0, right: 0, top: 0, height: 3, background: t2.fill}} />}
            {IS_ARCHIVE && <ArchiveTicks />}
          </div>
          {HANDMADE_MEDIUM && <Tape color={t2.light} />}
          <div style={{position: 'relative', fontSize: e.size, lineHeight: 1.3, fontWeight: 700, color: t2.ink, whiteSpace: 'nowrap', fontFamily: IS_PAPERCUT ? 'NotoSerifSC,Kai' : HANDMADE_MEDIUM ? 'Kai' : undefined}}>{e.title}</div>
          {num !== null && <div style={{position: 'relative', fontSize: 120, fontWeight: 700, color: C.ink, fontFamily: 'Clash,Space,Kai', lineHeight: 1.15, fontVariantNumeric: 'tabular-nums', whiteSpace: 'nowrap'}}>{num}<span style={{fontSize: 52, marginLeft: 8}}>{e.unit}</span></div>}
          {(e.items as any[]).map((it, i) => {
            const beatAt = e.side === 'after' && shot.lines.length > 1
              ? Math.max(e.at + 8, (shot.lines[Math.min(1 + i, shot.lines.length - 1)] ?? (e.at + 18 + i * 16)))
              : e.at + 8 + i * 14;
            const ip = REDUCED_MOTION ? (f >= beatAt ? 1 : 0) : interpolate(f, [beatAt, beatAt + 14], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
            const slideX = REDUCED_MOTION ? 0 : (1 - ip) * 18;
            return <div key={i} style={{position: 'relative', marginTop: 22, opacity: ip, transform: `translateX(${slideX.toFixed(1)}px)`, borderLeft: `${IS_CEL ? 4 : IS_ARCHIVE ? 2 : 3}px solid ${t2.fill}`, paddingLeft: 16}}><Lines lines={it.lines} text="" size={it.size} /></div>;
          })}
        </div>
      </div>;
    }
    case 'arrow': {
      const p = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : drawOn(f, e.at, 18);
      if (p <= 0) return null;
      // compare 两栏中间的短距连接：渲染皮肤匹配的居中方向徽标
      if (e.w <= 56) {
        return (
          <div data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, width: e.w, height: e.h, opacity: p * dim, display: 'grid', placeItems: 'center'}}>
            <div style={{
              width: 34, height: 34, display: 'grid', placeItems: 'center',
              borderRadius: IS_PAPERCUT ? 0 : IS_CEL ? 4 : IS_ARCHIVE ? 2 : 17,
              background: IS_CEL ? C.gold : IS_PAPERCUT ? C.paper : IS_ARCHIVE ? C.paper : IS_JOURNAL ? 'transparent' : C.skyTint,
              border: IS_CEL ? `2.5px solid ${C.ink}` : IS_ARCHIVE ? '1.5px solid rgba(29,35,40,0.34)' : IS_PAPERCUT ? `1.5px solid ${C.orange}` : 'none',
              boxShadow: IS_CEL ? `2.5px 2.5px 0 ${C.ink}` : 'none',
            }}>
              <svg width={18} height={18} viewBox="0 0 22 22" data-gate-allow="decor" aria-hidden>
                <path d="M 4 11 H 17 M 12 6 L 17 11 L 12 16" fill="none" stroke={IS_CEL || IS_ARCHIVE ? C.ink : IS_PAPERCUT ? C.orangeInk : C.blueInk} strokeWidth={IS_CEL ? 3.2 : 2.6} strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </div>
          </div>
        );
      }
      const shaftEnd = Math.max(0, (e.w - 16) * p);
      const strokeC = IS_CEL ? C.ink : IS_PAPERCUT ? C.orange : IS_JOURNAL ? C.blueInk : C.blue;
      const strokeW = IS_CEL ? 5.5 : IS_ARCHIVE ? 3.5 : 5;
      return <svg data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, overflow: 'visible'}} width={e.w} height={e.h}>
        {IS_JOURNAL ? (
          <path d={`M 0 ${e.h / 2} Q ${(e.w - 16) * 0.5} ${e.h / 2 - 7}, ${e.w - 16} ${e.h / 2}`} fill="none" stroke={strokeC} strokeWidth={4.5} strokeLinecap="round" pathLength={1} strokeDasharray={1} strokeDashoffset={1 - p} opacity={0.85} />
        ) : (
          <line x1={0} y1={e.h / 2} x2={shaftEnd} y2={e.h / 2} stroke={strokeC} strokeWidth={strokeW} strokeLinecap={IS_CEL || IS_PAPERCUT ? 'square' : 'round'} opacity={0.88} />
        )}
        {IS_PAPERCUT && p > 0.5 && <rect x={e.w * 0.42 - 5} y={e.h / 2 - 5} width={10} height={10} fill={C.orange} transform={`rotate(45 ${e.w * 0.42} ${e.h / 2})`} />}
        {p > 0.85 && <path d={`M ${e.w - 24} ${e.h / 2 - 13} L ${e.w - 4} ${e.h / 2} L ${e.w - 24} ${e.h / 2 + 13}`} fill="none" stroke={strokeC} strokeWidth={strokeW} strokeLinecap="round" strokeLinejoin="round" />}
      </svg>;
    }
    case 'node': {
      // 流程节点分步搭建：先出编号与标题，注记随后滑入，底部随口播进度推线
      const noteP = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : interpolate(f, [e.at + 10, e.at + 24], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
      const stepIdx = Math.max(0, (e.n ?? 1) - 1);
      const stepEnd = shot.lineEnds[Math.min(stepIdx, shot.lineEnds.length - 1)] ?? (e.at + 60);
      const prog = REDUCED_MOTION ? (f >= e.at ? 1 : 0) : interpolate(f, [e.at, Math.max(e.at + 24, stepEnd)], [0, 1], clamp);
      const nodeColor = e.hot ? C.orange : C.blue;
      return <Box e={e} f={f} dim={dim}>
        <InkFrame w={w} pad={4} />
        <div style={{...paperCard, position: 'absolute', top: 0, bottom: 0, left: 0, right: 0,
          borderRadius: IS_PAPERCUT ? 0 : paperCard.borderRadius,
          background: e.hot && (IS_FLAT || IS_JOURNAL || IS_PAPERCUT) ? C.paperWarm : C.paper,
          boxShadow: IS_FLAT ? flatShadow(nodeColor, 6) : paperCard.boxShadow,
          padding: HANDMADE_MEDIUM ? '26px 24px' : '24px 22px', paddingTop: (HANDMADE_MEDIUM ? 26 : 24) + (e.padY ?? 0), boxSizing: 'border-box', overflow: 'hidden'}}>
          <CardTexture />
          {IS_CEL && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 9, background: nodeColor, borderBottom: `2.5px solid ${C.ink}`}} />}
          {IS_CEL && e.hot && <CelHalftone color={C.orange} />}
          {IS_FLAT && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 5, background: nodeColor}} />}
          {IS_JOURNAL && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 4, background: e.hot ? C.orange : C.lineBlue}} />}
          {IS_ARCHIVE && <div aria-hidden style={{position: 'absolute', left: 0, right: 0, top: 0, height: 3, background: nodeColor}} />}
          {IS_ARCHIVE && <ArchiveTicks />}
          {e.badge ? <StepBadge n={e.n} size={e.badge} hot={!!e.hot} /> : null}
          <div style={{position: 'relative'}}><Lines lines={e.lines} text={e.text} size={e.size} weight={700} lh={1.25} color={e.hot ? C.orangeInk : C.ink} /></div>
          {e.note && <div style={{position: 'relative', marginTop: 16, opacity: 0.88 * noteP, transform: `translateY(${((REDUCED_MOTION ? 0 : 1 - noteP) * 12).toFixed(1)}px)`}}><Lines lines={e.noteLines} text={e.note} size={e.noteSize} color={C.muted} lh={1.4} /></div>}
          {!IS_JOURNAL && (
            <div style={{position: 'absolute', left: IS_PAPERCUT ? 16 : 0, right: IS_PAPERCUT ? 16 : 0, bottom: IS_PAPERCUT ? 16 : 0, height: IS_ARCHIVE ? 3 : 4, background: 'rgba(28,32,36,0.06)'}}>
              <div style={{width: `${(prog * 100).toFixed(1)}%`, height: '100%', background: nodeColor}} />
            </div>
          )}
        </div>
        {HANDMADE_MEDIUM && <Tape color={e.hot ? C.orangeLight : C.blueLight} />}
      </Box>;
    }
    case 'item': {
      const mark = e.style === 'check' ? '✓' : e.style === 'plain' ? '·' : String(e.n);
      return <Box e={e} f={f} dim={dim}>
        <HiBox w={w} pad={8} radius={THEME.aesthetic.paperRadius + 8} />
        <div style={{...paperCard, position: 'absolute', inset: 0, borderRadius: IS_PAPERCUT ? 0 : paperCard.borderRadius, boxShadow: IS_FLAT ? flatShadow(C.blue, 4) : paperCard.boxShadow, overflow: 'hidden'}}>
          <CardTexture />
          {IS_FLAT && <div aria-hidden style={{position: 'absolute', left: 10, top: 14, bottom: 14, width: 4, borderRadius: 2, background: C.blue, opacity: 0.72}} />}
          {IS_CEL && <CelHalftone />}
          {IS_ARCHIVE && <ArchiveTicks />}
        </div>
        <div style={{
          position: 'absolute', left: 22, top: '50%', transform: 'translateY(-50%)', width: 54, height: 54, display: 'grid', placeItems: 'center', fontSize: 30, fontWeight: 700,
          borderRadius: IS_PAPERCUT ? 0 : IS_CEL ? 6 : IS_ARCHIVE ? 2 : 27,
          background: IS_CEL ? C.gold : IS_PAPERCUT ? C.orangeInk : IS_JOURNAL ? 'transparent' : IS_ARCHIVE ? C.skyTint : C.blueLight,
          color: IS_CEL ? C.ink : IS_PAPERCUT ? C.white : C.blueInk,
          border: IS_CEL ? `3px solid ${C.ink}` : IS_JOURNAL ? `2.5px solid ${C.blueInk}` : IS_ARCHIVE ? `1.5px solid ${C.blueInk}` : 'none',
          boxShadow: IS_CEL ? `3px 3px 0 ${C.ink}` : IS_FLAT ? '0 0 0 4px rgba(0,144,255,0.08)' : 'none',
          fontFamily: IS_JOURNAL ? 'Kai' : IS_PAPERCUT ? 'NotoSerifSC,Kai' : 'Clash,Space,Kai',
        }}>{mark}</div>
        <div style={{position: 'absolute', left: 100, right: 24, top: 0, bottom: 0, display: 'flex', alignItems: 'center'}}><Lines lines={e.lines} text={e.text} size={e.size} lh={e.lh} weight={bold} /></div>
      </Box>;
    }
    case 'option': {
      const reveal = REDUCED_MOTION ? (shot.lines.length > 1 && f >= shot.lines[1] ? 1 : 0)
        : (shot.lines.length > 1 ? interpolate(f, [shot.lines[1], shot.lines[1] + 10], [0, 1], clamp) : 0);
      const good = e.correct;
      const optRad = IS_PAPERCUT ? 0 : IS_ARCHIVE || IS_JOURNAL ? 2 : IS_CEL ? 4 : THEME.aesthetic.paperRadius;
      const badgeSize = Math.min(Math.round(e.h - 14), Math.max(36, Math.round(e.size * 1.05)));
      const optBorder = IS_CEL
        ? `3.5px solid ${good && reveal > 0 ? C.green : C.ink}`
        : `${IS_PAPERCUT ? 2 : 1.5}px solid ${good && reveal > 0 ? C.green : C.line}`;
      return <Box e={e} f={f} dim={good ? 1 : 1 - 0.45 * reveal}>
        <div style={{
          position: 'absolute', inset: 0, borderRadius: optRad, border: optBorder, overflow: 'hidden',
          background: good ? (IS_CEL ? `rgba(70,167,88,${0.22 * reveal})` : `rgba(41,163,131,${0.14 * reveal})`) : C.paper,
          boxShadow: IS_CEL ? `5px 5px 0 ${C.ink}` : IS_FLAT ? flatShadow(good && reveal > 0.3 ? C.green : C.blue, 4) : undefined,
        }}>
          <CardTexture />
        </div>
        <div style={{position: 'absolute', left: 20, right: 20, top: 0, bottom: 0, display: 'flex', alignItems: 'center', gap: 18, fontSize: e.size, color: C.ink, whiteSpace: 'nowrap'}}>
          <span style={{
            width: badgeSize, height: badgeSize, flexShrink: 0, display: 'grid', placeItems: 'center',
            fontFamily: IS_JOURNAL ? 'Kai' : IS_PAPERCUT ? 'NotoSerifSC,Kai' : 'Clash,Space,Kai',
            fontSize: Math.round(e.size * 0.85), fontWeight: 700,
            borderRadius: IS_PAPERCUT ? 0 : IS_CEL ? 4 : IS_ARCHIVE ? 2 : 999,
            background: good && reveal > 0.3 ? C.greenInk : IS_CEL ? C.gold : IS_FLAT ? C.blueLight : 'transparent',
            color: good && reveal > 0.3 ? C.white : IS_CEL ? C.ink : C.blueInk,
            border: IS_CEL ? `2.5px solid ${C.ink}` : IS_JOURNAL || IS_PAPERCUT || IS_ARCHIVE ? `1.5px solid ${good && reveal > 0.3 ? C.greenInk : C.blueInk}` : 'none',
          }}>{e.letter}</span>
          <span style={{fontWeight: good && reveal > 0.5 ? 700 : 400, textDecoration: !good && reveal > 0.5 ? 'line-through' : 'none'}}>{e.text}</span>
          {reveal > 0.05 && (
            <span style={{
              marginLeft: 'auto', flexShrink: 0, fontWeight: 700, opacity: reveal, fontSize: Math.round(e.size * 0.85),
              padding: good ? '2px 14px' : undefined,
              borderRadius: good ? (IS_PAPERCUT ? 0 : IS_CEL ? 3 : 999) : undefined,
              background: good ? C.greenInk : 'transparent',
              color: good ? C.white : C.muted,
              border: good && IS_CEL ? `2px solid ${C.ink}` : undefined,
            }}>{good ? '✓ 对' : '✗'}</span>
          )}
        </div>
      </Box>;
    }
    case 'timer': {
      const a = shot.lineEnds[0] ?? 0, b = shot.lines[1] ?? a + shot.think;
      const p = REDUCED_MOTION ? (f >= b ? 1 : 0) : interpolate(f, [a, b], [0, 1], clamp);
      const vis = REDUCED_MOTION ? (f >= a && f <= b ? 1 : 0) : interpolate(f, [a - 6, a + 4, b, b + 10], [0, 1, 1, 0], clamp);
      const R = 78, L = 2 * Math.PI * R;
      const ringColor = IS_PAPERCUT ? C.orange : C.blue;
      const cx = e.w / 2, cy = e.h / 2;
      return <div data-auto-el={e.id} style={{position: 'absolute', left: e.x, top: e.y, width: e.w, height: e.h, opacity: vis}}>
        <svg width={e.w} height={e.h} data-gate-allow="decor" style={{position: 'absolute', inset: 0}}>
          <circle cx={cx} cy={cy} r={R + 12} fill={C.paper} opacity={0.94}
            stroke={IS_CEL ? C.ink : IS_ARCHIVE ? 'rgba(29,35,40,0.28)' : 'none'} strokeWidth={IS_CEL ? 3.5 : 1.5} />
          {IS_ARCHIVE && [0, 90, 180, 270].map((deg) => (
            <line key={deg} x1={cx} y1={cy - R - 11} x2={cx} y2={cy - R - 4} stroke={C.ink} strokeWidth={2} transform={`rotate(${deg} ${cx} ${cy})`} opacity={0.5} />
          ))}
          <circle cx={cx} cy={cy} r={R} fill="none" stroke={C.mutedBar} strokeWidth={IS_ARCHIVE ? 8 : 11} />
          <circle cx={cx} cy={cy} r={R} fill="none" stroke={ringColor} strokeWidth={IS_ARCHIVE ? 8 : 11} strokeDasharray={L} strokeDashoffset={L * p} strokeLinecap={IS_PAPERCUT ? 'butt' : 'round'} transform={`rotate(-90 ${cx} ${cy})`} />
        </svg>
        <div style={{position: 'absolute', inset: 0, display: 'grid', placeItems: 'center', fontSize: e.size, fontWeight: 700, color: IS_PAPERCUT ? C.orangeInk : IS_CEL ? C.ink : C.blueInk, fontFamily: IS_JOURNAL ? 'Kai' : IS_PAPERCUT ? 'NotoSerifSC,Kai' : undefined}}>{e.text}</div>
      </div>;
    }
    // ---------------------------------------------------------------- 手账页
    // 这一组不是「卡片」，是纸上的东西：装裱的真图版、手写大字、印章、批注、放大镜。
    // 语法抄自 cell 片（journal 皮肤）：容器是纸，不是圆角矩形；位置由 compose 的 page 版式算好。
    case 'archive':
      // 装裱好的真图版：ArchivePhoto 自带卡纸白边、编目签与 CC BY 署名，不要在外面再套框
      return <ArchivePhoto f={f} id={e.media} x={e.x} y={e.y} w={e.w} h={e.h} at={e.at}
        catalogue={e.catalogue} title={e.title} label={e.label ?? 'below'} />;
    case 'lettering':
      // 手写大字：年份 / 数字 / 一个词。手账页的「标题」是写上去的，不是排出来的
      return <HandLettering f={f} at={e.at} text={e.text} x={e.x} y={e.y} size={e.size} perChar={e.perChar ?? 6} />;
    case 'stamp':
      return <Seal f={f} at={e.at} x={e.x} y={e.y} size={e.w} text={e.text} />;
    case 'handnote':
      return <HandNote f={f} at={e.at} x={e.x} y={e.y} text={e.text} size={e.size} />;
    case 'loupe':
      // 放大镜压在图上：镜内是原图放大。look 是 0–1 相对坐标，lensAt 是落镜帧
      return <LoupeMedia f={f} id={e.media} x={e.x} y={e.y} w={e.w} h={e.h} at={e.at}
        catalogue={e.catalogue} title={e.title} label={e.label ?? 'below'}
        look={{x: (e.look ?? [0.5, 0.5])[0], y: (e.look ?? [0.5, 0.5])[1]}}
        lensAt={e.lensAt ?? e.at} r={e.r ?? 220} zoom={e.zoom ?? 2.4} />;
    case 'figure':
      // 页内示意图：手账页上「随手画的那张小图」。a2e 那套线稿在这里才有位置——
      // 它不解释概念，只帮观众认出「说的是哪件东西」，所以尺寸压在画宽 25% 以内。
      // content.ink.acts 已由 compose 换算成本镜帧号（e.frames）。不写就只入场——
      // 旧 story 的画面因此一个像素都不变。
      return <SketchLayer f={f} box={{x: e.x, y: e.y, w: e.w, h: e.h}}
        spec={{id: e.id, draw: e.draw, label: e.label, parts: e.parts,
               frames: e.frames ?? [{at: e.figAt ?? 0, do: 'enter' as const}]}} />;
    case 'media':
      // 真实素材：MediaFrame 自带卡片外壳 / 署名徽章；区域推近由 content.region 指定
      return <Box e={e} f={f} dim={dim}><MediaFrame f={f} id={e.media} x={0} y={0} w={e.w} h={e.h} chrome={e.chrome} at={e.at} focus={e.region ?? undefined} focusAt={e.at + 24} highlight={shot.focus.filter((k) => f >= k.at && f <= k.until + 12 && shot.elements.some((x) => x.id === k.id && x.kind === 'region')).map((k) => k.id)} highlightAt={e.at} /></Box>;
    case 'region':
      return null; // 区域的高亮框由 MediaFrame 画（随区域推近一起缩放）；这里只提供被点名 / 推近的矩形
    default:
      return null;
  }
};

// morph 版式：after 面板出现的时刻
const STORY_AFTER = (shot: StoryShot) => shot.elements.find((x) => x.morph) ?? null;

/** 封面静帧（poster 传 hideCaptions）：与字幕一样，释义气泡是随旁白出现的临时浮层，不进封面。 */
const COVER_STILL: boolean = (() => {
  try { return !!(getInputProps() as {hideCaptions?: boolean})?.hideCaptions; } catch { return false; }
})();

const TipView: React.FC<{t: Tip; f: number}> = ({t, f}) => {
  if (COVER_STILL) return null;
  const grow = REDUCED_MOTION ? (f >= t.at ? 1 : 0) : interpolate(f, [t.at, t.at + 10], [0, 1], {...clamp, easing: Easing.linear});
  const o = REDUCED_MOTION ? (f >= t.at && f <= t.until ? 1 : 0) : interpolate(f, [t.until - 10, t.until], [1, 0], clamp);
  if (grow <= 0 || o <= 0) return null;
  const tipRad = IS_PAPERCUT ? 0 : IS_CEL ? 4 : IS_ARCHIVE || IS_JOURNAL ? 2 : 14;
  const tipX = Math.max(24, Math.min(Math.max(24, t.w - 42), Math.round(t.w * 0.25)));
  return <div data-gate-allow="glossary" style={{position: 'absolute', left: t.x, top: t.y, width: t.w, height: t.h, opacity: o, clipPath: REDUCED_MOTION || grow >= 1 ? undefined : `inset(calc(-12% - ${REVEAL_BLEED}px) calc(${((1 - grow) * 100).toFixed(2)}% - ${(grow * REVEAL_BLEED).toFixed(2)}px) calc(-24% - ${REVEAL_BLEED}px) calc(-6% - ${REVEAL_BLEED}px))`, zIndex: 5}}>
    <svg width={18} height={9} viewBox="0 0 18 9" data-gate-allow="decor" aria-hidden
      style={{position: 'absolute', left: tipX, ...(t.below ? {top: -8} : {bottom: -8}), pointerEvents: 'none'}}>
      <path d={t.below ? 'M 0 9 L 9 0 L 18 9 Z' : 'M 0 0 L 9 9 L 18 0 Z'} fill={C.navy}
        stroke={IS_CEL ? C.ink : 'none'} strokeWidth={IS_CEL ? 2 : 0} />
    </svg>
    <div style={{position: 'absolute', inset: 0, background: C.navy, borderRadius: tipRad, overflow: 'hidden',
      border: IS_CEL ? `3px solid ${C.ink}` : '1px solid rgba(255,255,255,0.14)',
      boxShadow: IS_CEL ? `5px 5px 0 ${C.ink}` : '0 4px 12px rgba(15,23,42,0.22), 0 14px 30px rgba(15,23,42,0.18), inset 0 1px 0 rgba(255,255,255,0.14)'}}>
      <div aria-hidden style={{position: 'absolute', left: 0, top: 0, bottom: 0, width: 4, background: IS_CEL ? C.gold : C.orange}} />
    </div>
    <div style={{position: 'absolute', left: 25, top: 18, color: C.white, fontSize: t.size, lineHeight: 1.35, whiteSpace: 'nowrap'}}>{t.lines.map((l, i) => <div key={i}>{l}</div>)}</div>
  </div>;
};

/** 定制画面拿到的接口：元素入场进度、强调权重、主题色板、关键帧。 */
export type CustomProps = {
  f: number;
  shot: StoryShot;
  /** 元素 id → {in: 入场进度 0..1, hi: 关键词强调 0..1, el: 几何}；几何与 story.json 里写的一致 */
  el: (id: string) => {in: number; hi: number; el?: Elem};
  /** 第 i 句台词开始的本镜帧 */
  line: (i: number) => number;
  C: typeof C;
};

/** 讲解层：手绘圈注 / 下划线 / 箭头 / 手写小字。全部读皮肤墨色，跟着线稿层走。 */
const AnnotLayer: React.FC<{list: NonNullable<StoryShot['annotate']>; f: number}> = ({list, f}) => (
  <>
    {list.map((a, i) => {
      const p = interpolate(f, [a.at, a.at + CONTRACT.ANNOT.mark], [0, 1], clamp);
      if (p <= 0) return null;
      if (a.kind === 'circle') return <InkCircle key={i} cx={a.x + a.w / 2} cy={a.y + a.h / 2} rx={a.w / 2 + 18} ry={a.h / 2 + 14} p={p} seed={a.seed} />;
      if (a.kind === 'underline') return <Underline key={i} x={a.x + 8} y={a.y + a.h - 6} w={a.w - 16} p={p} seed={a.seed} />;
      if (a.kind === 'note') return <HandNote key={i} f={f} at={a.at} x={a.x + a.w + 30} y={a.y - 12} text={a.text || ''} size={30} to={{x: a.x + a.w, y: a.y + a.h / 2}} />;
      return <InkPath key={i} d={`M ${a.x + a.w + 90} ${a.y + a.h / 2} Q ${a.x + a.w + 34} ${a.y + a.h / 2 - 8} ${a.x + a.w + 6} ${a.y + a.h / 2}`} p={p} size={5} seed={a.seed} />;
    })}
  </>
);

/** 未注册定制组件的运行时兜底：不再用一行红字顶替继续出片，而是整片渲染失败。
 *  构建期（compose-story / validate-visual-plan）已经拦过一次；这里只防"绕过构建直接渲染"。 */
const MissingCustom: React.FC<{name: string}> = ({name}) => {
  useEffect(() => {
    cancelRender(new Error(
      `未注册的定制组件：${name}。在 src/custom/index.ts 的 CUSTOM 表里注册它`
      + `（照抄 RequestLane.tsx 的写法），然后重跑 compose-story。`
    ));
  }, [name]);
  return null;
};

export const AutoShot: React.FC<{id: string; f: number}> = ({id, f}) => {
  const shot = STORY[id];
  if (!shot) return null;
  const els = shot.elements;
  if (shot.layout === 'custom') {
    const Comp = shot.custom ? CUSTOM[shot.custom] : undefined;
    const props: CustomProps = {
      f, shot, C,
      el: (eid) => { const e = els.find((x) => x.id === eid); return {in: e ? interpolate(f, [e.at, e.at + (e.dur ?? growDur(e))], [0, 1], {...clamp, easing: Easing.linear}) : 0, hi: hiWeight(shot, eid, f), el: e}; },
      line: (i) => shot.lines[Math.max(0, Math.min(i, shot.lines.length - 1))] ?? 0,
    };
    return <div style={{position: 'absolute', inset: 0}}>
      {Comp ? <Comp {...props} /> : <MissingCustom name={String(shot.custom)} />}
      {shot.tips.map((t, i) => <TipView key={i} t={t} f={f} />)}
    </div>;
  }
  const shotSpan = Math.max(90, shot.lineEnds[shot.lineEnds.length - 1] ?? 150);
  const breath = COVER_STILL || REDUCED_MOTION ? 1 : 1 + 0.022 * Math.min(1, Math.max(0, f / shotSpan));
  const bars = shot.layout === 'bars' ? els.filter((e) => e.kind === 'bar' && typeof e.barX === 'number') : [];
  return <div style={{position: 'absolute', inset: 0, transform: `scale(${breath.toFixed(5)})`, transformOrigin: '50% 48%'}}>
    {shot.sketch ? <SketchLayer spec={shot.sketch} f={f} box={shot.sketch.box} /> : null}
    {bars.length > 0 && <BarsBackdrop bars={bars} f={f} />}
    {els.map((e) => <ElemView key={e.id} e={e} f={f} shot={shot} all={els} />)}
    {shot.annotate ? <AnnotLayer list={shot.annotate} f={f} /> : null}
    {shot.tips.map((t, i) => <TipView key={i} t={t} f={f} />)}
  </div>;
};
