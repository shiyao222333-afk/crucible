# 炼真（Albedo）项目计划

> 当前版本：**v0.4.3（抽主张重建：形式信号骨架 CE0 + 自一致性抽主张 CE1+CE2 + 确定性忠实性自检 CE3 + 主张缓存 CE4 + Layer3 联网核查框架，已提交）** ｜ 本次稳定性修复（伪降级分类 nli_no_premise/unavailable 拆分 + 验真复活 _load 补 return + 启动预热消除 r1 竞态 + needs_review 泄漏修复，已提交） ｜ v0.4.2 MiniCheck 真部署已提交 ｜ v0.4.1 §6.2 证据链判定已提交 ｜ v0.4.0 形式线已提交（2026-07-16）｜ v0.3.0 验真环节已提交（2026-07-16）｜ v0.2.1 字幕内容线增强已提交（2026-07-15）｜ v0.2.0 完整多维鉴定报告已验收（2026-07-12）｜ v0.1.0 已验收（2026-07-09）
> 蓝图（定位/边界）：见 `BLUEPRINT.md` ｜ 调研报告：见 `docs/ALBEDO-RESEARCH-2026-07-09.md`
> 决策记录：见 `docs/ADR-002 ~ ADR-005`
> 最后更新：2026-07-17

---

## 阅读导航（本文逻辑）

```
一、项目定位与边界        —— 炼真是什么、在五器哪、不做什么
二、设计依据              —— 为什么这么定（借鉴谁 + 护城河）
三、主线演进路线（多步）  —— 7 版本 / 6 阶段逻辑推进（核心→跨源→可靠→智能→多模态→合体）
四、任务清单              —— 对齐路线，当前版本具体任务（v0.1/v0.2 已可写码）
五、设计基础              —— 数据契约 / 技术选型 / 验收 / 竞品来源（支撑主线落地）
六、研究课题与版本映射    —— 22 项未来课题，逐项落入目标版本（已在计划中排期）
七、决策记录索引          —— ADR-002~005 一句话 + 文件
八、用户未来设想          —— 2026-07-17 确认 4 点方向级设想，列入路线图
```

> **本文两条主线分明**：第三~五节是「已排期的主线计划」（含远期版本）；第六节是「研究课题明细」，每项都标注了**目标版本**，与第三节路线一一对应，不脱离计划。

---

## 一、项目定位与边界

**炼真是什么**：一人公司知识流水线「认知精炼层」——把各平台采来的生料文字，炼成「说人话的鉴定报告」（真假 + 多维质量 + 优点 + 可照搬步骤 + 溯源 + 引用 + 变现标注），并内嵌熔知入库元数据。

**在五器里的位置**（流水线中段）：
```
Nigredo(馏析·采集) → Albedo(炼真·认知精炼) → Citrinitas(熔知·存储) → Rubedo(凝华·变现)
                         ↑ 本计划范围
```

**边界（明确不做什么）**：
- 不采集（归 Nigredo，按「一对象一适配器」抽文字）
- 不存储（归 Citrinitas，炼真只内嵌入库元数据，不落知识库）
- 不变现（归 Rubedo，炼真只标注「内容在卖什么」，不做生意）
- 不做业务线适配评分（归 Rubedo / OpusMagnum；炼真只产通用 SOP + 适用场景标签）
- 不重写意图、不封装产品

**当前重心**：v0.3.0 验真环节（逐条断言验真）已落地并入库（Layer0.5 防瞎编 + Layer1 话术/自相矛盾/时效/事实观点·个人公开分类 + Layer2 mDeBERTa-XNLI 本地验真已接，MiniCheck 路线弃用）；v0.4.0 形式线（Track B：怎么讲的）已落地（钩子/叙事/节奏/人设/修辞/模板/情绪 + G1 反向桥 + G2 保真自检 + 三轴总览）。**v0.4.1 已收口审计交付缺口**：§6.2 证据链判定（`core/judgment.py`，D-S 融合确定性结论取代 `assess.py` 自由 LLM label，根治同输入翻转）+ TT6 MiniCheck 真实部署路径（`core/minicheck_verify.py`，本机 `pip install minicheck` 后自动启用 Layer2 实质核验）。下一步重心：**v0.5.0 跨源矛盾检测 / 去重 / 溯源维度扩展**（需多源积累，单人单源暂无法做起）。OCR 跨模态、UP 主跨视频人设累积已定义字段、列入路线图（用户拍板）。

---

## 二、设计依据（为什么这么定）

### 2.1 竞品借鉴地图（MVP 每个能力从哪来）

我们不做重复造轮子——能借鉴的成熟方法直接拿来，只在「独特之处」下功夫。

| 我们的能力（MVP） | 借鉴自竞品 / 研究 | 我们的独特处理 |
|---|---|---|
| **质量评估（多维）**（真实性 + 文案 + 结构 + 逻辑 分维度） | **nuwa-skill** 三重验证 + **anyone-skill** L1-L4 证据分级 + **OpenFactCheck** 统一核查管线 + **统计学手段**（跨源共识频率 / 数值自洽 / 离群检测） | 单源 LLM 实现真实性维度；**统计学**为补充验证（MVP 轻量数值自洽，规模期跨源共识）；输出直接映射熔知 `epistemic_status` |
| **优点分析**（8 子能力：内容轴 6 + 形式轴 2） | **skill-from-masters**（方法萃取，非人物萃取）+ **nuwa**（诚实边界=陷阱预警）+ **pangu**（质量验证审计）+ 形式轴（表达质量 / 格式可复用，借鉴 Acrolinx / Writer 写作质量多维思路） | **多 SOP 并列产出**（对齐 Rubedo 可消费格式） |
| **结构化提炼**（标准 SOP） | **TubeScribed**（商业化 SOP 格式：目的+前置+编号步骤+警告+完成清单） | 产出对齐 **Rubedo 可消费格式**，直接进凝华 SOP 建立 |
| **溯源** | 所有竞品均有来源记录 | 与 Nigredo `video_id` / 时间戳**强绑定**（精炼阶段即知来源） |
| **内容净化**（去广告） | **pangu** 质量验证中的净化环节 | 内置「卖课话术特征模式库」（过度承诺/模糊施压/付费诱导） |
| **信任聚合 FPF** | **熔知移交**（非竞品，原属 Citrinitas 远期待办） | 独特：从熔知移交，作为 Albedo 核心能力 |

**不重复造的部分**：事实核查底层（OpenFactCheck 管线）、证据分级（anyone-skill L1-L4）规模期直接接入，MVP 先用 LLM 单源启发式实现。

### 2.2 我们的独特之处（护城河种子）

这是竞品都没有、或做不到的，MVP 起就要埋下种子：

1. **流水线中段定位（非端到端单人工具）**
   pangu / nuwa / dalio 都是「自己采、自己炼、自己存、自己产 skill」的端到端工具。Albedo 只做**认知精炼中段**，对接 Nigredo（采集）→ Citrinitas（存储）→ Rubedo（变现）。这是本质差异，也避免重造轮子。

2. **平台无关的认知精炼 + 文本类型感知**
   Albedo 只吃「文字」——Nigredo 产出的生料文本，不绑任何平台（B站 / YouTube / 公众号 / 小红书 等皆可）。但文字有「类型」之分：口语字幕（零碎、无段落）与条理清晰的文案（小红书笔记、文章）处理方式不同——Albedo 用 `text_type` 标记区分，按类型调整净化与评估策略。平台元数据（播放量/受众/互动）由 Nigredo 归一化为统一信号包传入，Albedo 只吃归一化信号。

3. **多 SOP 并列产出，对接 Rubedo**
   竞品产出「可安装 Skill」；Albedo 产出「**可被执行的标准 SOP**」，直接进凝华（Rubedo）的 SOP 建立环节——贴合「多个 SOP 并列进行」的工作方式。

4. **跨源矛盾检测（规模期独门空间）**
   单人蒸馏无矛盾可检，单条事实核查不跨源比经验。Albedo 未来做「多教程互相印证 / 冲突仲裁」——竞品的空白区。

5. **FPF 信任聚合（熔知移交）**
   从熔知移交的核心能力，竞品无对应物。

6. **入库就绪的人读报告 + 引用 / 变现标注（贴合一人公司主理人）**
   炼真只对外交付**一份说人话的鉴定报告**（Markdown）——主理人直接读、直接决策（ADR-004：不另维护「结构化 JSON + 报告」双输出）。报告内嵌「入库元数据」块（`ingestion_meta`），**预填熔知入库所需的全部分面字段**，熔知入库直读直存（ADR-005）。报告醒目标出「是否涉及变现」与「引用了哪些书/网址」，是市面事实核查器没有的经营视角标注。

---

## 三、主线演进路线（多步逻辑推进）

**推进逻辑（6 个阶段，逐级依赖、不跳步）**：

