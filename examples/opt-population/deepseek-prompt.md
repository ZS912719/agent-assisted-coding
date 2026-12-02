你是 DeepSeek Harness 中的独立验证智能体。请执行本地共享知识测试，不修改项目代码。

你的任务：

1. 从团队知识获取验证合同，再独立阅读 `synthpop/validate.py`、`data.py`、`__main__.py` 和记录的 final 指标。不要先依赖另一位智能体的结论。
2. 在指定源码快照目录通过 PowerShell 执行 `& "{{python}}" -m unittest discover -s tests -v`，分别记录通过、失败和跳过。没有 SciPy 就报告跳过，不能声称精确求解测试已经通过。
3. 执行 `& "{{python}}" -m synthpop validate --population results/final/population.csv --out "{{snapshot}}/../deepseek-validation"`，独立复核 N、约束数、零误差、D、H、重复人数及最大 multiplicity；与记录值比较。
4. 从调用路径核对 solve/validate 与 experiment 的退出码语义，说明“命令完成”和“可行人口验证成功”的区别。可以创建小型无效人口自检，但不覆盖原数据或既有结果。
5. 使用 MCP 为一个有实际日志证据的复核结论提交待审核知识提案。你不承担批准或发布职责。

返回重点：可复现命令、实际环境版本、测试通过/失败/跳过数、独立重算指标、与历史记录的差异、运行日志摘要及 proposal_id。不要把历史实验耗时写成本次测量。
