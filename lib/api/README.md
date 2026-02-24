# API 选择指南（Agent 入口）

Agent 执行 API 调用前，必须先阅读本文档判断任务大类，再读取对应目录的 README.md 选择具体 API。

## 第一步：判断任务大类

```
用户需求
    │
    ├─ 移除背景/抠图/抠出主体？
    │   └─ → 背景移除类 → 读取 background_removal/README.md
    │
    ├─ 编辑图片/换背景/加文字/改风格？
    │   └─ → 图片编辑类 → 读取 image_editing/README.md
    │
    └─ 不确定？
        └─ → 继续阅读下方【任务分类速查表】
```

## 任务分类速查表

| 用户说的 | 大类 | 目录 |
|---------|------|------|
| 抠图、去背景、移除背景、透明背景 | 背景移除 | `background_removal/` |
| 抠出猫/狗/人物、保留主体 | 背景移除 | `background_removal/` |
| 批量抠图 | 背景移除 | `background_removal/` |
| 换背景、改背景 | 图片编辑 | `image_editing/` |
| 加文字、添加标题 | 图片编辑 | `image_editing/` |
| 改风格、艺术化 | 图片编辑 | `image_editing/` |
| 修图、调色、美化 | 图片编辑 | `image_editing/` |
| 做海报、设计图 | 图片编辑 | `image_editing/` |

## 第二步：读取对应 README

根据大类判断结果，读取对应目录的 README.md：

### 背景移除类

```python
# Agent 读取: lib/api/background_removal/README.md
# 根据任务需求选择 BiRefNet 或 BackgroundRemover851
```

**可用 API：**

| API | 费用 | 特点 | 适用场景 |
|-----|------|------|----------|
| BiRefNet | $0.0014 | 专业级 | 毛发、透明物体、复杂边缘 |
| BackgroundRemover851 | $0.00047 | 标准 | 简单背景、批量处理 |

### 图片编辑类

```python
# Agent 读取: lib/api/image_editing/README.md
# 根据任务需求选择 Flux2Pro / NanoBanana / NanoBananaPro / FluxDev
```

**可用 API：**

| API | 费用 | 特点 | 适用场景 |
|-----|------|------|----------|
| Flux2Pro | $0.05 | 高质量 | 风格转换、高质量编辑 |
| NanoBananaPro | $0.08 | 4K+中文 | 中文文字、高分辨率 |
| NanoBanana | $0.025 | 中文 | 中文文字、性价比 |
| FluxDev | $0.025 | 通用 | 基础编辑 |

## 第三步：调用 API

```python
# 示例：背景移除任务

# 1. Agent 判断：用户要抠图 → 背景移除类
# 2. Agent 读取：lib/api/background_removal/README.md
# 3. Agent 选择：宠物毛发需要高质量 → BiRefNet

from lib.api.background_removal import BiRefNet

remover = BiRefNet()
result = remover.remove("input.jpg", "output.png")
```

```python
# 示例：图片编辑任务

# 1. Agent 判断：用户要加中文文字 → 图片编辑类
# 2. Agent 读取：lib/api/image_editing/README.md
# 3. Agent 选择：中文文字 + 不需要4K → NanoBanana

from lib.api.image_editing import NanoBanana

editor = NanoBanana()
result = editor.edit("input.png", "output.png", "添加文字'可爱的猫咪'")
```

## Agent 完整工作流

```
1. 接收用户需求
       ↓
2. 阅读 lib/api/README.md（本文档）
       ↓
3. 判断任务大类
       ↓
4. 阅读对应目录 README.md
   - background_removal/README.md
   - image_editing/README.md
       ↓
5. 根据需求选择具体 API
       ↓
6. 调用 API 执行任务
       ↓
7. 返回结果
```

## 目录结构

```
lib/api/
├── README.md                    # 本文档（Agent 入口）
├── background_removal/          # 背景移除类
│   ├── README.md               # 背景移除选择指南
│   ├── birefnet.py             # BiRefNet（专业级）
│   └── background_remover_851.py  # 851-labs（标准）
├── image_editing/               # 图片编辑类
│   ├── README.md               # 图片编辑选择指南
│   ├── flux_2_pro.py           # Flux 2 Pro（高质量）
│   ├── nano_banana_pro.py      # Nano Banana Pro（4K+中文）
│   ├── nano_banana.py          # Nano Banana（中文+性价比）
│   └── flux_dev.py             # Flux Dev（通用）
└── base_client.py              # 基础类
```

## 官方文档链接

### 背景移除

- [BiRefNet](https://replicate.com/men1scus/birefnet)
- [851-labs Background Remover](https://replicate.com/851-labs/background-remover)

### 图片编辑

- [Flux 2 Pro](https://replicate.com/black-forest-labs/flux-2-pro)
- [Nano Banana Pro](https://replicate.com/google/nano-banana-pro)
- [Nano Banana](https://replicate.com/google/nano-banana)
- [Flux Dev](https://replicate.com/black-forest-labs/flux-dev)