| 阶段 | 版本 | 目标 | 关键能力 | 对应研究课题 |
|---|---|---|---|---|
| **① 核心闭环**（现在做） | **v0.1.0（已验收）** | 验真假核心闭环 | 内容净化（按文本类型）+ 质量评估**真实性维度**（大模型 + 轻量统计数值自洽）；单条最小可用先跑通 | 变现≠差内容护栏（报告注记起步） |
| | **v0.2.0** | 完整多维鉴定报告（切片 A 主线）+ 批量/引用/入库（切片 B/C 后置） | 内容摘要基础层(A0) + 质量评估补全**文案/结构/逻辑**维度 + 优点分析（8 子能力：内容轴6+形式轴2）+ 结构化 SOP/大纲 + 溯源 + 报告渲染（A4 以摘要开头）；引用标记(T13)/入库元数据(T14)/批量(T11) 后置 | — |
| **② 验真假深化（逐条为先）** | **v0.3.0** | 验真假深化 | **先落逐条断言验真**：Layer0.5 防瞎编 + Layer1 不联网快筛（话术 / 自相矛盾 / 时效 / 事实观点·个人公开分类）+ Layer2 联网深验接口预留（MiniCheck 本地）；跨源矛盾检测 + 跨源共识统计 + 冲突仲裁 + 领域上下文（防域内外误伤）+ 全新说法标「未印证」置于规模期子阶段 | 域内外误伤 / 全新说法无处印证 / 过时SOP / 多冲突SOP |
| **③ 形式线（怎么讲的）** | **v0.4.0** | 形式线 Track B 落地 | 钩子(FT1) / 叙事结构(FT2) / 节奏+时长分层(FT0) / 人设(FT3) / 修辞话术(FT4，单一来源) / 可复制模板(FT5，机器可读供凝华) / 情绪曲线(FT6，弹幕弱代理) / 说服包装强度(G1，反向桥验真) / 形式保真自检(G2)；报告升级「三轴总览：干货度/可信度/表达力」 | 修辞单一来源 / 真相错觉防御(G1) / 形式保真自检(G2) / OCR 跨模态(G8) / 跨视频人设(G9) |
| **④ 可靠性与可信** | **v0.5.0** | 进料与可解释增强 | 去重/近重复 + 超长切块 + **可解释到根因** + **评测集** + 评分主观偏见注记 + 采不到内容标注（消费 Nigredo 标记） | 去重 / 超长切块 / 可解释到根因 / 评测集 / 评分主观偏见 / 采不到内容标注 |
| **⑤ 智能维度与经营闭环** | **v0.6.0** | 智能维度 + 经营闭环 | **新颖度维度** + **上手门槛维度** + 变现≠差内容护栏（深化）+ 人肉覆盖（一键「我信这个」）+ 批量总览看板 + 成本账 + 反馈回路（记住你的纠正） | 新颖度 / 上手门槛 / 变现护栏深化 / 人肉覆盖 / 总览看板 / 成本账 / 反馈回路 |
| **⑥ 多模态与深度验证** | **v0.7.0** | 多模态 + 引用深度核验 | 图信息/OCR 提取 + 伪造证据（假图/深度伪造）检测 + 引用未核实核验 + 软广识别 | 图里信息丢失 / 伪造证据 / 引用未核实 / 软广识别 |
| **⑦ 五器合体**（产品化） | **v1.1.0** | 与五器集成 | 接 Nigredo 网页/更多适配器 + 接 Rubedo 闭环验证 SOP（真跑通验证）+ 接 OpusMagnum 编排 + 业务线适配（归彼，炼真供通用标签） | SOP 未验证（与 Rubedo 闭环） / 业务线适配（归彼） |

**每版为什么这个顺序**：
- **v0.1→v0.2**：先稳「单条能不能信」，再在已信的基础上补「多维质量 + 优点 + SOP + 批量 + 入库」——不跳步，最小可用先跑通。
- **v0.3 跨源**：矛盾检测/共识统计/仲裁**没有多条来源无从做起**，故必须等 v0.2 积累够来源才做，放规模期。
- **v0.4 形式线**：内容线（讲什么）/ 验真线（真不真）之外补上形式线（怎么讲的）——娱乐/故事类内容线无干货、价值全在形式线；与验真线联动（G1 真相错觉防御），让"讲得精彩"与"可信"在报告里分开展现。
- **v0.5 可靠**：跨源之前先让单条结果「可信可控」——去重省钱、切块保准、可解释到根因让你敢信、评测集证明它判得对。
- **v0.6 智能闭环**：在可信基础上加「对你有用的维度」（新颖度/门槛）+ 经营闭环（总览/成本/反馈），让炼真越用越准、越用越省心。
- **v0.7 多模态**：文字之外的图/伪造/引用深度核验，依赖上游多模态能力，放较后。
- **v1.1 合体**：等炼真自身能力稳了，再接进五器总装配，不做早了就是过度设计。

> 注：原「v0.3.0 业务线适配评估」已移出 Albedo——4 条业务线适配度评分归凝华（Rubedo）SOP 建立 / 总指挥部（OpusMagnum）编排；v1.1.0 仅「供通用标签 + 接编排」，不做生意适配评分。
> 注（续）：输入源未来将扩展「网页」(`text_type=webpage`)，抓取由适配器完成，炼真仍只吃文字；与熔知 v1.5.0「网页 URL 直接摄入」的边界见 BLUEPRINT「将来会做」。

---

## 四、任务清单（对齐路线）

> 原则：每个任务对应 FLOWCHART 节点；MVP 只做单源闭环；竞品已有成熟方法的用 LLM 启发式快速实现，不为 MVP 自建复杂管线。
> v0.3.0 之后的任务待进入该版本时再逐条拆解（路线与课题已锁定，见第三/六节）。

### v0.1.0 验真假核心闭环 [MVP必须]

- **T1** 数据契约 `core/models.py`：定义 `AlbedoInput`（对齐 Nigredo `process()` 输出：text / **text_type** / **signals** / video_id / title / up_name / source_url）+ `RefinedKnowledgeObject`（**quality 从一开始设计成多维对象** truthfulness/copywriting/structure/logic，v0.1.0 先填 truthfulness + status）📍C1/C7 ✅ 已实现（L4 验收通过 2026-07-09）
- **T2** 内容净化 `core/purify.py`：按 `text_type` 处理（字幕走 ASR 清洗去语气词/纠错，结构化文案直提炼）+ 去广告话术（卖课特征模式库）+ 多语言翻译占位 📍C2 ✅ 已实现（L4 验收通过 2026-07-09）
- **T3** 质量评估 `core/assess.py`：LLM 单源评估**真实性维度** → `truthfulness.label(真/假/可疑)` + `reasoning`；借鉴 nuwa 三重验证 + anyone-skill 证据分级；**统计学手段**（数值自洽）作为补充验证；同步检测 `monetization.related`（复用卖课话术特征） 📍C3 ✅ 已实现（L4 验收通过 2026-07-09）
- **T7** 流水线编排（最小）`flows/refine.py`：串联 C2→C3，组装最小 `RefinedKnowledgeObject`，由 quality.label 推 status 📍C1→C7 ✅ 已实现（L4 验收通过 2026-07-09）
- **T8** LLM 调用封装 `core/llm.py`：对齐熔知 `_call_llm_api`（DeepSeek，env 配置 base_url/api_key/model），供 C3 复用 📍C3 ✅ 已实现（L4 验收通过 2026-07-09）
- **T9** 最小 UI `app.py` + `run.bat`：粘贴文本（或选 Nigredo 输出 JSON）→ 一键炼真 → 展示「真假鉴定」📍C7 ✅ 已实现（L4 验收通过 2026-07-09）

### v0.2.0 完整多维鉴定报告（切片规划）

v0.2.0 拆成三个切片，分批落地，避免五器未整合时过度设计：

- **切片 A（本次先做）：完整鉴定报告主线** —— 补全「讲什么（A0）→ 优点（A1）→ 结构（A2）→ 溯源（A3）→ 报告（A4）→ 编排（A5）→ 界面（A6）」全链路
- **切片 B（后置）**：引用标记（T13）+ 入库元数据预填（T14）
- **切片 C（后置）**：批量 / 队列（T11）

> **AI 设计决策（待用户确认，非用户指令）**：评估层 `core/assess.py`（真实性 / 数值 / 变现）v0.2.0 作为 MVP 占位先不动，等 v0.3+ 大改验真方法论（§6.2）。此条为 AI 建议，不是你下的令。
> **实现顺序**：A3（纯函数零风险）→ A0（基础层）→ A1（五透镜）→ A2（类型 + 两提取器 + 契约）→ A4（报告器）→ A5（编排接入）→ A6（界面），每步可独立编译、桩替换测试。
> **架构护栏**：A0 摘要中性（不评级不判真假）；A1.4/A1.5 形式轴与 `assess` 真实性严格分离，表达精彩绝不加分给 `trust_score`（卖课骗局常讲得精彩但假）。

#### 切片 A：完整鉴定报告主线（15 任务，均 pending）

- **A0** #711 内容摘要基础层 `core/summary.py`：`summarize_content(clean_text, context) -> dict`，产 `summary{gist, bullets, key_claims}`——中性"这篇讲什么"，与 merits(评价)/assess(真假)严格分离；排净化后、评估前，作下游压缩上下文基底 📍C2后·底层 ✅ 已实现（2026-07-10，L1+L2 通过，并补 `RefinedKnowledgeObject.summary` 字段）
  - **A0 决策（2026-07-10 锁定）**：① gist=1~2 句 / bullets=3~7 条 / key_claims=2~5 条 ② 语言跟原文（中进中出/英进英出）③ 降级：LLM 失败→取 clean_text 前 200 字当 gist、其余留空；原文<50 字跳过 LLM 直接 gist=原文 ④ **保质量优先（方案 X）**：A1/A2 仍读完整原文，summary 作报告开头+未来批量压缩种子 ⑤ key_claims=中性提取"可被验证的主张"，真假留给 assess
- **A1** #696 优点分析编排 `core/merit.py`：串 5 透镜，填 `merits`（**8 子能力**：内容轴 6 + 形式轴 2）📍C4 ✅ 已实现（2026-07-10，L1+L2 通过，8 子能力 2 次 LLM 调用全落地）
  - **A1 决策（2026-07-10 锁定）**：① **2 次 LLM 调用**（内容轴 6 子能力 1 次 + 形式轴 2 子能力 1 次；形式轴挂了不影响内容轴）② presentation_craft={清晰度/结构套路/可学技巧/节奏} format_reusable={模板骨架/可复用段落/改编提示} ③ 降级：哪次挂对应轴留空+报告标注 ④ 语言跟原文 ⑤ 提示词"只提取不编造" ⑥ A1.1 可照搬步骤(high-level) 与 A2 SOP(正式编号) 层次不同不撞车
  - A1.1 #702 方法价值萃取（核心洞察 + 可复用步骤）← skill-from-masters ✅
  - A1.2 #703 批判校验萃取（差异化亮点 + 陷阱预警）← nuwa 诚实边界 + pangu 批评者视角 ✅
  - A1.3 #704 适配落地萃取（适用场景 + 迁移成本）← 适用性评估 ✅
  - A1.4 #709 表达形式质量萃取（清晰度 / 结构模式 / 具体技巧 / 节奏）← **形式轴**，输出可学技巧而非泛夸 ✅
  - A1.5 #710 格式可复用萃取（可套用模板 / 结构骨架 / 改编提示）← **形式轴**，对一人公司内容业务（小红书 / B站 抄结构）直接可用 ✅
