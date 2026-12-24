# 使用 GitHub Issues 管理任务

需求规格和任务都保存在 [Boon-Zhu/AIDirector](https://github.com/Boon-Zhu/AIDirector/issues)。使用 GitHub CLI（`gh`）操作。

每次会话首次创建 Issue 前，运行 `gh repo view --json nameWithOwner` 核对目标。若结果与 `Boon-Zhu/AIDirector` 不一致，先向用户确认。尤其要避免把任务发到上游仓库或技能来源仓库。

## 常用操作

技能要求发布到任务跟踪系统时，创建 GitHub Issue。要求获取任务时，按编号读取正文、标签和评论。

| 操作 | 命令 |
| --- | --- |
| 创建 | `gh issue create --title "标题" --body "正文"` |
| 读取 | `gh issue view <编号> --json number,title,body,labels,comments` |
| 列出 | `gh issue list --state open --json number,title,body,labels,comments` |
| 评论 | `gh issue comment <编号> --body "内容"` |
| 添加标签 | `gh issue edit <编号> --add-label "标签名"` |
| 移除标签 | `gh issue edit <编号> --remove-label "标签名"` |
| 关闭 | `gh issue close <编号>` |

多行正文可通过 PowerShell 多行字符串传给 `--body`。查询时按需使用 `--label` 和 `--state`。标签含义见 [任务分类](triage-labels.md)。

关闭前先单独发表评论说明原因。对已关闭的 Issue 执行 `gh issue close --comment` 可能返回成功却没有留下评论。

## 子任务与依赖

使用 GitHub 原生关系区分任务归属和执行顺序。以下命令适用于本机安装的 GitHub CLI。

- 创建子任务时加上 `--parent <父任务编号>`。已有任务可用 `gh issue edit <父任务编号> --add-sub-issue <子任务编号>` 关联。
- 创建任务时用 `--blocked-by <编号1>,<编号2>` 指定前置任务。已有任务可用 `gh issue edit <任务编号> --add-blocked-by <前置任务编号>` 添加依赖。
- 用 `gh api repos/Boon-Zhu/AIDirector/issues/<编号> --jq .issue_dependencies_summary.blocked_by` 查询仍未关闭的前置任务数。所有前置任务关闭后，当前任务才解除阻塞。
- 如果仓库不支持原生关系，在子任务正文顶部写 `Part of #123`，并在父任务中添加清单。用 `Blocked by: #123, #456` 记录依赖，逐项检查前置任务状态。

## 拉取请求

**PRs as a request surface: no.**

默认不将外部拉取请求（PR）纳入需求分类。Issue 和 PR 共用编号。无法确定类型时，先运行 `gh pr view <编号>`，若该编号不属于 PR，再用 `gh issue view <编号>` 查询。

若以后改为 `yes`，使用相同的分类标签和状态。通过 `gh pr view <编号>`、`gh pr view <编号> --comments` 和 `gh pr diff <编号>` 分别检查正文、评论与改动。使用 `gh pr comment`、`gh pr edit` 和 `gh pr close` 处理 PR。

## 使用 /wayfinder 探索任务

1. 创建带有 `wayfinder:map` 标签的总览 Issue，记录笔记（Notes）、已有决策（Decisions-so-far）和待澄清问题（Fog）。
2. 每个问题创建一个子任务，按类型使用 `wayfinder:research`、`wayfinder:prototype`、`wayfinder:grilling` 或 `wayfinder:task` 标签。首次使用前检查对应标签是否存在。
3. 按总览中的顺序选择第一个仍开放、没有负责人且已解除阻塞的子任务。
4. 开始工作前先运行 `gh issue edit <编号> --add-assignee @me` 认领任务。
5. 在子任务中评论答复并关闭任务，再将结论摘要和链接追加到总览的已有决策中。
