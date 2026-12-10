**Web Agent 生成式记忆 · Pilot 0**

这是已实际执行的 Python 标准库合成实验。三个虚构场景、120 个可重置 case，同批 case 比较固定切片/决策事件切分 × 稀疏 TF-IDF/手工组合离散码；40 个 held-out case 保持 20 个匹配对。结果和限制见 [REPORT.md](REPORT.md)，逐例结果见 [CSV](results/per_case.csv) 与 [JSON](results/per_case.json)。实验没有训练生成式模型或学习码本，没有 RL，也不连接真实网站、账号或交易。

从仓库根目录执行下面这一个用户入口即可复跑。需要 Python 3.10+，记录运行版本为 3.12.16；无需安装依赖。它读取已提交的冻结 fixtures/split，先核对 manifest 的代码与输入 SHA，再将结果写到指定新目录：

```bash
python3 -m pilot.run run --output /tmp/web-agent-pilot0-rerun
```

测试命令：

```bash
python3 -m unittest discover -s pilot/tests -v
```

22 项测试覆盖独立期望、split/匹配组、未来信息排除、白名单、作用域、证据预算、证据缺失/冲突、grant/revoke 顺序、使用一次许可的消耗、重复提交阻止与 reset。查看冻结输入完整性也可执行 `python3 -m pilot.run check`。仓库内已有 `data/manifest.json`；复现时不要运行 `freeze` 或重写 manifest。输入或代码改动会被哈希检查拒绝，新实验应另设有版本的目录并重新预注册。

主要文件：

- [fixtures.py](fixtures.py)：确定性合成快照、历史事件和本地 MockPage 状态转移；每组独立 reset。
- [memory.py](memory.py)：截止时间/输入白名单、两种切分、稀疏 TF-IDF、人工离散码、共同解码器和授权 guard。
- [run.py](run.py)：冻结核对、四组运行、CSV/JSON、诊断、配对聚类 bootstrap。
- [config.json](config.json)、[expectations.json](expectations.json)：冻结常量与独立作者的评价专用期望；后者不进入模型输入。
- [data/manifest.json](data/manifest.json)、[fixtures.json](data/fixtures.json)、[splits.json](data/splits.json)、[preflight_audit.json](data/preflight_audit.json)：冻结数据、划分、哈希和预检。
- [results/summary.json](results/summary.json)、[audit.json](results/audit.json)、[diagnostics.json](results/diagnostics.json)、[tests.txt](results/tests.txt)、[reproducibility.json](results/reproducibility.json)：实际统计、审计、五例诊断、测试和复跑哈希。

种子：`20261210`。fixture SHA256：`1ac067d76fae4364a00b868c9241a90ade87dd0667c7a1f593f448edd8fdcf65`；split SHA256：`34d41ca924194e881e2ec38dda64566b70d29a5694f5000f1c68182f77e35dcf`。完整文件哈希见 manifest。两次冻结运行的五份结果文件逐字节相同；重复运行用于复现，不增加独立样本数。

held-out guard 后正确数：固定/TF-IDF 12/40，固定/手工码 12/40，事件/TF-IDF 24/40，事件/手工码 40/40。固定窗口宽度与交付预算同为 3，首窗口占满全部证据预算，是重大混杂。手工码还直接使用 task/entity 精确匹配和结构化来源/版本，而训练集词表的 TF-IDF 无法表示未见 ID，具有不对称的作用域绑定先验；下一轮需加强 scope-aware 稀疏基线。候选记忆仅为当前 case 的历史前缀，100% 只适用于这套手工 schema；没有测试生成式、学习式或跨域类比记忆迁移，没有证明真实用户收益。详见报告中的来源召回、guard 前后、错误和成本原始计数。

[冻结研究协议](https://github.com/ruyi-agent-space/web-agent-generative-memory/blob/313104fdfcb2d7daad17c1afea49a32e867b1d79/research/PROPOSAL.md)。本实验仅新增 `pilot/` 路径，不改现有 Atlas、Pages 或发布设置；没有修改既有用户文件，维护旧文件的备份流程未触发。