- **A2** #697 结构化提炼编排 `core/structure.py`：结构类型识别 + 可扩展框架 📍C5 ✅ 已实现（2026-07-11，L1+L2 通过，2 次 LLM 调用 + 注册表 + sop/outline 互斥；并补 `RefinedKnowledgeObject.structure_type`/`outline` 字段 #708）
  - A2.1 #705 结构类型识别 `detect_structure_type`：sop / argument / case_study / comparison / narrative / qa / mixed / unknown ✅
  - A2.2 #706 SOP 型 → TubeScribed 标准提取器，填 `sop{purpose, preconditions, steps, warnings, completion_checklist}` ✅
  - A2.3 #707 非 SOP 型 → 注册表模式 `STRUCTURE_EXTRACTORS`，按家族产 `outline` 填新增 `outline` 字段；unknown 回退通用提取器；未来新类型插拔即扩 ✅
  - **A2 决策（2026-07-10 锁定）**：① 2 次 LLM 调用（detect_structure_type + 路由提取器）② 提取器登记 `STRUCTURE_EXTRACTORS` 注册表，未来新题材插拔即扩（**承载"多题材兼容"要求**）③ sop/outline 互斥填充 ④ outline 通用结构 {概述, 章节:[{小标题,要点}]} 各 family 有意义填 ⑤ 降级：识别失败→unknown→通用提取器；提取失败留空+报告标注 ⑥ text_type(输入格式) 与 structure_type(内容结构) 正交
- **A3** #698 溯源 `core/provenance.py`：`build_provenance(inp) -> dict` 纯函数不调 LLM，取 video_id / up_name / source_url / title + processed_at（**ISO 8601 UTC**，如 `2026-07-09T16:05:00Z`）；**缺字段留空、绝不报错中断**（溯源种类扩展见 6.1 研究课题），填 `provenance` 📍C6 ✅ 已实现（2026-07-10，L1+L2 通过）
- **A4** #699 鉴定报告渲染 `core/report.py`：`render_report(out, inp) -> str`，从内部对象渲染人读 Markdown（主交付物，ADR-004 单报告）；**以 A0.summary 开头** + 优点 + SOP/大纲 + 溯源 + 数值预检 📍C7 ✅ 已实现（2026-07-11，L1+L2 通过，章节序结论卡→A0→优点8子能力→结构化(SOP/大纲)→溯源→数值预检；dataclass/dict 通吃；降级显"（该维度未能生成）"；数值预检复用 check_numeric_consistency 重算；红信号中文映射）
  - **A4 决策**：① 单 Markdown 报告（ADR-004），章节序：结论卡→A0摘要→优点8子能力→结构化(SOP/大纲)→溯源→数值预检 ② 某维度降级留空→显"（该维度未能生成）"不崩 ③ 语言跟原文
- **A5** #701 编排补全 `flows/refine.py`：`refine()` 串 A0 → C3 assess(零改) → A1 → A2 → A3 → A4，组装后 `out.report = render_report(...)`；任一步 LLM 失败降级空 dict 不阻断 📍C1→C7 ✅ 已实现（2026-07-11，L1+L2 通过 3/3；重写 refine() 串联全链路，assess.py 零改，每步 LLM 失败降级续跑不阻断，out.report 落盘为 v0.2.0 主交付物）
  - **A5 决策**：① 全程 try/except 包裹每步 LLM，失败→空 dict 续跑，绝不整条中断 ② 顺序 A0→assess→A1→A2→A3→A4 ③ 组装 RefinedKnowledgeObject 后写 out.report
- **A6** #700 界面扩展 `app.py`：移除旧内联报告拼接，直接展示 `out.report` + 顶部结论卡；导出 .md(out.report) + .json(out 字典) 📍C7 ✅ 已实现（2026-07-11，移除内联报告、渲染 out.report + 顶部结论卡、导出 .md/.json；L1+L2 通过）
  - **A6 决策**：① 移除 v0.1.0 T9 内联拼接，改渲染 out.report(Markdown) ② 保留粘贴文本/选 Nigredo JSON 输入 ③ 导出 .md + .json 两按钮 ④ Streamlit

#### 切片 B / C（后置，不进本次 v0.2.0 主线）

- **T13** 引用标记 `core/references.py`：抽取书/网址/资料并结构化 `references` 📍C5（切片 B）
- **T14** 入库元数据预填 `core/ingest_meta.py`：由精炼结果推导并写入 `ingestion_meta`（对齐熔知分面重构 UDC 9 主类 / temporal_nature / epistemic_status），入库直读直存 📍C7（切片 B）
- **T11** 批量 / 队列（方案A）：参考 Nigredo 队列机制，多条生料并行炼真 📍C1（切片 C）

### v0.2.1 字幕内容线增强 [MVP必须]

> 背景：v0.2.0 对字幕与文案用同一套通用模板，用户反馈「分析太肤浅」且「同输入结果不稳定」。内容线把字幕输入拆成「先分类 → 按类型萃取 → 每条锚定字幕 → 自动查编造」，两个问题同源治理（固定码本 + temperature=0 + 单维度打分）。
> 前置：Nigredo 中转① `# 字幕` 改为逐条 `[mm:ss] 文本`（C2b 上游契约，跨项目已改）。
> AI 设计决策（待确认，非用户指令）：`assess.py` 真实性评估在 v0.2.1 阶段暂不动，验真深化见 §6.2 重做（证据链取代自由 LLM）。

- **C2b** 中转解析增强 `watcher/parser.py`：`parse_transit_md` 分节解析 `# 字幕(带ts)/#高光/#弹幕/#置顶/#高赞/#AI摘要` → 结构化字段；旧格式降级不崩 📍C1 ✅ 已实现（2026-07-15，L1+L2 通过）
- **CT1** 内容类型分类 `core/classify.py`：`classify_content_type()` temperature=0 + 固定枚举，判 tutorial/tool_review/knowledge/opinion/entertainment/narrative/unknown，失败降级 unknown 📍C2b后 ✅ 已实现（2026-07-15，L1）
- **CT2** 关键句锚定 `core/content_track.py` `extract_key_sentences()`：先抄关键原话（带ts兜底）+ 改写摘要（每条 bullet 标 source_ts）📍CT1后 ✅ 已实现（2026-07-15，L1+L3）
- **CT3** 高光上下文块 `core/content_track.py` `build_highlight_blocks()`：每条高光 ±15 条字幕 + 邻近弹幕 📍CT2后 ✅ 已实现（2026-07-15，L1+L3）
- **CT4** 按类型萃取 `core/content_track.py` `extract_by_type()`：tutorial→SOP / tool_review→决策表 / opinion→论点图 / knowledge→概念卡 / entertainment→转形式线 / narrative→大纲，每条带 ts 📍CT3后 ✅ 已实现（2026-07-15，L1+L3）
- **CT5** 摘要保真自检 `core/grounding.py` `check_grounding()`：类 SummaC NLI 蕴含判定，无支撑句标「⚠️无原文支撑」（查编造非查真假）📍CT4后 ✅ 已实现（2026-07-15，L1+L3）
- **A5b** 编排接入 `flows/refine.py`：字幕输入走内容线（classify→关键句→高光→萃取→保真）填新字段；非字幕走旧 A0/A1/A2；`assess.py` 零改 📍C1→C7 ✅ 已实现（2026-07-15，L1+L3 端到端跑通）
- **A4b** 报告按类型渲染 `core/report.py`：字幕输入按 content_type 渲染 SOP卡/决策表/论点图/概念卡 + 关键原话 + 高光块 + 保真标注；非字幕保持旧报告 📍C7 ✅ 已实现（2026-07-15，L1+L3）

### v0.3.0 验真环节（逐条断言验真） [MVP必须]

> 背景：v0.2.1 内容线已能"总结不丢、自动查编造"，但"验真假"仍是 `assess.py` 整条视频单源打分（假验真：只识别话术、未真查证）。用户拍板把"验真假"升级为"逐条断言验真"，并结合熔知字段（真假 / 事实观点 / 个人公开）落地。
> 用户拍板 4 点：①第一层（不联网快筛）+ 第二层（联网深验）都做 ②经验主张放过（只验可证伪事实）③MiniCheck 本地部署（显卡跑）④逐条粒度。另据 V3 补漏研究：Layer0.5 防 AI 瞎编必加（最危险坑）；OCR 跨模态、UP 主跨视频信用累积**本期只定义字段、列入路线图**（用户拍板）。
> AI 设计决策（待确认，非用户指令）：`assess.py` 真实性评估暂作参考保留（整体参考），验真结论由 `truth_track` 证据链推导（见 §6.2）；全程 try/except 降级续跑；确定性 temperature=0 + 固定枚举。

