# Agent Memory 文献调研 2025–2026：从历史召回到可验证的行动记忆

**核查日期：2026-12-21｜范围：14 篇定向样本，不是全量系统综述。** 纳入直接研究 LLM Agent / 交互助手的记忆写入、表示、检索、更新、经验复用或相应评测的论文。排除只扩展上下文窗口、只改 KV cache、只做普通文档 RAG 的工作。按**正式发表年**计，预印本初次出现的年份可不同。每篇均链接英文原始 Abstract 或全文；下文 Abstract 为中文意译摘要，不逐字转录。机构按论文署名，非作者当前任职。公开代码指可访问的作者实现、组件或评测代码；未运行第三方代码，也不把开放代码等同于免费复现。

## 1. 样本统计与研究路线

| 会刊 | 收录 | 有可访问的作者代码或公开组件 |
|---|---:|---:|
| ICLR 2025 | 1 | 1 |
| NeurIPS 2025 | 2 | 2 |
| ICLR 2026 | 4 | 4 |
| NeurIPS 2026 | 4 | 3 |
| 其他相关对照：ICML 2025、EMNLP 2025、arXiv 2025 | 3 | 3 |
| **合计** | **14** | **13** |

按主要贡献去重计数：**记忆表示/组织与生命周期 6**（02、04、07、12、13、14）；**经验复用与自适应 5**（03、05、08、10、11）；**基准与测量 3**（01、06、09）。这是样本分布，不是领域发文占比。2026 NeurIPS 的论文录用另以[官方会议索引](https://neurips.cc/Downloads/2026)核对；展望项 MemCode 不计入公开代码数量。Zep 的开放部分是 Graphiti 核心，不是托管服务全栈。

| 需要回答的问题 | 先读什么 |
|---|---|
| 离散语义码／生成式记忆已有多接近？ | **MemCode** 对离散语义表示，**MemGen** 对推理时生成的潜记忆，**A-Mem** 对动态关联。三者的表示与用途不同。 |
| 记忆如何影响下一步网页动作？ | **Agent Workflow Memory、ReasoningBank**：前者学习可重用流程，后者从成功与失败中抽取策略。 |
| 如何知道记忆真的在增长、更新、迁移？ | **EvoMemBench、MemoryAgentBench、LongMemEval**：区分任务内/跨任务、事实/执行、更新/过期与无证据时的弃答。 |
| 如何处理版本、历史有效性、低延迟？ | **Zep/Graphiti、LightMem、MemoryOS**。它们分别关注双时间图谱、整合成本与分层留存。 |
| 学的是记忆内容、使用价值，还是写法？ | **ReasoningBank** 积累策略，**MemRL** 学使用哪条经验，**MemSkill** 学选择和演化记忆操作。 |

## 2. 逐篇分析

### 01｜LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory
**ICLR 2025｜机构：UCLA、Tencent AI Lab Seattle、UC San Diego。** [正式论文与英文 Abstract](https://proceedings.iclr.cc/paper_files/paper/2025/hash/d813d324dbf0598bbdc9c8e79740ed01-Abstract-Conference.html) · [署名页](https://arxiv.org/html/2410.10813) · [代码与数据](https://github.com/xiaowu0162/LongMemEval)
- **Abstract：** 用 500 个经过筛选和构造的问题和可扩展的多会话历史，评估助手提取信息、跨会话推理、时间推理、处理知识更新和无证据时弃答的能力。结果表明长历史中记忆仍是弱点。
- **问题 → 思路 → 方法：** 对话助手能否跟踪用户事实，而不仅是在长文本里找词？构造带时间的会话并将证据分散到多轮，比较索引、检索和阅读阶段。适合检验“记得对”，不测浏览器下一步决策。

### 02｜A-Mem: Agentic Memory for LLM Agents
**NeurIPS 2025｜机构：Rutgers University、AIOS Foundation；另有独立研究者。** [正式论文与英文 Abstract](https://proceedings.neurips.cc/paper_files/paper/2025/hash/19909c36f51abc4856b4560aff3d36d6-Abstract-Conference.html) · [署名版本](https://arxiv.org/html/2502.12110) · [实验实现](https://github.com/WujiangXu/A-mem)
- **Abstract：** 让新记忆成为带关键词、标签和上下文的结构化笔记，与历史笔记建立关联，并随新经验调整已有笔记。作者在多个基础模型上比较这种动态组织与既有基线。
- **问题 → 思路 → 方法：** 固定条目与孤立检索难以适应不断累积的经历。借鉴卡片盒方法，把笔记链接和历史表征修订纳入写入流程。相关笔记互联不等同于任务级授权、时效或证据版本控制。

### 03｜G-Memory: Tracing Hierarchical Memory for Multi-Agent Systems
**NeurIPS 2025｜机构：NUS、同济大学、NTU、武汉大学、A*STAR。** [正式论文与英文 Abstract](https://proceedings.neurips.cc/paper_files/paper/2025/hash/136a45cd9b841bf785625709a19c6508-Abstract-Conference.html) · [署名页](https://papers.neurips.cc/paper_files/paper/2025/file/136a45cd9b841bf785625709a19c6508-Paper-Conference.pdf) · [代码](https://github.com/bingreeky/GMemory)
- **Abstract：** 多智能体系统只保留结果，容易丢失有效的协作过程。作者将可迁移经验和细粒度交互分层组织，按新任务同时取回两者，并在任务后更新。
- **问题 → 思路 → 方法：** 如何记住团队如何协作，而不只是答案？建立洞见图、查询图、交互图，围绕相似任务向上找经验、向下找关键对话。适合共享协作经验；不负责执行跨角色访问权限。

### 04｜LightMem: Lightweight and Efficient Memory-Augmented Generation
**ICLR 2026｜机构：浙江大学、NUS、南京大学软件新技术国家重点实验室（作者公开稿署名）。** [正式论文与英文 Abstract](https://proceedings.iclr.cc/paper_files/paper/2026/hash/a05b72653ec5b473732129829ae04195-Abstract-Conference.html) · [署名版本](https://arxiv.org/html/2510.18866) · [代码](https://github.com/zjunlp/LightMem)
- **Abstract：** 正式会刊将 LightMem 描述为轻量三阶段记忆：过滤并按主题分组、用短时记忆整理内容、在离线阶段完成长期整合。作者在 LongMemEval 报告准确率和开销的改善。
- **问题 → 思路 → 方法：** 怎样避免每轮都执行昂贵的整合？拆开在线写入/读取与后台整合，保留主题化结构。会刊摘要、作者后续文稿与维护中代码的表述有版本差异，复现应钉住提交和配置，不能把不同版本的结果混用。

### 05｜ReasoningBank: Scaling Agent Self-Evolving with Reasoning Memory
**ICLR 2026｜机构：UIUC、Google Cloud AI Research、Google Cloud AI、Yale University。** [会议论文与英文 Abstract](https://openreview.net/pdf?id=jL7fwchScm#page=1) · [作者项目说明](https://research.google/blog/reasoningbank-enabling-agents-to-learn-from-experience/) · [代码](https://github.com/google-research/reasoning-bank)
- **Abstract：** Agent 从自己判断成功和失败的交互中抽取可复用推理策略，后续任务检索并更新经验库。MATTS 增加测试时探索，给经验抽取提供多样轨迹。
- **问题 → 思路 → 方法：** 如何避免每次从零开始、重犯同一个错误？把过去轨迹改写成策略知识，成功和失败均作为来源；将记忆与测试时多次尝试结合。项目包含 WebArena、SWE-bench；须区分“多试几次”与“有更好记忆”各自带来的收益。

### 06｜Evaluating Memory in LLM Agents via Incremental Multi-Turn Interactions
**ICLR 2026｜机构：UC San Diego。** [正式论文与英文 Abstract](https://proceedings.iclr.cc/paper_files/paper/2026/hash/fd1eff9dd295df50a41f2521942fa31d-Abstract.html) · [署名页](https://openreview.net/pdf/d521fe9beb913e6b527dd100f94b0329412ca274.pdf#page=1) · [代码与数据](https://github.com/HUST-AI-HYZ/MemoryAgentBench)
- **Abstract：** MemoryAgentBench 把信息分批交给 Agent，考察准确检索、测试时学习、长程理解与选择性遗忘。简单长上下文、RAG 与外部记忆系统没有在作者所测的四项能力上全面胜出。
- **问题 → 思路 → 方法：** 静态长文 QA 无法反映在线增长的记忆。将已有长文本和新增样例转成增量多轮序列，按能力分测。基准的“遗忘”指标与现实系统可证明的数据删除不是同一件事。

### 07｜MemGen: Weaving Generative Latent Memory for Self-Evolving Agents
**ICLR 2026｜机构：NUS。** [会议论文与英文 Abstract](https://openreview.net/pdf/5502f3ee13172b87f448fa27ffdf174d66216628.pdf#page=1) · [代码](https://github.com/bingreeky/MemGen)
- **Abstract：** 在模型推理过程中，触发模块判断何时使用记忆，生成模块按当前状态构造一段机器可读的潜在 token。作者报告其在多项任务中的收益与跨域表现。
- **问题 → 思路 → 方法：** 外部检索只读已有条目，权重微调又难在推理中灵活调用；能否把记忆变成当前推理按需生成的一部分？以 memory trigger 与 weaver 生成并注入潜变量。它是**生成隐表示来辅助推理**，不等于生成可回查历史事件的离散地址。

### 08｜MemRL: Self-Evolving Agents via Runtime Reinforcement Learning on Episodic Memory
**NeurIPS 2026｜机构：上海交通大学、西安电子科技大学、NUS、上海创智学院、MemTensor、中国科学技术大学。** [会议索引](https://neurips.cc/Downloads/2026#:~:text=MemRL%3A) · [论文与英文 Abstract](https://arxiv.org/abs/2601.03192) · [署名与方法](https://arxiv.org/html/2601.03192) · [代码](https://github.com/MemTensor/MemRL)
- **Abstract：** 保持基础模型权重不变，以环境反馈提高情节记忆的使用价值估计。两阶段检索先筛相关经验，再选对任务更有帮助的策略，作者在知识、编程和交互任务上评估。
- **问题 → 思路 → 方法：** 相似经历不一定能带来成功。将语义相关性用于召回、经验效用用于选择，运行时更新价值。学的是“记忆值不值得用”，不等于给动作授权，也不等于学习离散码本。

### 09｜EvoMemBench: Benchmarking Agent Memory from a Self-Evolving Perspective
**NeurIPS 2026｜机构：香港科技大学（广州）、北京邮电大学、北京理工大学、Createlink Technology。** [官方海报索引](https://neurips.cc/Downloads/2026#:~:text=EvoMemBench%3A) · [论文与英文 Abstract](https://arxiv.org/abs/2605.18421) · [署名](https://arxiv.org/html/2605.18421) · [代码与数据](https://github.com/DSAIL-Memory/EvoMemBench)
- **Abstract：** 在统一协议下，按记忆范围（任务内/跨任务）和记忆内容（知识/执行）形成四类场景，并用 15 种代表性方法与强长上下文基线比较。不同类型对记忆的需求与收益不同。
- **问题 → 思路 → 方法：** 单次问答成绩无法说明 Agent 是否随经验积累变强。用 2×2 场景分开检验更新和复用。项目自身的合成试验主要落在任务内的证据与执行决策，不能借这个分类声称已测了跨任务迁移。

### 10｜MemSkill: Learning and Evolving Memory Skills for Self-Evolving Agents
**NeurIPS 2026｜机构：NTU、UIUC、University of Illinois Chicago、清华大学。** [会议索引](https://neurips.cc/Downloads/2026#:~:text=MemSkill%3A) · [论文与英文 Abstract](https://arxiv.org/abs/2602.02474) · [署名与方法](https://arxiv.org/html/2602.02474) · [代码](https://github.com/ViktorAxelsen/MemSkill)
- **Abstract：** 将固定的记忆抽取、整合与修订改成可学习、可演化的技能。控制器选择技能，语言模型执行；设计器根据失败案例提出修订或新技能。
- **问题 → 思路 → 方法：** 固定写入规则对不同任务都一样，会怎样丢掉有用信息？把“如何写记忆”本身作为可选择和演化的对象。应与“把旧成功轨迹变成下一次任务的工作技能”分开：一者演化写法，另一者演化执行知识。

### 11｜Agent Workflow Memory
**ICML 2025｜机构：Carnegie Mellon University、MIT。** [PMLR 论文与英文 Abstract](https://proceedings.mlr.press/v267/wang25bx.html) · [署名](https://arxiv.org/html/2409.07429) · [代码](https://github.com/zorazrw/agent-workflow-memory)
- **Abstract：** 网页导航中的长动作序列可以抽象成可复用流程。作者分别在离线示例和在线任务中归纳工作流，并在 Mind2Web、WebArena 测试执行与泛化。
- **问题 → 思路 → 方法：** 旧导航全过程噪声多又难迁移；抽象子流程，随后用其指导行动。适合检验“记住怎么做”。相同流程能否沿用，还要独立检查条款、页面版本与用户授权。

### 12｜Memory OS of AI Agent
**EMNLP 2025｜机构：北京邮电大学、Tencent AI Lab。** [ACL Anthology 论文与英文 Abstract](https://aclanthology.org/2025.emnlp-main.1318/) · [署名页](https://aclanthology.org/2025.emnlp-main.1318.pdf#page=1) · [代码](https://github.com/BAI-LAB/MemoryOS)
- **Abstract：** 为跨会话个性化引入操作系统式的记忆管理，把近期对话、中期片段和长期个体信息分层，并协同处理存储、更新、检索和生成。
- **问题 → 思路 → 方法：** 有限资源下，什么内容应留在快速上下文、什么应升级为长期记忆？按短/中/长分层和迁移。留存策略与事实是否仍有效是独立维度。

### 13｜Zep: A Temporal Knowledge Graph Architecture for Agent Memory
**arXiv 2025｜机构：Zep AI。** [论文与英文 Abstract](https://arxiv.org/abs/2501.13956) · [署名与方法](https://arxiv.org/html/2501.13956) · [Graphiti 核心代码](https://github.com/getzep/graphiti)
- **Abstract：** Graphiti 把对话与结构化业务事件写成具有时间信息的图谱，保留关系如何随时间变化，以支持依赖历史与当前状态的问答。
- **问题 → 思路 → 方法：** 语义相近的旧事实会在发生更新后被误用。用双时间区分事实何时成立、系统何时获知，再对冲突事实记失效时间，结合图与混合检索。是显式时效的对照，不是把时间编码进生成式记忆 ID。

### 14｜MemCode: Discrete Semantic Representations for Long-Term Agent Memory
**NeurIPS 2026｜机构：同济大学、WorldMind。代码状态：本轮未核实可访问的作者实现，不列入公开代码清单。** [会议索引](https://neurips.cc/Downloads/2026#:~:text=MemCode%3A) · [论文与英文 Abstract](https://arxiv.org/abs/2610.19472) · [署名与方法](https://arxiv.org/html/2610.19472)
- **Abstract：** 将对话转为可独立检索的原子记忆，映射到可学习离散码本，结合码共现和向量相似性寻找证据。把在线原子写入与离线整合分开，并保留回溯来源的指针。
- **问题 → 思路 → 方法：** 向量可能漏掉表面不相似但逻辑相关的线索，原始片段也常依赖上下文。通过原子化、离散语义量化、码共现扩展和来源回查补足。从论文看，它是本样本中对**学习离散语义码**最直接的前作；不能将它等同于按时间和授权约束生成下一步所需证据地址。

## 3. 主挑战与研究方向

| 挑战 | 已有方向 | 下一步应测什么 |
|---|---|---|
| **粒度与表示：** 摘要省预算，却可能抹掉决定后续动作的条款、实体和版本。 | 原子记忆＋离散码（MemCode）、动态笔记（A-Mem）、按需潜表示（MemGen）。 | 独立比较切分和编码；在相同写入/读取预算下测证据召回及遗漏字段导致的决策错误。 |
| **时效与修订：** 支持过某个结论的旧证据，今天可能已过期。 | 知识更新与弃答（LongMemEval）、选择性遗忘（MemoryAgentBench）、双时间图（Zep）。 | 分开统计当前/历史问题，跟踪纠正延迟、过期命中、撤回后残留；保持事件时间与记录时间可追溯。 |
| **相关不等于有用：** 找到相似经验不代表它能改善下一步。 | 工作流归纳（AWM）、正反经验蒸馏（ReasoningBank）、反馈加权（MemRL）、写法演化（MemSkill）。 | 固定行动模型和可见证据预算，分别量化事实召回、策略迁移和最终任务收益。比较错误经验是否持续放大。 |
| **长期可扩展性：** 在线写入、后台整合与检索都产生支出。 | 在线/离线解耦（LightMem、MemCode）、多级生命周期（MemoryOS）。 | 分别报写入、更新、查询和最终推理的 token、模型调用、延迟和存储；长上下文和预算匹配 RAG 都要作为基线。 |
| **权限与出处：** 读到过去的决定，不等于有权在当前任务执行。 | 图谱出处与时间、协作轨迹（G-Memory、Zep）。 | 将事实、偏好、操作授权分开，测试跨任务错用、撤权后误继续、应核对/应交回用户却未交回；独立于召回率报告。 |
| **评测可比性：** 不同任务、打分模型和预算会影响排行榜。 | LongMemEval、MemoryAgentBench 和 EvoMemBench 提供互补协议。 | 同模型、同候选证据、同预算、同任务划分；同时报告成功率、证据正确性、合适的弃答和成本。 |

## 4. 对本仓库的定位

**不要把贡献写成「首次用离散码做 Agent Memory」。** MemCode 已直接覆盖可学习离散表示，MemGen 已覆盖生成式潜记忆，Graphiti 已覆盖显式时间与事实失效。更清楚的研究问题是：

> **当网页任务的条款、版本或授权发生变化时，生成式记忆地址能否在有限预算内找回当前可用、可溯源的证据，并帮助 Agent 做出继续、核对或交回用户的正确决定？**

用三种对照拆出贡献：**同样的方式切分事件**，比较强混合检索、加入显式时间与作用域的结构化检索、再加入学习式或生成式地址；保持底层证据、权限检查和行动解码一致。只有当地址策略在同预算下改善了决策、或者在同可靠性下降低开销，才有依据说编码增加了价值。对用户偏好和程序性工作流可另设跨任务评测，不能与当前任务的证据检索混报。

[公开 Pilot 0](../pilot/REPORT.md) 的 40 个 held-out 合成例中，事件切分＋手工码 40/40、事件切分＋稀疏 TF-IDF 24/40，两组固定切分均 12/40。这个差异受固定窗口与证据交付预算、手工码的显式作用域先验影响；实验未学习码本、未做生成式索引、未验证跨任务迁移。更关键的是，手工码组在 guard 之前对 4 个无效授权例都提出了继续；完整召回不能替代授权检查。**下一轮优先补等信息、等预算的强基线，再判断是否值得训练生成式索引。**
