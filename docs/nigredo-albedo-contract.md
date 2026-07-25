# 馏析 → 炼真 字段契约（Nigredo → Albedo）

> **反向契约**：炼真 `watcher/parser.py` 期望从中转 `.md` 读到哪些字段。改字段名 / 增删字段须同步两侧
> （Nigredo 写、Albedo 读），否则静默缺省、不崩。
> 本文档聚焦 Phase 2 形式轴优化（#259–#272）强化 / 新增的契约点；完整字段以 `parser.py` 解析逻辑为准。

## 1. 中转文件结构

Nigredo 产出的中转 `.md` = **YAML frontmatter（标量元数据）** + **正文若干 `## 段落`（结构化信号）**。
炼真 `watcher/parser.py` 解析为 `AlbedoInput`。

## 2. frontmatter 标量契约

| frontmatter 字段 | 含义（人话） | 炼真用途 | 缺省行为 |
|---|---|---|---|
| `video_id` | 视频 ID | 落盘键 | 空串 |
| `title` | 标题 | 钩子 / 教程 / 人设分析 | 空 |
| `up_name` | UP 主 | 人设上下文 | 空 |
| `source_url` | 原链接 | 溯源 | 空 |
| `keywords` | 标签 | 原样传熔知关键词 | 空列表 |
| `platform` | 来源平台 | 默认 `bilibili` | `bilibili` |
| `pubdate` | 发布时间 | 时间轴 / 时效 | 空 |
| `subtitle_source` | **转录来源（#264）** | 形式签名记 `cc/ai/whisper` | 空 → 签名不标来源 |
| `play_analysis_available` / `three_sec_retention` / `avg_play_duration` / `completion_rate` | 播放分析 | 内容线备用 | 不可用则留空 |
| `view_count` / `like_count` / `coin_count` / `favorite_count` / `share_count` / `comment_count` / `danmaku_count` | **互动计数（#269）** | 形式签名 `platform_signals` | 缺失则不写该键 |
| `like_rate` / `favorite_rate` / `coin_rate` | **互动比率（#269）** | 形式签名 `platform_signals` | 缺失则不写该键 |

## 3. 正文 section 契约

| section 标题 | 含义 | 炼真用途 | 缺省 |
|---|---|---|---|
| `字幕` | 时间戳字幕 | 形式线主体（钩子 / 叙事 / 节奏 / 修辞 / 模板） | 空 → 降级 |
| `高光时间点` | 高光 | 高光块 | 空 |
| `弹幕` | 去重弹幕 | （当前形式线未主用） | 空 |
| `置顶评论` | **置顶评论（#263）** | 评论情感弱代理输入 | 空 → 情感块标无数据 |
| `高赞评论` | **高赞评论（#263）** | 评论情感弱代理输入 | 空 → 情感块标无数据 |
| `AI 摘要` | 文摘 | 内容线 | 空 |

## 4. Phase 2 新增三个契约点（重点）

### 4.1 `subtitle_source`（#264 转录置信透传）
- **Nigredo 写**：`cc`（B站官方字幕）/ `ai`（B站 AI 字幕）/ `whisper`（本地转写）之一
- **Albedo 读**：parser → `AlbedoInput.subtitle_source` → 形式签名 `transcript_source`
- **报告**：形式签名卡显示「转录来源：cc / ai / whisper」
- **缺省**：空串 → 签名不显示来源行，不影响其他分析
- **红线**：仅作中性标记，**不**因字幕不准改分析逻辑（字幕不准 ≠ 代码 bug）

### 4.2 评论（#263 评论情感）
- **Nigredo 职责**：**只爬**置顶 / 高赞评论原文 + 赞数 + 用户，写入对应 section；**不分析**情感
- **Albedo 职责**：读 `comments_pinned` / `comments_top` → `analyze_comment_sentiment`（中文词典弱代理）算 正 / 负 / 疑问 / 中性 分布
- **缺省**：两 section 皆空 → 报告评论情感块标「无评论数据」
- **诚实标注**：词典法是弱代理，讽刺 / 反语可能误判，报告已标「弱代理 · 非真语义情感」

### 4.3 `engagement`（#269 平台信号进形式轴）
- **Nigredo 写**：frontmatter 互动计数 / 比率（Nigredo 已算好百分比，**不重算**避免漂移）
- **Albedo 读**：parser → `signals["engagement"]` → `build_format_signature` 蒸馏进 `platform_signals`
- **报告**：形式签名卡「平台信号（B站专属）」显示计数 + 比率
- **缺省**：无 engagement → `platform_signals` 空块
- **红线**：互动 ≠ 证据，报告热度 / 口碑章节已标 ⚠️「高赞也可能在反驳」

## 5. 不可破坏的边界
- 馏析只负责「采集 + 搬运」，分析全在炼真（决策②）
- 字幕不准 → 标来源 + 保真自检，不当代码 bug
- 评论原文 / engagement 数值原样搬运，炼真不回写修改
- 任何字段缺失 → 静默缺省 + 报告对应块留空 / 标注，不崩