- **TT0** 数据模型 `core/models.py`：新增 `ClaimVerification`（factuality 事实/观点/混合 · scope 个人/公开 · accuracy supported/contradicted/unverified · red_flags · contradicts_with · hedge_level · weasel_flag · validity_class · verified_date · is_visual_claim · creator_id/creator_rep_delta 等 V3 补漏字段）+ `RefinedKnowledgeObject` 增 `claim_verifications` / `truth_track`（向后兼容）📍TT0→TT5 ✅ 已实现（2026-07-16，L1+L3）
- **TT1** 抽原子断言 `core/truth_track.py` `extract_claims()`：从关键原话抽原子断言，锚定真实原话+ts，判 factuality/scope/check_worthy/hedge/weasel（无字幕退化为 clean_text 切句）📍TT0 ✅ 已实现
- **TT2** Layer0.5 防瞎编 `core/truth_track.py` `guard_claim_faithfulness()`：每条抽取断言 vs 字幕原文 NLI，无支撑直接丢弃（防污染，V3 遗漏3，最危险）📍TT1 ✅ 已实现
- **TT3** Layer1a 话术识别 `core/truth_track.py` `detect_rhetoric()`：绝对化骗局话术（零基础高收益/保本稳赚/极短见效/暴富奇迹）+ 水词（无出处权威暗示）+ 模糊语（强模糊可赖账），中文数字归一（"十万"→"10万"）📍TT2 ✅ 已实现
- **TT4** Layer1b 自相矛盾 `core/truth_track.py` `detect_self_contradiction()`：两两 NLI，矛盾对标 contradicted + 证据溯源（纯本地、误报极低）📍TT3 ✅ 已实现
- **TT5** Layer1c 时效标记 `core/truth_track.py` `tag_recency()`：每条带 `verified_date` + `validity_class`（命中平台规则/价格/版本类→timeboxed 限时），接熔知 `temporal_nature` 📍TT4 ✅ 已实现
- **TT6** Layer2 联网深验 `core/truth_track.py` `verify_claims_web()`：已接入 **mDeBERTa-XNLI 本地验真**（`core/minicheck_verify.py` 已重写为 mDeBERTa，MiniCheck 路线弃用）；模型未下载时降级标 `unverified` 📍TT5 ✅ 已实现（2026-07-17 切换 mDeBERTa-XNLI，详见 `docs/RESEARCH-TRUTH-MODELS-CN-2026-07-17.md`）
- **TT7** 聚合 `core/truth_track.py` `aggregate()`：逐条汇总为文档级 `severity`(alert/warn/ok) + `trust_score`(0-1 保守) + `epistemic_status` + `is_personal`，映射进 `ingestion_meta` 落熔知 ✅ 已实现
- **A5c** 编排接入 `flows/refine.py`：内容线/通用路径均调 `_run_truth_track`（内容线锚定 key_sentences；无字幕降级跳过 Layer0.5）；验真矛盾/话术信号上调 `status=suspect`（保守不误伤）📍TT0→TT5 ✅ 已实现（2026-07-16，L1+L3 端到端跑通）
- **A4c** 报告逐条验真 `core/report.py` `_render_truth_track()`：结论卡后插入「🛡️ 逐条验真」段，每条含原话+字幕ts+事实/观点+个人/公开+判定+话术/矛盾/未联网深验标记；矛盾对单独列出 ✅ 已实现

### v0.4.0 形式线（Track B：怎么讲的） [MVP必须]

> 背景：三轨正交架构（内容线 Track A 讲什么 / 验真线 真不真 / 形式线 Track B 怎么讲）。v0.2.1 内容线 + v0.3.0 验真线已落地，本版补齐"形式线"——娱乐/故事类内容线无干货、价值全在形式线。调研见 `docs/RESEARCH-FORM-TRACK-2026-07-16.md`。
> 用户拍板 5 点：①核心维度全做（钩子/叙事/节奏/人设/修辞/模板/情绪）②所有内容类型都分析 ③修辞合并到形式线（单一来源，truth_track 改为消费）④模板机器可读供凝华（炼真只产数据、不生成视频）⑤情绪用弹幕密度弱代理。
> AI 设计决策（待确认，非用户指令）：`assess.py` 真实性评估暂作参考保留；全程 try/except 降级续跑；确定性 temperature=0 + 固定枚举；形式轴不直接给 trust_score 加分，仅 G1 反向桥在"高包装+未验证"时下调验真分（保守护栏）。

- **FT0** 节奏+时长分层 `core/form_track.py` `analyze_pacing()`：纯函数语速(wpm)/停顿/时长分层(short<180s/mid<900s/long)，不联网 ✅ 已实现（2026-07-16，L1+L3）
- **FT1** 钩子 `extract_hook()`：前 10 秒字幕 → {hook_type, strength, hook_text, ts} ✅ 已实现
- **FT2** 叙事结构 `segment_narrative()`：3-7 段 [{ts, title, purpose}] ✅ 已实现
- **FT3** 人设 `detect_persona()`：{trust_base, perspective, tags} ✅ 已实现
- **FT4** 修辞话术（单一来源）`detect_rhetoric_devices()` + `apply_rhetoric_rules()`：22 种说服技巧 + 规则兜底绝对化骗局话术/水词/模糊语（中文数字归一）；`truth_track` 改为 import 消费，消除重复正则维护 ✅ 已实现
- **FT5** 可复制模板 `build_reusable_template()`：{title_formula, section_skeleton[{ts, purpose}], persona_tags}（机器可读，供凝华未来消费；炼真不生成视频）✅ 已实现
- **FT6** 情绪曲线 `emotion_proxy()`：弹幕密度时间轴弱代理；无弹幕标 weak_signal + 空（诚实不冒充真实留存）✅ 已实现
- **G1** 说服包装强度（反向桥/真相错觉防御）`persuasion_polish()` + `truth_track.aggregate()`：polish≥0.7 且证据未验证 → 验真信任分额外下调 15% ✅ 已实现
- **G2** 形式保真自检 `form_faithfulness()`：hook_text 须出现前 10 秒字幕、每段 ts 须是真实字幕时间戳，防 LLM 编结构 ✅ 已实现
- **A5d** 编排接入 `flows/refine.py`：验真前插入 `_run_form_track`，填 `form_track` / `form_score`，透传 `persuasion_polish` 给验真实现 G1 📍FT0→FT6 ✅ 已实现（2026-07-16，L1+L3 端到端跑通）
- **A4d** 报告三轴+形式章节 `core/report.py`：结论卡升级「三轴总览：干货度/可信度/表达力」+ 新增 `## 🎬 形式分析` 段（钩子/节奏/叙事结构/人设/修辞话术/可复制骨架/情绪代理/说服包装强度/形式保真自检），内容线与通用路径均插入 ✅ 已实现

### v0.4.3 抽主张重建（稳定性兜底，以 DeepSeek 不稳为前提）[MVP必须·已实现 2026-07-16]

> 版本说明：设计文档与原计划称本版为 "v0.4.2"，但 `v0.4.2` 已被 MiniCheck 真部署占用（commit 326abc0），故顺延为 **v0.4.3** 避免撞号。
> 背景：v0.4.4 鲁棒性实测暴露——同视频 3 遍 `n_claims=15/18/13`、`truth_label=suspect/false/true` 翻转。根因不是代码 bug（截断/崩溃已修于 v0.4.4 未提交改动），是 DeepSeek 不尊重 temperature=0，每次抽出主张集合不同 → 下游 D-S 输入变 → 结论翻。文献（ICLR2026 Dissecting Non-Determinism）证实即使 temp=0 仍不稳（GPU 浮点非结合性 + API 动态批处理），故"不稳"是前提不是 bug。
> 设计文档：`docs/DESIGN-CLAIM-EXTRACTION-2026-07-16.md`（已写，含形式信号骨架深研 + 预设参数）。
> 用户拍板 5 点：① 先做 #1 设计（深研形式信号骨架）② #2 标注评测集进路线图 ③ 程序跑起来优先、先给预设参数、#2 完成后调参 ④ 联网核查也要做 ⑤ 解释 D-S 并确认可用。
> 边界：与 `PROJECT_PLAN.md` 第 362 行定论不冲突——"seed+多采样投票对 DeepSeek 无效"针对**最终判定投票**；本版"自一致性"仅用于**抽主张 N 次并集去重**（非投票），且抽完缓存不重抽。

- ✅ **CE0** 形式信号骨架 新 `core/salience.py`：复用 `form_track.apply_rhetoric_rules`（FT4 规则单一来源）+ 伪声学（语速=字数÷句时长、停顿=句间隔、标点强调、字符频率中心度 TF），7 维加权融合算 `salience`（预设权重见设计 §3.4，和=1.0）→ Top-K（预设 K=12）候选高亮骨架（带 ts/原话/显著度/7 维信号标签/命中话术/重叠窗口上下文）。**零 LLM、确定性、<1s** 📍②前处理
- ✅ **CE1** 约束解码抽主张 `core/truth_track.py` `extract_claims_self_consistent()`：启用 `response_format=json_object`（`llm.py` 新增透传，沿用递增预算 4096→8192），提示固定 CE0 骨架为"必须覆盖的原话范围"，跑 N 次（预设 N=3）📍③
- ✅ **CE2** 自一致性并集去重：合并 N 次主张，文本归一化去重（非投票）→ `claims`；重叠窗口上下文防跨句主张漏抽 📍③出口
- ✅ **CE3** 忠实性自检 `core/truth_track.py` `faithfulness_check()`：每条主张 vs 字幕全文子串/模糊匹配（跨句子句拆分），标 `grounded` + 锚点 `anchor_ts`；`ungrounded` 丢弃（零 LLM，补 faithfulness gap）📍③出口
- ✅ **CE4** 主张缓存 新 `core/claim_cache.py`：`cache/{video_id}.claims.json` 抽完落盘，复查/出报告复用不重抽（消除同视频三次漂移）📍③后
- ✅ **Layer3** 联网核查框架 新 `core/web_verify.py`：对 Layer2 仍 `unverified` 的公开事实主张做联网升级；无 `ALBEDO_SEARCH_API_KEY` → 诚实降级标 `web_status=pending`（待联网核查），不臆断；可插拔 `backend` 接口待配 key 后接真搜索 📍③后
- ✅ **A5e** 编排接入 `flows/refine.py` + `truth_track._run_truth_track()`：②抽关键原话前插 CE0 骨架；③ `extract_claims` 换 CE1+CE2（无骨架退化旧路径）；出口接 CE3+CE4；确定性层（④MiniCheck/⑥D-S/⑦入库）不动
- **验收（确定性+链路测试已通过）**：`tests/test_claim_stability.py`（CE0 Top-K 降序 / CE1+CE2 并集去重 / CE3 grounded 丢弃幻影 / CE4 缓存一致）全 PASS；`tests/test_pipeline_smoke.py`（A5e 缓存命中直接载入 + 抽取写缓存 + Layer3 pending 降级）全 PASS。真实视频 3× 鲁棒性测试（烧 DeepSeek key）待用户提供字幕样本后跑（B站对该视频字幕接口需登录，沙箱免登录取不到）。
- **注**：预设参数先用（N=3/K=12/权重见设计文档 §3.4·§4.3），待 #2 标注评测集建成后回测调参；Layer2 本地验真模型已定 **mDeBERTa-XNLI**（最轻·多语言含中文·确定性，2026-07-17 用户拍板弃用 MiniCheck 改选）；未来 **B 类大模型级联核查**（DeepSeekFakeNews-LLM-7B 等作难例升级，见 6.2）待 #2 评测集建成后排期。


