# Auto Design System

基于 Agent Skills 架构的图像设计自动化系统。

> 详细架构说明请参阅 [guide.md](guide.md)

## 项目结构

```
auto_design_v1.1/
├── .cursor/
│   ├── skills/                    # Skills 目录
│   │   ├── design-orchestrator/   # 入口层：主编排器
│   │   ├── subject-extraction/    # 能力层：主体抠图
│   │   ├── layer-composition/     # 能力层：图层合成
│   │   ├── text-layout/           # 能力层：文字排版
│   │   ├── image-enhancement/     # 能力层：图像增强
│   │   ├── session-manager/       # 基础层：会话管理
│   │   ├── template-loader/       # 基础层：模板加载
│   │   └── skill-creator/         # 元层：Skill 创建工具
│   └── rules/                     # Agent 行为规则
├── lib/                           # 共享代码库
│   ├── api/                       # API 客户端
│   ├── image/                     # 图像处理
│   ├── text/                      # 文字处理
│   └── utils/                     # 通用工具
├── templates/                     # 模板资源
├── data/sessions/                 # 运行时数据
└── scripts/                       # CLI 入口
```

## 快速开始

### 1. 安装依赖

```bash
pip install -e .
```

或使用全部依赖：

```bash
pip install -e ".[all]"
```

### 2. 配置环境变量

```bash
cp .env.example .env
# 编辑 .env 填入 REPLICATE_API_TOKEN
```

### 3. PowerShell UTF-8 配置（Windows）

在 PowerShell Profile 中添加：

```powershell
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
chcp 65001 > $null
```

验证配置：

```bash
python scripts/check_encoding.py
```

### 4. 运行示例

```bash
# 创建新设计
python scripts/run.py design --session 001 --template template01 --input pet_a.png pet_b.png

# 调整设计
python scripts/run.py design --session 001 --instruction "柯基小一点" --incremental

# 列出会话
python scripts/run.py session list

# 列出模板
python scripts/run.py template list
```

## Skill 层级

| 层级 | Skill | 功能 |
|-----|-------|------|
| 入口层 | design-orchestrator | 主编排器，解析意图，协调执行 |
| 能力层 | subject-extraction | 主体抠图 |
| 能力层 | layer-composition | 图层合成 |
| 能力层 | text-layout | 文字排版 |
| 能力层 | image-generator | AI 图像编辑/生成 |
| 能力层 | image-enhancement | 图像增强 |
| 基础层 | session-manager | 会话生命周期管理 |
| 基础层 | order-history-manager | 版本控制 |
| 基础层 | template-loader | 模板加载 |
| 元层 | skill-creator | Skill 创建工具 |

## 工作流

1. **加载模板** → 读取 `templates/{id}/config.json`
2. **分析输入** → 识别主体数量，决定 mode
3. **执行 Pipeline** → extraction → composition → text_layout
4. **验证输出** → 对比参考图
5. **返回结果** → 输出 final.png

## Agent 介入点

| 介入点 | 触发 | 操作 |
|--------|-----|------|
| 初始分析 | 新任务 | 看参考图 → 计算参数 |
| 最终验证 | 完成 | 看参考图 → 验证输出 |
| 用户调整 | 指令 | 看参考图 → 增量更新 |

## 创建新 Skill

```bash
python scripts/run.py skill create --name my-new-skill --layer capability --description "What it does"
```

## 许可证

MIT
