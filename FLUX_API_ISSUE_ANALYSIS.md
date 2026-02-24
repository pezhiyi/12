# Flux API 调用问题分析与修复方案

## 问题现象

Flux-2-pro API 调用时无法上传原图，导致编辑失败。

## 根本原因分析

### 1. 参数映射配置错误（lib/api/models_config.py）

**问题位置：** 第 249-259 行（Flux-2-pro 配置）

```python
# ❌ 错误配置
"param_mapping": {
    "image": "image",  # ← 错误！应该是 "image_input" 或 "input_images"
    "prompt": "prompt",
    "aspect_ratio": "aspect_ratio",
    "seed": "seed",
    "guidance": "guidance",
    "steps": "steps",
    "width": "width",
    "height": "height",
    "output_format": "output_format",
},
```

**官方 API 文档要求：** `input_images: List[str]` （字符串数组）

### 2. 缺少 image_as_array 标志

**问题：** Flux-2-pro 配置中没有标记 `"image_as_array": True`

```python
# ❌ 缺失
"image_as_array": True,  # ← 需要添加
```

### 3. build_model_input 函数逻辑问题

**位置：** lib/api/models_config.py 第 512-570 行

当前逻辑：
- 如果 param == "image" 且 image_as_array = True，自动包装成数组
- 但参数映射中的 API 名称没有通过 mapping 获取，导致包装到错误的字段名

```python
# 当前代码（第 557 行）
if param == "image" and image_as_array:
    # ...
    input_data[api_name] = [value]  # ← api_name 是什么？

# 问题：如果 mapping 说 "image" -> "input_images"
# 那么应该是 input_data["input_images"] = [value]
```

## 修复方案

### 修复 1: 更新 models_config.py - Flux-2-pro 配置

```python
"flux-2-pro": {
    # ... 其他配置 ...
    
    # === 参数映射 ===
    "param_mapping": {
        "image": "input_images",  # ← 修复：映射到 input_images
        "prompt": "prompt",
        "aspect_ratio": "aspect_ratio",
        "seed": "seed",
        "guidance": "guidance",
        "steps": "steps",
        "width": "width",
        "height": "height",
        "output_format": "output_format",
    },
    "supported_params": ["image", "prompt", "aspect_ratio", "seed", "guidance", "steps", "width", "height", "output_format"],
    "defaults": {
        "guidance": 3.5,
        "steps": 28,
    },
    "image_as_array": True,  # ← 新增：标记 image 需要包装成数组
},
```

### 修复 2: 检查 Flux-1.1-pro 和 Flux-dev 配置

这两个模型也需要检查参数映射是否正确：

```python
"flux-1.1-pro": {
    # ...
    "param_mapping": {
        "image": "input_images",  # ← 应该是 input_images 还是 image？
        "prompt": "prompt",
        "strength": "image_prompt_strength",
        # ...
    },
    "image_as_array": True,  # ← 需要验证是否需要
},

"flux-dev": {
    # ...
    "param_mapping": {
        "image": "input_images",  # ← 应该是什么？
        "prompt": "prompt",
        # ...
    },
    "image_as_array": True,  # ← 需要验证是否需要
},
```

### 修复 3: 验证 build_model_input 逻辑

当前代码看起来是正确的（第 554-564 行），但需要再次验证：

```python
for param, value in kwargs.items():
    if value is not None:
        if param in supported:
            api_name = mapping.get(param, param)  # ← 正确获取 API 参数名
            # 特殊处理：如果是 image 参数且需要数组格式
            if param == "image" and image_as_array:  # ← 正确判断条件
                # 如果已经是数组则保持，否则包装成数组
                if isinstance(value, list):
                    input_data[api_name] = value  # ← 正确使用 api_name
                else:
                    input_data[api_name] = [value]  # ← 正确包装成数组
            else:
                input_data[api_name] = value
```

**验证点：** 这个逻辑是对的，问题在上面的配置。

## 官方 API 文档参考

### Flux-2-Pro API

```
Model ID: black-forest-labs/flux-2-pro
输入参数:
- prompt (str, 必填): 编辑描述
- input_images (list of strings, 必填): 输入图片 data URI 数组
  示例: ["data:image/png;base64,...", "data:image/jpeg;base64,..."]
- aspect_ratio (str, 可选): 如 "1:1", "16:9"
- seed (int, 可选): 随机种子
- guidance (float, 可选): 引导强度，默认 3.5
- steps (int, 可选): 推理步数，默认 28
- output_format (str, 可选): "png", "jpg", "webp"
```

### Flux-1.1-Pro 和 Flux-Dev

需要查询官方文档确认参数名称是 `image` 还是 `input_images`

## 测试方案

### 测试 1: 单图编辑

```bash
python .cursor/skills/image-generator/scripts/edit.py \
  --input pet.png \
  --prompt-b64 "UmVtb3ZlIGJhY2tncm91bmQ=" \
  --model flux-2-pro \
  --out-dir outputs/
```

**预期：** 应该生成编辑后的图片

### 测试 2: 参数验证

```bash
python -c "
from lib.api.models_config import build_model_input
result = build_model_input('flux-2-pro', image='data:image/png;base64,xxx', prompt='test')
print(result)
"
```

**预期输出：**
```json
{
  "input_images": ["data:image/png;base64,xxx"],
  "prompt": "test",
  "guidance": 3.5,
  "steps": 28
}
```

## 修复优先级

1. **高优先级（必须修复）**
   - 更新 models_config.py 中 Flux-2-pro 的 `param_mapping` 和 `image_as_array` 配置

2. **中优先级（应该修复）**
   - 检查并修复 Flux-1.1-pro 和 Flux-dev 的参数配置
   - 验证 edit.py 中使用的 build_model_input 返回正确的参数

3. **低优先级（可优化）**
   - 在 flux_2_pro.py 中添加参数验证
   - 添加日志记录实际发送给 Replicate API 的参数

## 相关文件

- `lib/api/models_config.py` - 配置文件（需修复）
- `.cursor/skills/image-generator/scripts/edit.py` - 编辑脚本（使用配置）
- `lib/api/image_editing/flux_2_pro.py` - Flux 客户端（已正确实现，但不使用 build_model_input）
- `templates/fresh_blue_pink/config.json` - 模板配置（使用 flux-kontext，已废弃）