### v0.4.8 报告质量根治（11 问题 + 多轴分类 + 通用锚定闸门）[规划中 · 等 3×鲁棒性报告出来后实施]

> 背景：第一份真实视频报告（BV1pQ7o61EMh，mDeBERTa-XNLI 真验真）逐条审查暴露 11 个问题，根因分四族——幻觉/保真类（SOP 编造+假时间戳、钩子自相矛盾、关键原话/高光块空）、解析类（数值误报 income=02/03）、评分/标签类（包装强度文案写死"高包装"、单条吹牛主张→整篇"真实"、90 vs 0.6 两分数打架、表达力/干货度偏高）、抽取质量类（仅 3 条主张 2 条废话）。2026-07-17 用户拍板两点设计基调：①**分类与模板不能太简单**——视频类型多（教程/工具/卖课/SOP/纯娱乐/讲解…），须多轴综合考虑，不强制单标签；②**通用锚定闸门默认**：SOP 步骤编造直接剔除，主张/摘要编造标⚠️保留。竞品对标（已联网查）：grounding+citation 校验(novakit)、ClaimBuster checkworthiness、PolitiFact 6 级 + FActScore/SAFE 原子验证、Number sanity(vergex)。
> 用户关键纠正（2026-07-17）：**"揭秘卖课"含 SOP 不矛盾**——问题 3 错不在"被分成 tutorial"，而在单标签分类太粗 + SOP 萃取无锚定校验。故本版**不推翻分类**，而是改多轴 + 加闸门。

**A. 多轴分类（取代单标签 classify_content_type）**
- **AC1** `core/classify.py` 改 `classify_content(inp) -> {structure, intent[], monetization}`：
  - `structure`：步骤演示 / 叙事故事 / 观点论点 / 概念讲解 / 要点罗列 / 混合 / unknown（驱动萃取模板）
  - `intent`：**可多选**——教 / 告知 / 卖货 / 娱乐 / 说服 / 揭秘曝光（决定信任加权与声明）
  - `monetization`：复用 `assess_monetization` 输出（卖课/电商/工具/无）
  - 示例：「揭秘卖课+演示 agent 怎么搭」= structure=步骤演示 + intent=[卖货,揭秘曝光] + monetization=卖课

**B. 混合模板路由 + 卖家声明（取代 extract_by_type 的 switch 互斥）**
- **AC2** `core/content_track.py` `extract_by_type` 改：structure 决定抽什么（步骤演示→必抽 SOP）；intent 含[卖货/揭秘曝光]→SOP 上加"卖家/揭秘方演示，需独立验证，不代表已确证可行"声明，且**不抬高干货度/信任度** 📍C7
- **AC3** 报告 `_render_content_extract`：干货度 `_content_score` 改以"锚定通过的条目数"计，幻觉/未锚定条目不计入 📍A4

**C. 通用锚定闸门（治本：扩展 form_track G2 + content_track.check_grounding 到所有萃取）**
- **AC4** 新 `core/ground_extract.py` `gate_extract(items, subtitle_lines)`：每条带 ts/原文 → 程序化核对 ts 是否在真实字幕时间戳、原文是否字幕子串；返回 grounded/ungrounded 📍C7出口
- **AC5** 接入 SOP 步骤 / 大纲要点 / 主张：
  - SOP 步骤 ungrounded → **直接剔除**（编造步骤留着误导）
  - 主张 / 摘要 ungrounded → **标⚠️保留**（供人眼判断）
  - `_extract_sop` 提示词加："只抽视频真演示/讲解的步骤；仅口头描述没真做→输出'未提供可照搬步骤'，勿编造" 📍C7

**D. 快修（纯渲染/解析，低风险）**
- **AD1** `report.py:752` 包装强度文案条件化：≥0.7 才写"高包装"，否则"低/中包装" 📍A4
- **AD2** `assess.py:241` 数值扫描前剥离 `[mm:ss]` 时间戳（根治 income=02/03 误报）📍C3
- **AD3** `report.py` 钩子/叙事段若被 form_faithfulness 标 ungrounded → 渲染时标"⚠️ 非逐字/无字幕依据"，不伪装权威原句 📍A4
- **AD4** 关键原话遇截断自动升 max_tokens 重试；高光块输入为空→报告写"未提供高光数据"而非"未能生成" 📍A4/C7

**E. 主张抽取 checkworthiness 过滤（对标 ClaimBuster）**
- **AE1** `truth_track.extract_claims` 加 checkworthiness 前置：只保留"可证伪的事实主张"，过滤过渡句/水词/口号（"接下来全程干货""一听就懂"类）📍③

**F. 真实度标签语义重构（对标 PolitiFact / FActScore）**
- **AF1** `judgment.judge_document`：标签区分"来源自洽(supported-by-source)"与"外部已验证(verified-true)"；在 Layer3 未做前，supported 主导的"真实"改标"视频自证一致（待外部核实）"，避免误导 📍⑥
- **AF2** 结论卡统一两分数：要么只用一口径，要么显式分两行"来源自洽度 X / 外部验证度 Y（待联网）"，消除 90 vs 0.6 打架 📍A4

**竞品对标表（本版直接采用）**
| 竞品做法 | 落地点 |
|---|---|
| grounding + citation 程序化校验 + 二次 verifier（novakit/modeldatabase） | AC4/AC5 通用锚定闸门 |
| ClaimBuster checkworthiness 三分类（NFS/UFS/CFS） | AE1 主张过滤 |
| PolitiFact 6 级 + FActScore/SAFE 原子验证 | AF1/AF2 标签语义 |
| Number sanity（解析前剥离时间戳）（vergex） | AD2 数值误报 |

**验收**：3× 鲁棒性报告（BV1pQ7o61EMh run1/2/3 已生成）对比——重点看 SOP 是否仍编造（问题3）、主张集漂移（问题7）、标签稳不稳（问题5/6）；`tests/test_pipeline_smoke.py` 回归全 PASS；真实视频复跑报告无"未能生成"/无 income 误报/无编造 SOP。


### 已移出 Albedo（归其它项目，不列为任务）

- ~~业务线适配度评分（原 T10）~~：归凝华 Rubedo SOP 建立 / 总指挥部 OpusMagnum 编排；Albedo 仅在 T4「适用场景」产出通用标签，不做生意适配评分。

### 远期版本任务（v0.3.0 ~ v1.1.0，进入该版本时拆解）

- v0.3.0：✅ **逐条断言验真管线已落地**（Layer0.5 防瞎编 + Layer1 话术/自相矛盾/时效/事实观点·个人公开分类 + Layer2 MiniCheck 接口预留；结果逐条进报告、文档级信任分与入库状态直送熔知）；✅ **§6.2「判定方法论重做（D-S/JTMS 取代自由 LLM）」已完成**（v0.4.1，`core/judgment.py` 用 D-S 证据融合推导 `truth_label`，`assess.py` 退为参考；根治 L4 三轮翻盘）；跨源比对引擎 + 共识统计 + 冲突仲裁 + 领域上下文**仍排规模期子阶段**（← 实现参考：见 6.8 旧代码遗产，含可直接复用的 `ds_fusion.py` / `tms.py` / `claim_extractor.py`）
- v0.4.0：✅ **形式线 Track B 已落地**（FT0 节奏/FT1 钩子/FT2 叙事/FT3 人设/FT4 修辞单一来源/FT5 可复制模板/FT6 情绪弹幕代理/G1 说服包装强度反向桥验真/G2 形式保真自检；报告升级三轴总览；OCR 跨模态 G8、跨视频人设 G9 仅定义字段待接项目间通信）——见上方 v0.4.0 任务清单
- v0.5.0：去重指纹（Nigredo 配合）+ 长文切块 + 可解释钻取 UI + 评测集 + 偏见注记
- v0.6.0：新颖度/门槛维度 + 人肉覆盖 + 总览看板 + 成本计量 + 反馈学习回路
- v0.7.0：多模态/OCR 接入 + 伪造检测 + 引用核验 + 软广识别
- v1.1.0：Nigredo 网页/多适配器对接 + Rubedo SOP 闭环验证 + OpusMagnum 编排对接

---

## 五、设计基础（支撑主线落地）

### 5.1 数据契约（精炼知识对象）

