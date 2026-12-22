# Personal Agent Skills

自用 Agent Skills 集合，遵循 `skills/<skill-name>/SKILL.md` 最小标准结构，零构建依赖，可直接用于多款 AI 编程工具。

## 目录结构

```text
.
├── skills/           # 正式 skill 目录（每个子目录包含一个 SKILL.md）
├── templates/        # 新建 skill 用的标准模板
└── install.sh        # 将 skills/ 软链到各 Agent 的全局目录
```

## 使用方式

### 1. 本地软链同步（推荐）

```bash
# 预览将要创建的软链
./install.sh --dry-run

# 软链到 ~/.agents/skills 及本机已安装的 Agent 目录
./install.sh

# 仅软链到指定目录
./install.sh ~/.codex/skills ~/.cursor/skills

# 清理本仓库创建的软链
./install.sh --uninstall
```

### 2. 通过 `npx skills` 安装（推送到 GitHub 后）

```bash
npx skills add imwarn/skills --skill='*' -g
```

## 新增 Skill

1. 复制 `templates/SKILL.md` 到 `skills/<skill-name>/SKILL.md`。
2. 填写 YAML frontmatter 中的 `name` 和 `description`。
3. 如有长文档或脚本，按需在同目录下补充 `references/` 和 `scripts/`。
4. 重新执行 `./install.sh` 完成同步。

## Skills 列表

| Skill | 说明 |
| :--- | :--- |
| `gitea-workflow` | 通过内置脚本操作自建 Gitea 仓库（克隆/同步、分支推送、Issue 读取与评论、创建 PR） |
