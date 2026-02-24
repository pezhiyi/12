# 工作流设计模式

本文档介绍 Skill 工作流的常见设计模式。

## 模式 1：线性流水线

适用于有明确顺序依赖的任务。

```
输入 → 步骤1 → 步骤2 → 步骤3 → 输出
```

### 示例

```python
def pipeline(input_data):
    step1_result = step1(input_data)
    step2_result = step2(step1_result)
    step3_result = step3(step2_result)
    return step3_result
```

### 适用场景

- 图像处理流程（抠图 → 合成 → 文字）
- 数据转换流程

## 模式 2：条件分支

根据输入或中间结果选择不同路径。

```
输入 → 判断 ─┬→ 路径A → 输出
            └→ 路径B → 输出
```

### 示例

```python
def conditional_flow(input_data):
    if condition(input_data):
        return path_a(input_data)
    else:
        return path_b(input_data)
```

### 适用场景

- 根据主体数量选择布局
- 根据用户需求选择处理方式

## 模式 3：增量更新

只重跑受影响的步骤，跳过无关步骤。

```
已有状态 → 识别变更 → 重跑受影响步骤 → 更新状态
```

### 示例

```python
def incremental_update(state, changes):
    affected_steps = identify_affected_steps(changes)
    
    for step in affected_steps:
        state = run_step(step, state)
    
    return state
```

### 适用场景

- 用户微调参数
- 迭代优化

## 模式 4：验证-修复循环

执行后验证，不通过则自动修复。

```
执行 → 验证 ─┬→ 通过 → 输出
            └→ 不通过 → 修复 → 再验证
```

### 示例

```python
def validate_fix_loop(operation, max_retries=3):
    for i in range(max_retries):
        result = operation()
        validation = validate(result)
        
        if validation.passed:
            return result
        else:
            operation = create_fix(validation.errors)
    
    raise MaxRetriesExceeded()
```

### 适用场景

- 抠图质量校验
- 布局合规性检查

## 模式 5：并行处理

独立步骤并行执行。

```
      ┌→ 任务A ─┐
输入 ─┼→ 任务B ─┼→ 合并 → 输出
      └→ 任务C ─┘
```

### 示例

```python
from concurrent.futures import ThreadPoolExecutor

def parallel_process(inputs):
    with ThreadPoolExecutor() as executor:
        results = list(executor.map(process_one, inputs))
    return merge_results(results)
```

### 适用场景

- 多主体抠图
- 批量处理

## 模式 6：状态机

复杂状态转换逻辑。

```
状态A → 事件1 → 状态B
状态B → 事件2 → 状态C
状态B → 事件3 → 状态A
```

### 适用场景

- 会话管理
- 多步骤向导流程

## 选择指南

| 场景 | 推荐模式 |
|-----|---------|
| 简单顺序任务 | 线性流水线 |
| 有多种处理方式 | 条件分支 |
| 频繁微调 | 增量更新 |
| 需要质量保证 | 验证-修复循环 |
| 可并行的子任务 | 并行处理 |
| 复杂交互流程 | 状态机 |