```python
# core/models.py（MVP 字段，远期版本扩展不破坏兼容）
AlbedoInput:
  text: str            # 净化前生料（Nigredo subtitle.full_text）
  text_type: str       # 文本类型: "subtitle"|"social_post"|"article"|"doc_ppt"|"doc_excel"|"webpage" —— 决定净化/评估策略（webpage 为未来输入源，抓取由适配器完成）
  signals: dict = {}   # 平台归一化信号包(engagement/audience/sentiment)，Nigredo 归一化传入
  video_id: str = ""   # Nigredo info.bvid
  title: str = ""      # Nigredo info.title
  up_name: str = ""    # Nigredo info.owner.name
  source_url: str = ""

RefinedKnowledgeObject:
  input_ref: AlbedoInput
  clean_text: str                          # C2 净化后
  summary: { gist: str,                    # A0 内容摘要（中性"讲什么"，与评价/真假严格分离）
             bullets: [str],
             key_claims: [str] }           # C2后·底层
  quality:
    truthfulness: { label: "true"|"false"|"suspect",
                    score: 0-100,
                    reasoning: str,
                    evidence_grade: "L1"|"L2"|"L3"|"L4" }   # 维度① 真实性(驱动 status)
    copywriting:  { score: 0-100, reasoning: str }         # 维度② 文案质量
    structure:    { score: 0-100, reasoning: str }         # 维度③ 结构
    logic:        { score: 0-100, reasoning: str }         # 维度④ 逻辑
  merits: { core_insight: str,            # A1.1 方法价值
            reusable_steps: [str],         # A1.1 方法价值
            differentiation: str,          # A1.2 批判校验
            pitfalls: [str],               # A1.2 批判校验
            applicable_scenarios: [str],   # A1.3 适配落地
            migration_cost: str,           # A1.3 适配落地
            presentation_craft: dict,      # A1.4 形式轴：表达形式质量（清晰度/结构/技巧/节奏），可学技巧，绝不参与 trust_score
            format_reusable: dict }        # A1.5 形式轴：格式可复用（模板/骨架/改编提示），对一人公司内容业务直接可用  # C4
  sop: { purpose: str,
         preconditions: [str],
         steps: [{idx: int, text: str}],
         warnings: [str],
         completion_checklist: [str] }     # C5（仅 structure_type=sop 时填）
  structure_type: str    # A2.1 识别的内容结构家族: sop/argument/case_study/comparison/narrative/qa/mixed/unknown
  outline: dict          # A2.3 非 sop 型产出的内容大纲（按 family 不同结构）；unknown 回退通用大纲
  provenance: { video_id, up_name, source_url, title, processed_at }  # C6（processed_at = ISO 8601 UTC，缺字段留空）
  trust_score: float        # 0-1，FPF 轻量版
  status: "accepted"|"suspect"|"rejected"  # 由 quality.truthfulness.label 推
  monetization: { related: bool,
                  category: "selling_course"|"ecommerce"|"tool_paid"|"other"|"",
                  note: str }      # 变现相关标注（内容"在卖什么"的客观属性，非业务线适配评分）
  references: [ { type: "book"|"url"|"video"|"other",
                  value: str,
                  context: str } ]  # 引用标记（书/网址/资料）
  report: str            # 人类可读鉴定报告(Markdown) —— 炼真对外主交付物；结构化字段为其内部表示
  ingestion_meta: {      # 预填熔知入库分面（ADR-005）：报告内嵌此块，入库即读取、无需重填
      content_type: str,        # 建议入库 content_type（15 类之一，如 tutorial/experience/sop/claim）
      domain: { udc_main: int,  # UDC 9 主类 0-9
                udc_code: str,  # 细分码（可选）
                label: str },
      temporal_nature: "evergreen"|"timeboxed"|"transient",  # 取代原 lifecycle 分面
      epistemic_status: "unverified"|"substantiated"|"corroborated",  # 由 quality.truthfulness.label 推
      trust_score: float,       # 0-1，同 quality 聚合
      knowledge_type: str,      # 知识类型（经验/方法/SOP/观点…）
      target_platform: str,     # 来源平台: bilibili/xiaohongshu/wechat/webpage…
      language: str,            # zh/en/…
      is_personal: bool,
      access_level: str,        # public/private/…
      lifecycle: str,           # 普通字段（已被 temporal_nature 取代分面地位）
      project_source: str       # 普通字段（已被 epistemic_status 取代分面地位）；建议填 "albedo-refined"
  }
```

**下游映射（交熔知时）**：以上字段全部预填进 `ingestion_meta`（ADR-005），熔知入库近乎「直读直存」——`quality.truthfulness.label` → `epistemic_status`（true→corroborated / suspect→unverified / false→rejected）；`trust_score` → 熔知 payload `trust_score`；`clean_text` 交熔知做切块 + 向量化 + 入库（分面分类已由 `ingestion_meta` 预填，熔知无需重做）。熔知 v1.5.0 待实施的「分面分类法重构（UDC 9 主类 / temporal_nature / epistemic_status）」与本法直接对齐，炼真产出的 `ingestion_meta` 即为其输入。

> 版本填充节奏：v0.1.0 仅填 `clean_text` / `quality.truthfulness` / `status` / `monetization.related`（**数据模型从一开始就设计成多维 + 以报告为主交付物**，避免 v0.2.0 推倒重来）；v0.1.0 最小报告由 T9 UI 直出；v0.2.0 补全 `quality.copywriting / structure / logic` + `merits` / `sop` / `provenance` / `trust_score` + `references` + `monetization` 全字段 + `report` 完整渲染。`business_line_tags` 已移除（业务线适配评分移出 Albedo）。

### 5.2 技术选型（MVP）

- **语言**：Python 3.13（对齐 Nigredo / Citrinitas 管理环境）
- **LLM**：DeepSeek，封装复用熔知 `_call_llm_api` 约定（env: `KB_LLM_BASE_URL` / `KB_LLM_MODEL` / `KB_LLM_API_KEY`）
- **UI**：Streamlit（与 Nigredo 一致，双击 run.bat 启动）
- **存储**：`data/out/<video_id>.json`（本地落盘，未来经 API 交熔知）
- **结构化输出**：LLM 输出严格 JSON（借鉴熔知 `_extract_json_block` 解析方式）
- **不引入**：向量库 / 复杂编排框架（MVP 单源顺序管线足够）

### 5.3 验收标准（MVP）

1. 丢一条各平台经验文字（字幕或结构化文案均可，当前以 B站 为主，或选 Nigredo 输出 JSON）→ 一键炼真 → 出一份**多维鉴定报告**（真实性评分 + 文案/结构/逻辑维度 + 核心优点 + 可照搬步骤 + 溯源）；报告醒目标注是否涉及变现、列出引用的书/网址；报告既能在界面看、也能导出 .md 直接给人读
2. 卖课谎言类内容能被标「可疑 / 虚假」并附理由
3. 产出 SOP 能被 Rubedo 直接读取消费（格式对齐）
4. 产出的鉴定报告（人直接读）内嵌「入库元数据」块，字段符合 5.1 契约；熔知入库时直接读取 `ingestion_meta` 预填分面，无需重填、无需重新分面（结构化 JSON 仅作 LLM 内部表示，不另交付）

### 5.4 竞品参考来源

- pangu-skill（盘古）：端到端人物/领域蒸馏，含质量验证审计
- nuwa-skill（女娲）：5 层认知提取 + 三重验证 + 保真度评分卡
- dalio-skill / skill-from-masters / colleague-skill / anyone-skill / immortal-skill / wisdom-council：人格/方法论蒸馏赛道
- OpenFactCheck：统一事实核查框架（Factcheck-GPT / RARR / Factool）
- TubeScribed：商业化「视频→标准 SOP」工具
- awesome-distill-skills / awesome-persona-skills：赛道精选列表（20+/54+ 项目）
- **（2026-07-09 补）多维/统计/信号/商业核查参照**：TruthfulnessEval / AIGVQA（多维质量）；Acrolinx / Writer / Grammarly / ETS e-rater（写作质量多维）；NumTemp / Cross-Document Fact Verification（统计验真）；Viblio（视频可信度信号，须加「互动≠证据」护栏）；Logically / FactBox.ai / iWeaver / Winston AI / FactSnap（商业单维事实核查器，仅作真实性一维参照）

> 详见 `docs/ALBEDO-RESEARCH-2026-07-09.md` 第十一节竞品全景分析。

---

## 六、研究课题与版本映射（已在计划中排期）

> **本区与主线（第三节）一一对应**：以下 22 项课题不是孤立清单，而是**已分配目标版本**的研究任务。进入对应版本时，再拆成具体任务（见第四节「远期版本任务」）。带 ★ 为优先项（成本最低、对一人公司最有用），在 v0.5.0 前即埋种子。
> 来源：2026-07-09 架构讨论「还有什么遗漏，头脑风暴一下」。用户指示：全部写入规划，之后再慢慢研究。

### 6.1 进料环节
| 课题 | 目标版本 | 说明 |
|---|---|---|
| ★ 去重 / 近重复检测 | **v0.5.0** | 同视频采两次、不同 UP 讲同一件事→先去重，避免重复炼、白花钱（需 Nigredo 配合指纹） |
| 超长内容切块 | **v0.5.0** | 2 小时课 vs 30 秒技巧长度差百倍，太长先切块再评，否则 LLM 丢上下文 |
| 采不到的内容标注 | **v0.5.0** | 微信付费文、B站会员专享适配器抓不到，标「采不到」而非假装没有（Nigredo 适配器职责，炼真消费标记） |
| 图里的信息丢了 | **v0.6.0** | PPT 对比图、视频演示画面只吃文字，图内数据/证据完全没进炼真（需上游 OCR/多模态） |
| ★ 溯源种类扩展研究 | **v0.5.0 起** | 当前 provenance 仅 `video_id/up_name/source_url/title + UTC 时间戳`（MVP 缺字段留空）；未来随输入源扩展（网页/微信/文档/PPT）**深入研究增加溯源维度**：来源平台归一化信号、适配器版本、采集时间、原始平台字段映射、引用锚点等——归 A3 #698 演进线 |
| ★ 多题材/多文件格式兼容 | **v0.5.0 起** | 当前 MVP 仅覆盖视频字幕/结构化文案；未来须兼容**别的题材与文件**（文档 PPT/Excel/Word、网页、微信/小红书多形态、跨行业题材）；管线已留扩展点（`text_type` 标记 + A2.3 结构类型注册表插拔即扩），列入规划确保不写死、新格式插拔即扩——归 A2 #697 演进线 |

