# 快速参考：设计系统规范

## 核心规则

### ✅ 应该做

```bash
# 1. 分步执行（推荐）
python orchestrate.py --step analyze --input pet.jpg --template fresh_blue_pink --session-id 30
python orchestrate.py --step extract --session-id 30
python orchestrate.py --step compose --session-id 30
python orchestrate.py --step text --session-id 30
python orchestrate.py --step commit --session-id 30

# 2. 传递参数让编排器处理
--scale 0.62 --anchor "0.5,0.5"
# 编排器自动：
# - 自动缩放参数（设计尺寸 → 实际尺寸）
# - 自动应用约束验证
# - 自动找到上一步的输出

# 3. 创建简单的文字输入文件
cat > text_input.json << EOF
{"content": "大家毛"}
EOF
# 编排器自动：
# - 读取模板的文字配置
# - 调用 path_text.py 进行渲染
```

### ❌ 不应该做

```bash
# 1. 直接调用 Skill
python .cursor/skills/layer-composition/scripts/compose.py ...  # ❌
python .cursor/skills/text-layout/scripts/path_text.py ...     # ❌

# 2. 自己编写脚本处理图片
render_text.py  # ❌ 自己写的

# 3. 无序执行或重复执行
run-pipeline  # ❌ 可能产生重复版本
run-pipeline  # ❌ 又执行一遍

# 4. 手动构造复杂的 JSON 配置
{
  "fontSize": 62,
  "centerX": 879,
  "centerY": 879.5,
  "designCanvasSize": [1024, 1024],
  "headers": [...]
}  # ❌ 太复杂，容易出错

# 应该让编排器自动处理
```

---

## 设计系统的四层模型

```
┌────────────────────────────────┐
│ Agent (决策)                    │  理解业务、做决策、检查质量
├────────────────────────────────┤
│ Design Orchestrator (编排)      │  管理流程、自动化、参数处理
├────────────────────────────────┤
│ Skills (能力)                   │  抠图、合成、文字等
├────────────────────────────────┤
│ Models & APIs                  │  nano-banana, flux, BiRefNet
└────────────────────────────────┘
```

**关键：Agent 在第一层，不应该跳到第三层。**

---

## 典型任务流程

### 新建设计

```bash
# 1. 分析
python orchestrate.py --step analyze \
  --input input.jpg \
  --template fresh_blue_pink \
  --session-id 30
# Agent 看返回的 analysis 结果

# 2. 抠图
python orchestrate.py --step extract --session-id 30
# Agent 看 checkpoint 检查是否通过
# 不通过则调整参数重试

# 3. 合成
python orchestrate.py --step compose --session-id 30
# Agent 看 checkpoint 检查是否通过

# 4. 文字
echo '{"content": "大家毛"}' > text_input.json
python orchestrate.py --step text --session-id 30
# Agent 看 checkpoint 检查是否通过

# 5. 提交
python orchestrate.py --step commit --session-id 30
```

### 编辑已有设计

```bash
# 1. 加载上下文
python orchestrate.py --step get-edit-context --session-id 30
# 了解当前参数和历史

# 2. 调整参数（不涉及图片编辑）
python orchestrate.py --step compose --session-id 30 --scale 0.70
# 或
echo '{"content": "新名字"}' > text_input.json
python orchestrate.py --step text --session-id 30

# 3. 如果需要编辑图片内容
python .cursor/skills/image-generator/scripts/edit.py \
  --input current_output.png \
  --prompt "编辑指令"
# 然后重新执行 compose/text 流程

# 4. 提交
python orchestrate.py --step commit --session-id 30
```

---

## 常见问题速查

| 问题 | 原因 | 解决方案 |
|-----|------|--------|
| 为什么有多个 head_001, head_002? | 执行了多次 run-pipeline | 用 `--step extract` 一次性执行 |
| 为什么文字不清楚？ | 手动计算参数错误 | 用编排器的 `--step text` 自动处理 |
| 为什么合成位置不对？ | 参数没有自动缩放 | 编排器会自动缩放，无需手动计算 |
| 为什么检查点报告手动写的？ | 不信任系统设计 | 让编排器返回检查点配置 |

---

## 检查清单

执行每个步骤后：

### ANALYZE ✓
- [ ] 读取模板 metadata
- [ ] 查看 image_analysis 结果
- [ ] 判断推荐的模型和理由
- [ ] 决定是否同意推荐

### EXTRACT ✓
- [ ] 看 checkpoint 返回值
- [ ] 用 Read 工具读取输出图片
- [ ] 用 Read 工具读取参考图
- [ ] 按 must_check 逐项检查
- [ ] 判断通过或失败

### COMPOSE ✓
- [ ] 查看输出
- [ ] 对比参考图
- [ ] 检查定量指标（位置、大小）
- [ ] 判断通过或失败

### TEXT ✓
- [ ] 查看输出
- [ ] 检查文字是否遮挡主体
- [ ] 检查整体风格
- [ ] 判断通过或失败

### COMMIT ✓
- [ ] 版本已记录
- [ ] 输出已保存
- [ ] 快照已备份

---

## 关键数字

```
设计参数：1024 × 1024 px
实际背景：1758 × 1759 px
缩放因子：1758 / 1024 = 1.717

示例缩放：
  设计字号：62
  实际字号：62 × 1.717 = 106

设计中心：(512, 512)
实际中心：(512 × 1.717, 512 × 1.717) = (879, 879)
```

**编排器会自动做这些计算。Agent 不需要关心。**

---

## 权力和责任

### Agent 的权力
```
✅ 决定参数值：scale, anchor 等
✅ 决定是否通过检查点
✅ 决定是否重试
✅ 决定最终输出
```

### Agent 的责任
```
✅ 理解业务目标
✅ 查看并检查输出
✅ 按照检查点规范进行验证
✅ 遵循系统设计，不绕过
```

### 编排器的权力
```
✅ 管理文件和版本
✅ 处理参数转换
✅ 自动调用 Skill
✅ 提供检查点信息
```

### 编排器的责任
```
✅ 正确执行流程
✅ 自动化琐碎工作
✅ 提供必要的信息
✅ 支持回退和重试
```

---

## 信任的基础

设计系统值得信任因为：

```
1. 清晰的职责边界
   每层只做自己的事，不相互干扰

2. 自动化减少错误
   参数自动缩放，约束自动验证
   不用人工计算，减少出错机会

3. 可追溯的执行
   每个步骤的输入输出明确
   版本历史完整记录

4. 灵活的适应
   可以在 checkpoint 处调整决策
   可以回退到任何版本

5. 规模的支撑
   设计可以支持复杂的任务
   不会因为参数多而崩溃
```

---

## 最后的话

> 设计系统就像一条高速公路。
> 
> 如果你选择在高速公路上开车，会很快很安全。
> 如果你选择驾驶车辆在野地里自己找路，会很费时间。
> 
> 这个系统的设计就是为了让你走上高速公路。
> **相信它，遵循它。**
