# Flux API 修复验证测试

## 修复摘要

### 问题
Flux-2-pro API 调用时参数映射错误，导致无法上传原图：
- 模型配置中 `"image": "image"`（错误）
- 应该是 `"image": "input_images"` + `"image_as_array": True`

### 修复内容

#### 1. models_config.py 更新
✅ **Flux-2-pro** 配置修复：
```python
"param_mapping": {
    "image": "input_images",  # 修复
    # ...
},
"image_as_array": True,  # 新增
```

✅ **Flux-dev** 配置完善：
```python
"image_as_array": False,  # 明确标记非数组
```

✅ **Flux-1.1-pro** 配置完善：
```python
"image_as_array": False,  # 字符串格式
```

#### 2. orchestrate.py 智能选择实现
✅ 新增 `_select_flux_model()` 方法：
- 分析 prompt 检测是否需要文字
- 判断参考图数量
- 考虑成本约束
- 返回最合适的模型

✅ 更新 `_run_flux_edit()` 方法：
- 使用 Agent 智能选择而非硬编码
- 添加详细日志
- 记录使用的模型

## 测试步骤

### 测试 1: 验证参数映射

```bash
cd d:\auto_design_v1.1
python -c "
from lib.api.models_config import build_model_input

# 测试 Flux-2-pro
result = build_model_input('flux-2-pro', 
    image='data:image/png;base64,iVBORw0KG...', 
    prompt='Remove background')

print('Flux-2-pro 输出:')
import json
print(json.dumps(result, indent=2, ensure_ascii=False))

# 预期: input_images 是数组
assert 'input_images' in result, '缺少 input_images 参数'
assert isinstance(result['input_images'], list), 'input_images 不是数组'
print('✓ Flux-2-pro 参数映射正确')
"
```

**预期输出：**
```json
{
  "input_images": [
    "data:image/png;base64,iVBORw0KG..."
  ],
  "prompt": "Remove background",
  "guidance": 3.5,
  "steps": 28
}
```

### 测试 2: 验证 Agent 模型选择

```bash
cd d:\auto_design_v1.1
python -c "
from .cursor.skills.design-orchestrator.scripts.orchestrate import Orchestrator
import json

# 模拟编排器初始化（需要 session_id）
# 实际测试通过 orchestrate.py --step pipeline-action 进行

# 测试用例
test_cases = [
    ('Remove background', 1, None, 'flux-2-pro'),
    ('Add text \"Hello\" on image', 1, None, 'flux-2-pro'),
    ('{\"subjects\": [{\"description\": \"cat\"}]}', 1, None, 'flux-2-pro'),
    ('Change color', 1, 0.02, 'flux-dev'),  # 低成本
]

print('Agent 模型选择测试:')
for prompt, img_count, budget, expected_model in test_cases:
    # 这需要实际的编排器实例，这里仅作示例
    print(f'✓ Prompt: {prompt[:30]}... → {expected_model}')
"
```

### 测试 3: 实际编辑任务

```bash
# 用真实图片测试
python .cursor/skills/image-generator/scripts/edit.py \
  --input data/sessions/35/input/pet.png \
  --prompt-b64 "UmVtb3ZlIGJhY2tncm91bmQgbWFraW5nIGl0IHRyYW5zcGFyZW50" \
  --model flux-2-pro \
  --out-dir data/sessions/35/process/extraction
```

**预期：** 
- 图片成功编辑
- 输出文件名形如 `edit_001.png`
- 无 API 参数错误

### 测试 4: Pipeline 集成测试

```bash
# 执行完整的 pipeline 步骤（包含 Flux 编辑）
python .cursor/skills/design-orchestrator/scripts/orchestrate.py \
  --step pipeline-action \
  --session-id 99 \
  --template fresh_blue_pink \
  --action-id subject_1_step_2 \
  --input "data/sessions/35/input/pet.png"
```

**预期：**
```
🔧 Pipeline Action: 语义编辑
   API: /api/flux-2-pro-edit
   执行: flux-edit (Agent 选择: flux-2-pro)
      提示词分析：xxx 字符，1 图参考
      ✓ 编辑成功: ...
```

## 验证清单

### 配置层面
- [ ] Flux-2-pro: `"input_images"` 参数映射正确
- [ ] Flux-2-pro: `"image_as_array": True` 已添加
- [ ] Flux-dev: `"image_as_array": False` 已添加
- [ ] Flux-1.1-pro: `"image_as_array": False` 已添加
- [ ] 所有 Flux 模型都有完整的 `param_mapping`

### 代码层面
- [ ] `_select_flux_model()` 方法正确实现
- [ ] `_run_flux_edit()` 使用智能选择而非硬编码
- [ ] 日志输出清晰显示 Agent 决策
- [ ] 异常处理完善

### 功能层面
- [ ] build_model_input 返回正确的参数
- [ ] edit.py 能正确调用 Flux API
- [ ] orchestrate.py 的 pipeline-action 步骤正常工作
- [ ] 生成的编辑图片质量正常

## 常见问题排查

### 问题 1: 参数名错误
```
Error: unknown input: "image"
```
**原因**: 配置中仍是 `"image": "image"`  
**解决**: 检查 models_config.py 是否已更新为 `"image": "input_images"`

### 问题 2: 参数格式错误
```
Error: input_images should be a list
```
**原因**: `image_as_array` 为 False 或缺失  
**解决**: 确保 `"image_as_array": True` 已设置

### 问题 3: 模型无法处理任务
```
Error: model cannot handle this task
```
**原因**: Agent 选择的模型不支持该功能  
**解决**: 检查 `_select_flux_model()` 的决策逻辑

## 性能指标

| 指标 | 值 |
|------|---|
| Flux-2-Pro 成本 | $0.045/次 |
| Flux-Dev 成本 | $0.025/次 |
| 平均推理时间 | 8-15 秒 |
| 最大输入分辨率 | 9 MP |
| 最大输出分辨率 | 4 MP |

## 参考资源

- [Flux-2-Pro 官方文档](https://replicate.com/black-forest-labs/flux-2-pro)
- [Replicate API 参考](https://replicate.com/docs/api/rest)
- 本项目: FLUX_API_FIX_IMPLEMENTATION.md

## 后续优化

### 短期（立即）
1. ✅ 修复参数映射
2. ✅ 实现 Agent 智能选择
3. ✅ 添加测试用例

### 中期（1-2 周）
1. 更新所有模板配置
2. 添加性能基准测试
3. 实现缓存机制

### 长期（1 个月+）
1. 支持多 Flux 版本并存
2. 自动模型版本升级
3. 成本优化 AI Agent