### 6.2 验真假本身的盲区
| 课题 | 目标版本 | 说明 |
|---|---|---|
| ★ **判定方法论重做（逻辑/证据驱动，非自由 LLM 标签）** | **✅ v0.4.1 已完成（core/judgment.py：D-S 证据融合确定性判定，取代 assess 自由 LLM label）** | 当前真实性判定 = 自由 LLM 标签 + nuwa 三重验证 prompt，对「真假五五开」的边界内容既不稳定（同输入翻转，见 #25 两遍对比）又「判定逻辑不透亮」。须研究更严密方法：先**声明提取(claim extraction)**逐条拆出可验证主张 → 逐条**证据核验**(来源可核验性/逻辑自洽/数值一致) → 用 **D-S 证据融合 / JTMS 信念网络**汇总出可追溯的确定性结论（可复用 `D:\albedo-old` 的 `claim_extractor.py`/`ds_fusion.py`/`tms.py`，非从零写）。裁决由证据链推导而非模型「感觉」，天然比自由标签更稳定、可解释。这是质检关卡可信的前置地基，排在跨源矛盾检测(v0.3.0)与评测集(v0.4.0)之前。**注：seed+多采样投票已验证对 DeepSeek 无效（复杂判定不尊重 seed、边界内容投票必平局），不采用。** → **v0.4.1 落地**：`core/judgment.py` 用 D-S 融合逐条证据→文档级确定性结论（真/假/可疑），同输入必得同结论；`flows/refine.py` 接入覆盖 `truthfulness.label`，`assess.py` 退为参考。 |
| 域内外有别误伤 | **v0.3.0** | 酷家乐专属技巧在领域内真、放通用可能错；加领域上下文防误伤 |
| 全新说法无处印证 | **v0.3.0** | 刚出新方法网上无第二来源，跨源统计用不上，标「未印证」而非真假 |
| ★ **联网深验 Layer3（外部证据升级判定）** | **规模期（v0.5.0 后，#2 评测集之后）** | 对 `grounded=False` 或 MiniCheck=unsupported 的**公开事实主张**，检索外部证据（搜索 API / ClaimReview 事实核查库 / 熔知知识库）取 top-k 片段作 docs → MiniCheck(claim, 片段) 判 supported/refuted → 把"视频无证据"升级为"网上查了是真的/假的"。属蓝图"规模期"能力（非 MVP），优先级低于抽主张稳定性(v0.4.2)与评测集(#2)。需先解决：检索源选择、中文检索片段质量、与 D-S 融合的接入点（把 Layer3 结论作为新证据源喂 §6.2 D-S） |
| ★ **B 类大模型级联核查（置信度路由 + 难例升级）** | **规模期（#2 评测集建成后，与 Layer3 联网深验同期演进）** | 当前 Layer2 用 **mDeBERTa-XNLI**（便宜·确定·全量）逐条验真，但本地 NLI **只比字幕**，判不了"需外部世界知识"的断言（如"月流水五六百万是否靠谱"）。引入 **B 类生成式大模型**（DeepSeekFakeNews-LLM-7B 等）作**升级核查**：mDeBERTa 置信度 ≥0.8 直接采纳；低置信 / neutral 的难例升级给 B 类大模型 + 联网检索（Layer3）做深度核查，最后 Judge 证据融合出文档结论。行业实践（DeepSciVerify 证据升级 / PCC 置信度自适应路由 / LLM Cascade 研究）证实时可省 **up to 79.5% 成本且保 90% 质量**（前提：校验器便宜且确定——mDeBERTa 正好符合）。B 类也作**标注集生成器**反哺小模型（造训练数据提升中文 NLI 准确率）。**不当 Layer2 主角**（慢/贵/每次生成非绝对确定），只当"疑难顾问 + 数据工厂"。候选与比较计划见 `docs/RESEARCH-TRUTH-MODELS-CN-2026-07-17.md`。 |
| 伪造证据 | **v0.6.0** | AI 假截图、假数据图、深度伪造——统计只查文字数值，查不了图真假（远期多模态） |
| 评分主观偏见 | **v0.5.0** | 文案/结构/逻辑分是 LLM 审美，非客观真理——报告注明「这是风格分不是质量分」 |

### 6.3 提炼出的东西
| 课题 | 目标版本 | 说明 |
|---|---|---|
| 过时 SOP | **v0.3.0** | 2023 方法 2026 可能失效（与时效判定重叠），产出时顺手标时效风险 |
| 多冲突 SOP | **v0.3.0** | 不同来源步骤打架，提炼阶段提示「存在冲突版本」（与冲突仲裁重叠） |
| SOP 未验证 | **v1.0.0** | 产出标准步骤但没真跑过，与 Rubedo 闭环验证（真跑通验证） |

### 6.4 引用 / 变现的延伸
| 课题 | 目标版本 | 说明 |
|---|---|---|
| 引用未核实 | **v0.6.0** | 标了「推荐《XXX》书/某网址」但没验证真存在、真说过他声称的话（可能被断章取义当权威） |
| ★ 变现 ≠ 差内容护栏 | **v0.1.0 起步 / v0.6.0 深化** | 卖课不一定假、免费不一定真；变现标注不能和「可疑」画等号，报告分开呈现 |
| 软广识别 | **v0.6.0** | 比硬卖课难的「软广」（看似分享实则种草），卖课话术库主要抓硬广 |

### 6.5 用起来的闭环
| 课题 | 目标版本 | 说明 |
|---|---|---|
| 反馈回路 | **v0.6.0** | 你看完觉得「它判错了」，炼真记住纠正、下次更准（规模期学习回路） |
| 人肉覆盖 | **v0.6.0** | 你明知标「可疑」但觉得可用，一键「我信这个」并保留决定（UI） |
| 批量总览看板 | **v0.6.0** | 炼了 100 条后「哪些最值得做」汇总，而非 100 份报告散着 |
| 成本账 | **v0.6.0** | 每条调几次 LLM、花多少钱——一人公司要算账 |

### 6.6 怎么知道炼真自己靠谱
| 课题 | 目标版本 | 说明 |
|---|---|---|
| ★ 可解释到根因 | **v0.5.0** | 标「可疑」能点开看「因为第 X 条证据不足 / 数值前后矛盾」，否则不敢信（报告钻取） |
| ★ **#2 标注评测集（设计 + 建设）** | **设计进 v0.4.2 路线图 / 建设 v0.5.0** | 需一小批用户亲自标过「真/假/好」的样本当考题，定期打分证明炼真判得对。**设计文档待写**（用户已批准：先设计"评测集长什么样"——样本量 10~20 条起步、每条记字段：主张原文/真·假·存疑/视频内有无证据支撑/出自哪个 ts；存储格式便于自动比对；打分规则）。**它同时是 v0.4.2 预设参数的调参依据**——#2 建成后回测调 CE0 权重与 CE1 的 N/K（用户拍板"2完成后调整参数"）。建设与验收：在带标准答案的数据上测整条流水线准确率/召回率，而非仅看标量标签 |

### 6.7 战略层可加的评分维度
| 课题 | 目标版本 | 说明 |
|---|---|---|
| ★ 新颖度 | **v0.6.0** | 这条是老生常谈还是新打法？对你「新」往往更值钱（维度扩展） |
| ★ 上手门槛 / 前置成本 | **v0.6.0** | 做这事要多少工具/技能/钱？帮你判断「我现在能不能做」（维度扩展） |

> **排期原则**：★ 优先项在 v0.5.0 前即埋种子（报告注记 / 进料预处理 / 维度字段预留）；其余按上表归属版本。本区随路线演进，进入对应版本时拆为具体任务（见第四节）。

### 6.8 旧代码遗产（Legacy Asset，对应 v0.3.0 跨源矛盾检测）

> 来源：旧 `shiyao222333-afk/albedo` 仓库（2026-07-11 前存在，曾是一套「跨源矛盾检测引擎」蓝图脚手架）。2026-07-11 已克隆完整备份至本地 `D:\albedo-old`（含 git 历史），GitHub 上的 `albedo` 已被 v0.2.0 强制覆盖。详细分析见 `docs/ALBEDO-LEGACY-CODE-ANALYSIS.md`。

**它是什么**：流水线 `claim_extractor → nli_detector → ds_fusion → tms → report`，不是空壳——核心模块是真代码（声明提取 / NLI 矛盾判定 / D-S 证据融合 / JTMS 信念网络）。

**与现 v0.2.0 路线的关系**：现 v0.2.0 = **单条内容可信度鉴定**（入库前质检，MVP）；旧代码 = **跨源矛盾检测**（多个来源互相印证 / 冲突仲裁）= 蓝图明确「规模期才做」（见 §三 v0.3.0）。**二者不冲突——旧代码是未来 v0.3.0 的现成地基，届时直接搬可用模块，不必从零写。**

| 模块（备份于 `D:\albedo-old`） | 功能 | 可复用性 | 对应未来版本 |
|---|---|---|---|
| `ds_fusion.py` | Dempster-Shafer 证据融合（纯 numpy，数学规范） | ✅ 直接复用 | v0.3.0 跨源共识 / 冲突仲裁底层引擎 |
| `tms.py` | JTMS 信念网络（纯 Python，节点/论证/传播/矛盾/衰减） | ✅ 直接复用 | v0.3.0 冲突传播 / 矛盾追踪 |
| `claim_extractor.py` | 声明提取（httpx + LLM，JSON 容错完整） | ✅ 改造复用 | v0.3.0 跨源输入预处理 |
| `nli_detector.py` | NLI 矛盾判定（transformers + XNLI 模型） | ⚠️ 需装重型 ML（torch + 下载模型，RTX3080 可跑） | v0.3.0 矛盾判定（可选增强） |
| `app.py` / `pages/` / `prompts/` / `config/` / `utils/` | Streamlit 多页脚手架 | ❌ 不搬（路线已选单报告 ADR-004，当前 `app.py` 另立） | — |

---

## 七、决策记录索引（ADR）

| ADR | 标题 | 一句话 | 文件 |
|---|---|---|---|
| ADR-002 | 范围扩张 | 多维鉴定 + 多源输入 + 平台信号归一化 + 文本类型感知 | `docs/ADR-002-SCOPE-EXPANSION.md` |
| ADR-003 | 产出形态 + 内容标注扩展 | 双输出 / 网页 / 变现 / 引用（**已被 ADR-004 部分取代**） | `docs/ADR-003-OUTPUT-FORM-AND-ANNOTATION.md` |
| ADR-004 | 取消双输出 | 以人能看的鉴定报告为主交付物，不另维护结构化 JSON 双输出 | `docs/ADR-004-DROP-DUAL-OUTPUT.md` |
| ADR-005 | 入库就绪 | 单一报告内嵌 `ingestion_meta`，预填熔知分面，入库直读直存 | `docs/ADR-005-INGESTION-READY-REPORT.md` |

