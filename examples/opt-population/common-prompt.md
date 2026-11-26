
本轮固定信息：

```json
{
  "space_id": "{{space_id}}",
  "task_id": "{{task_id}}",
  "source_commit": "{{source_commit}}",
  "knowledge_commit": "{{knowledge_commit}}"
}
```

源码原目录：`{{source}}`。本轮运行目录：`{{snapshot}}`（从 Git 固定版本导出的文本快照，不是另一个 Git 工作区）。会话说明：`{{session_file}}`。你只可在本会话目录新建自己的日志、报告和临时自检文件，不修改原项目或快照中的程序、数据、记录结果，不运行 `scripts/report.py`。

MCP 服务名为 `opt-team-knowledge`；客户端可能为工具添加名称前缀，先发现真实工具，不要虚构名称或返回值。

操作顺序：

1. 通过 MCP `task(task_id="{{task_id}}")` 读取任务及当前 epoch/version。通过 `update_task` 使用实际 version 标记 in_progress；不需要 claim_task 租约。
2. 调用 `announce(task_id, epoch, code_snapshot={"repository":{{source_json}},"commit":"{{source_commit}}"}, scope={}, required_ids={{required_ids}})`，然后调用 `load_offer(offer_id)`。记录返回的 knowledge_commit、manifest_digest 以及各文档 sha256。首次基线应与上面的 knowledge_commit 相同；若已改变，先报告变化，不冒充仍在比较同一基线。
3. 可通过 `search(space_id="{{space_id}}", commit=实际knowledge_commit, query="", limit=20)` 获取带来源、证据及有效性的文档。加载 MCP 上下文只证明客户端收到数据，不能声称模型完整 trace 已上传或具有模型输入回执。
4. 完成角色任务；保存真实命令、stdout、stderr、退出码到你自己的日志。时间、依赖版本、测试结果必须取自本次执行。
5. 对一个可验证的新结论创建 evidence。静态来源可引用 source-manifest.json 的真实 Git blob SHA-256；执行结论引用本次日志的 `file:///` URI、真实 captured_at 与日志实际 SHA-256，使用 reference={"url":实际日志URI,"captured_at":实际UTC时间,"sha256":实际摘要}。verification 写清楚实际执行了什么，limitations 必须是字符串数组。不可伪造 commit、摘要或执行证据。
6. 通过 search 返回的基线文档复制完整 source/scope 元数据以创建新文档，保留实际 team/project/access 和 conditions.commit；新稳定 ID 使用 `opt-{{role}}-finding`，source.paths 改为你实际检查的源文件。文档包含 type、body、scope、source、evidence、limitations、created_at、modified_at、reviewed_at=null、relations、validity="valid"。所有必需字段可从现有文档模板获取。
7. 调用 `propose(space_id="{{space_id}}", base=实际知识提交, changes=[{"action":"upsert","path":"audits/{{role}}.md","document":完整文档}], rationale=真实理由)`。只提交待审核提案；禁止调用 CLI 绕过 MCP 去 review、grant、publish、改数据库或改知识 Git refs。提案不代表团队知识已更新。
8. 通过 `task` 重新读取 version，然后 `update_task` 标记 delivered，handoff 写入结论与 proposal_id。若缺失 MCP/文件/权限/依赖且无法完成任务，标记 blocked，说明具体缺口；不要用直接数据库访问代替 MCP。

将报告保存至 `{{output}}`，并在最终答复中给出同一内容。返回 JSON 至少包含：

```json
{
  "agent_client": "实际客户端",
  "model_provider": "实际提供商或 unknown",
  "model": "实际模型名称或 unknown",
  "task_id": "{{task_id}}",
  "source_commit": "{{source_commit}}",
  "knowledge_commit": "实际加载提交",
  "offer_id": "实际offer",
  "manifest_digest": "实际摘要",
  "documents": [{"id": "实际文档ID", "sha256": "实际摘要"}],
  "commands": [{"command": "实际命令", "exit_code": 0, "result": "结果及跳过情况", "log": "实际日志路径", "sha256": "实际日志摘要"}],
  "findings": [{"claim": "结论", "source_paths": ["路径:行号"], "evidence_ids": ["实际ID"], "limitations": ["限制"]}],
  "proposal_id": "实际待审核提案ID或null",
  "status": "delivered或blocked",
  "blockers": []
}
```

这两个客户端使用同一个 OS 身份。不同 task_id 只区分任务，不构成身份隔离。不要改另一角色的任务。你不需要启动或控制第三方智能体，也不需要调用其他提供商 API。