---

## 八、用户未来设想（2026-07-17 确认，列入路线图）

> 来源：用户于 2026-07-17 提出的 4 点方向级设想，已逐条确认「全部列入路线图」。
> 定位：高于「版本任务」的**方向级**设想，不替代第六节的 22 项已排期课题；其中多项与现有计划条目对齐（见各条「与现有计划关系」），本节能把它作为用户长期方向固化、便于将来进入对应版本时展开任务。

### 设想一：多平台入口扩展（从「只认 B站」到多源）
- **用户原话**：现在只支持 B站，未来要支持小红书文案等。
- **含义**：炼真入口从「仅 B站视频字幕」扩展到小红书文案、文章、网页等多源；进门前由各平台适配器统一转成文字 + 文本类型标记，再走同一套分析。
- **与现有计划关系**：对齐 5.1 数据契约 `text_type`（已含 `social_post`/`article`/`webpage`）+ 6.1「多题材/多文件格式兼容」（v0.5.0 起）+ BLUEPRINT §二⑤（平台无关、认文本类型）。本设想把它**明确固化**为长期方向——小红书等为首批扩展目标。
- **落点版本**：v0.5.0 起（随 Nigredo 适配器扩展）+ v1.1.0 多适配器对接。

### 设想二：分析方法跨文件类型复用（一次积累，多处通用）
- **用户原话**：分析方法对不同文件原理应该共用，比如文章分析也可以分内容和形式；现在 B站视频分析是技术积累，未来不用完全重新开发。
- **含义**：分析方法是「平台/文件类型无关」的，入口才平台相关。B站视频分析是先做的「技术积累/练兵」，文章、文案、网页来了复用同一套「内容线 + 形式线 + 验真线」三轨框架，不从头写。
- **与现有计划关系**：对齐 BLUEPRINT §二⑤（炼真不绑平台、认文本类型）+ 2.2 护城河②（平台无关认知精炼 + 文本类型感知）+ A2.3 结构类型注册表（插拔即扩）+ 6.1 多题材兼容。本设想确认「三轨框架的平台无关性」是长期架构原则。
- **落点版本**：架构原则（现在即遵循），扩展随 v0.5.0 多题材兼容 + v1.1.0。

### 设想三：与熔知知识库联动做「矛盾检测」
- **用户原话**：随着熔知知识库里面内容越来越多，未来炼真的验证环节需要和知识库里面的内容比较有没有矛盾的地方。
- **含义**：验真从「孤立判断这条对不对」升级为「和已知知识比，看打不打架」——拿新内容与熔知库已有内容比对矛盾。
- **与现有计划关系**：**正是** BLUEPRINT §二「将来会做 · 跨来源矛盾检测」+ 6.2 / 6.8（v0.3.0 跨源比对引擎、冲突仲裁，旧代码 `D:\albedo-old` 现成地基）+ v0.5.0 后联网深验 Layer3（检索源含熔知知识库）。用户已确认归类无误。
- **落点版本**：规模期（v0.3.0 跨源比对引擎预留 → v0.5.0 后 Layer3 接熔知库）→ v1.1.0 五器合体。
- ⚠️ 跨项目：需炼真↔熔知接口（归「五器耦合」阶段，等两边各自可用后做，遵守跨项目边界铁律）。

### 设想四：增强「内容 + 形式」分析法，方便学习模仿
- **用户原话**：未来进一步增强内容和形式分析的方法，方便学习模仿。
- **含义**：从「判断好坏」升级到「教人怎么做好」——把「好在哪 / 怎么做到的」讲得更透、更结构化、可直接照抄照学（深化优点分析的形式轴 `format_reusable` / `presentation_craft` + 内容轴可复用步骤）。
- **与现有计划关系**：对齐 A1.4/A1.5 形式轴（表达形式质量 / 格式可复用）+ 2.1 竞品借鉴（skill-from-masters 方法萃取）+ 6.7 新颖度/门槛维度（间接支撑「值不值得学」）。本设想把它明确为「分析报告可学习性」的长期深化方向。
- **落点版本**：v0.6.0 智能维度（新颖度/门槛）+ 持续深化优点分析方法。

---

> 记录方式说明：以上 4 条为**方向级**设想，已确认列入路线图；具体任务拆解在对应落点版本进入时展开（沿用第四节模式），不在此预先拆任务，避免与第六节 22 课题重复排期。

---

## 九、研究文档索引（docs/ 全部研究成果）

> 炼真的每个能力都由调研 / 设计 / 审计文档驱动，全部存于 `docs/`。本索引按主题汇总，便于追溯「某次改动背后依据了什么研究」。**新增研究文档请在本节补登记行**（文件名 + 日期 + 一句话主题）。

**一、立项与遗留代码**
| 文档 | 日期 | 主题 |
|---|---|---|
| `ALBEDO-RESEARCH-2026-07-09.md` | 2026-07-09 | 立项调研：对标 pangu / nuwa / OpenFactCheck / TubeScribed + 竞品全景，划定炼真边界 |
| `ALBEDO-LEGACY-CODE-ANALYSIS-2026-07-09.md` | 2026-07-09 | 遗留代码梳理（含 mDeBERTa 同款 `nli_detector` 已跑通线索） |

**二、内容线研究**
| 文档 | 日期 | 主题 |
|---|---|---|
| `RESEARCH-CONTENT-TRACK-2026-07-15.md` | 2026-07-15 | 内容线设计：分类 / 关键句锚定 / 按类型萃取 / 保真自检依据 |
| `RESEARCH-CONTENT-SUMMARY-2026-07-15.md` | 2026-07-15 | 内容摘要（中性"讲什么"）设计 |
| `RESEARCH-DATA-ANALYSIS-2026-07-15.md` | 2026-07-15 | 数据 / 竞品分析（内容维度） |
| `RESEARCH-DATA-ANALYSIS-TWOTRACKS-2026-07-15.md` | 2026-07-15 | 双轨（内容 + 形式）数据对照分析 |

**三、形式线研究**
| 文档 | 日期 | 主题 |
|---|---|---|
| `RESEARCH-FORM-TRACK-2026-07-16.md` | 2026-07-16 | 形式线：钩子 / 叙事 / 节奏 / 人设 / 修辞 / 模板 / 情绪客观拆解方法 |

**四、验真方法研究（5 篇）**
| 文档 | 日期 | 主题 |
|---|---|---|
| `RESEARCH-TRUTH-VERIFICATION-2026-07-15.md` | 2026-07-15 | 验真方法论 V1（真假二分 + 统计手段） |
| `RESEARCH-TRUTH-VERIFICATION-V2-2026-07-15.md` | 2026-07-15 | 验真方法论 V2（引入证据链雏形） |
| `RESEARCH-TRUTH-VERIFICATION-V3-GAPS-2026-07-15.md` | 2026-07-15 | 验真方法论 V3 + 暴露的缺口（GAP 清单） |
| `RESEARCH-TRUTH-METHODS-AUDIT-2026-07-16.md` | 2026-07-16 | 验真方法审计：对照 PolitiFact / FActScore / SAFE 找差距 |
| `RESEARCH-TRUTH-STABILITY-QUALITY-2026-07-16.md` | 2026-07-16 | 验真稳定性与质量评估（抖动根因分类） |

**五、中文验真模型选型**
| 文档 | 日期 | 主题 |
|---|---|---|
| `RESEARCH-TRUTH-MODELS-CN-2026-07-17.md` | 2026-07-17 | 8 个中文友好验真候选对比，选定 mDeBERTa-XNLI 依据 + 未来比较计划 |

**六、主张抽取设计**
| 文档 | 日期 | 主题 |
|---|---|---|
| `DESIGN-CLAIM-EXTRACTION-2026-07-16.md` | 2026-07-16 | 主张抽取设计 V1（自一致性并集 + CE0 骨架约束） |
| `DESIGN-CLAIM-EXTRACTION-V2-2026-07-16.md` | 2026-07-16 | 主张抽取设计 V2（补 checkworthiness 过滤 + 去重） |

**七、韧性 LLM 设计**
| 文档 | 日期 | 主题 |
|---|---|---|
| `DESIGN-RESILIENT-LLM-2026-07-16.md` | 2026-07-16 | 韧性层设计：空响应 / 截断 / 漂移根因与对策 |
| `REVIEW-RESILIENT-2026-07-17.md` | 2026-07-17 | 韧性层代码审查报告（火眼眼格式） |

**八、过滤器审计**
| 文档 | 日期 | 主题 |
|---|---|---|
| `FILTER-AUDIT-2026-07-17.md` | 2026-07-17 | 过滤器审计：盘点全部硬删点，确立「隔离不销毁」原则 + 硬删留痕审计 |
| `OVERVIEW-AUDIT-FIXES-2026-07-17.md` | 2026-07-17 | 审计修复总览（CE3 标记不删 / guard 回退 / 信任分反转等） |
| `OVERVIEW-CE0-AUDIT-2026-07-16.md` | 2026-07-16 | CE0 形式信号骨架审计（前倾偏差 + 时间桶覆盖） |
| `AUDIT-DELIVERY-GAP-2026-07-16.md` | 2026-07-16 | 交付缺口审计（报告维度缺失 / 降级不透明） |

**九、架构决策记录（ADR）**
| 文档 | 日期 | 主题 |
|---|---|---|
| `ADR-002-SCOPE-EXPANSION.md` | 2026-07-09 | 范围扩展决策 |
| `ADR-003-OUTPUT-FORM-AND-ANNOTATION.md` | 2026-07-09 | 输出形式与标注决策 |
| `ADR-004-DROP-DUAL-OUTPUT.md` | 2026-07-09 | 取消双输出（只交付单报告） |
| `ADR-005-INGESTION-READY-REPORT.md` | 2026-07-09 | 入库就绪报告（`ingestion_meta` 预填熔知分面） |

**十、状态记录**
| 文档 | 日期 | 主题 |
|---|---|---|
| `STATUS-2026-07-17.md` | 2026-07-17 | 当日状态快照（进度 / 待办 / 铁律） |
