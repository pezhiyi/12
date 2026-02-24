# Agent 介入机制缺失问题报告

## 🚨 问题描述

**当前状态**：`orchestrate.py` 自动执行完整个设计流程，没有给 Agent 留下视觉检查和判断的机会。

**预期行为**：根据 `agent-skill-mode.mdc` 规范，Agent 应该在 4 个关键点介入：

1. **介入点 1+2**：任务启动 & 处理图片前 ✅（Agent 可以分析）
2. **介入点 3**：关键步骤完成后 ❌（未实现）
   - after_extraction（抠图后）
   - after_composition（合成后）  
   - after_text（文字渲染后）
3. **介入点 4**：最终输出前 ❌（未实现，**强制要求**）

## 🔍 根本原因

### 1. orchestrate.py 缺少检查点实现

```python
# 当前代码（第 592 行）
logger.info(f"Pipeline completed: {final}")
# 直接结束，没有任何检查
```

**缺失的检查逻辑：**
- 没有调用视觉检查函数
- 没有保存质量报告
- 没有 Agent 决策点
- 没有重试机制

### 2. 没有 AgentContextManager 的使用

规范要求使用 `lib.utils.agent_context.AgentContextManager`，但代码中没有：

```python
# 应该有（但实际没有）
from lib.utils.agent_context import AgentContextManager

ctx = AgentContextManager(session_dir)
ctx.save_quality_report("after_extraction", report)
```

### 3. 没有 visual-analyzer 的调用

规范明确要求最终检测时调用 visual-analyzer 或 Agent 亲自检查，但都没有实现。

## 📋 当前工作流 vs 预期工作流

### 当前工作流（问题）

```
开始
  ↓
抠图 → 合成 → 文字
  ↓
完成（直接结束）
```

### 预期工作流（正确）

```
开始
  ↓
抠图 → 【Agent 检查抠图结果】→ 是否通过？
  ↓ 通过                         ↓ 不通过
合成 ← ─────────────────── 调整参数重试
  ↓
【Agent 检查合成结果】→ 是否通过？
  ↓ 通过                    ↓ 不通过
文字 ← ────────────── 调整参数重试
  ↓
【Agent 检查文字结果】→ 是否通过？
  ↓ 通过                    ↓ 不通过
【Agent 最终检查】 ← ── 调整参数重试
  ↓ 通过
完成
```

## ✅ 需要实施的修复

### 修复 1：添加检查点函数

在 `DesignOrchestrator` 类中添加：

```python
def _agent_checkpoint_after_extraction(self, extracted_files: List[Path]) -> Dict:
    """Agent 检查点：抠图后"""
    logger.info("=== Agent Checkpoint: After Extraction ===")
    logger.info(f"Please review extracted files: {extracted_files}")
    
    # 检查清单
    checklist = {
        "no_background_residue": "主体周围无背景残留、杂色",
        "subject_complete": "主体完整，无裁切或缺失",
        "edge_quality": "边缘平滑，无锯齿或光晕"
    }
    
    # 返回检查点信息供 Agent 处理
    return {
        "checkpoint": "after_extraction",
        "files_to_review": [str(f) for f in extracted_files],
        "checklist": checklist,
        "reference_image": self._get_reference_path()
    }

def _agent_checkpoint_after_composition(self, composed: Path) -> Dict:
    """Agent 检查点：合成后"""
    logger.info("=== Agent Checkpoint: After Composition ===")
    logger.info(f"Please review composed file: {composed}")
    
    checklist = {
        "position_match_reference": "主体位置与参考图一致",
        "scale_appropriate": "主体大小比例合适",
        "within_safe_area": "主体在安全区域内",
        "no_overlap_issue": "多主体无严重重叠"
    }
    
    return {
        "checkpoint": "after_composition",
        "file_to_review": str(composed),
        "checklist": checklist,
        "reference_image": self._get_reference_path()
    }

def _agent_checkpoint_after_text(self, final: Path) -> Dict:
    """Agent 检查点：文字渲染后"""
    logger.info("=== Agent Checkpoint: After Text ===")
    logger.info(f"Please review final output: {final}")
    
    checklist = {
        "text_readable": "文字清晰可读",
        "no_garbled_text": "无乱码或缺字",
        "text_not_covering_subject": "文字不遮挡主体",
        "text_position_correct": "文字位置与参考图一致"
    }
    
    return {
        "checkpoint": "after_text",
        "file_to_review": str(final),
        "checklist": checklist,
        "reference_image": self._get_reference_path()
    }

def _agent_final_check(self, final: Path) -> Dict:
    """Agent 最终检查（强制）"""
    logger.info("=== Agent Final Check (MANDATORY) ===")
    logger.info(f"Final output: {final}")
    logger.info(f"Reference: {self._get_reference_path()}")
    
    checklist = {
        "overall_quality": "整体效果达到可交付标准",
        "no_artifacts": "无合成痕迹或异常",
        "deliverable_standard": "达到交付标准"
    }
    
    return {
        "checkpoint": "final_output",
        "file_to_review": str(final),
        "reference_image": self._get_reference_path(),
        "checklist": checklist,
        "mandatory": True  # 强制检查
    }
```

### 修复 2：在流程中插入检查点

修改 `_run_full_pipeline`:

```python
def _run_full_pipeline(self, input_files, layout_params, user_text=None, ...):
    # ... 抠图代码 ...
    extracted = self._run_extraction(input_files)
    
    # 【检查点 1】抠图后检查
    checkpoint = self._agent_checkpoint_after_extraction(extracted)
    # 如果是交互模式，在这里暂停等待 Agent 确认
    
    # ... 合成代码 ...
    composed = self._run_composition(extracted, layout_params)
    
    # 【检查点 2】合成后检查
    checkpoint = self._agent_checkpoint_after_composition(composed)
    
    # ... 文字代码 ...
    final = self._run_text_layout(composed_with_frame, text_config)
    
    # 【检查点 3】文字渲染后检查
    checkpoint = self._agent_checkpoint_after_text(final)
    
    # 【检查点 4】最终检查（强制）
    final_check = self._agent_final_check(final)
    
    logger.info(f"Pipeline completed: {final}")
```

### 修复 3：添加分步执行模式

允许 Agent 分步执行和检查：

```bash
# Step 1: 执行抠图，停在抠图后
python orchestrate.py --session-id 02323 --stop-after extraction

# Agent 查看抠图结果，决定是否继续

# Step 2: 从合成继续
python orchestrate.py --session-id 02323 --resume-from composition

# Agent 查看合成结果

# Step 3: 继续到文字
python orchestrate.py --session-id 02323 --resume-from text

# Agent 最终检查
```

### 修复 4：集成 visual-analyzer

在最终检查时调用：

```python
def _agent_final_check(self, final: Path) -> Dict:
    # 调用 visual-analyzer 进行自动检查
    analyzer_script = PROJECT_ROOT / ".cursor" / "skills" / "visual-analyzer" / "scripts" / "analyze.py"
    
    if analyzer_script.exists():
        cmd = [
            "python", str(analyzer_script),
            "--mode", "final_check",
            "--image", str(final),
            "--session-id", self.session_id
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            analysis = json.loads(result.stdout)
            logger.info(f"Visual analysis: {analysis}")
            return analysis
    
    # 否则返回手动检查清单
    return {
        "checkpoint": "final_output",
        "file_to_review": str(final),
        "mode": "manual",  # 需要 Agent 手动检查
        "checklist": [...]
    }
```

## 🎯 实施优先级

### P0 - 紧急（影响核心流程）

1. ✅ 添加最终检查点（`_agent_final_check`） - **强制要求**
2. ✅ 在 pipeline 完成后调用最终检查
3. ✅ 输出检查清单供 Agent 查看

### P1 - 重要（提升质量）

4. ✅ 添加中间检查点（after_extraction, after_composition, after_text）
5. ✅ 实现分步执行模式（--stop-after, --resume-from）
6. ✅ 集成 visual-analyzer

### P2 - 改进（长期优化）

7. ⚪ 实现 AgentContextManager
8. ⚪ 添加重试机制
9. ⚪ 实现交互式检查模式

## 📝 临时解决方案（当前可用）

在当前版本未修复前，Agent 可以：

1. **手动查看输出**：在流程完成后，Agent 主动读取 `output/final.png`
2. **对比参考图**：读取 `templates/{template_id}/references/single_example.png`
3. **执行检查清单**：按照 agent-skill-mode.mdc 的清单逐项检查
4. **记录问题**：如发现问题，调用相应的修复脚本

### 示例：Agent 手动介入流程

```python
# 1. 执行完整流程
python orchestrate.py --session-id 02323 ...

# 2. Agent 读取输出
Read: data/sessions/02323/output/final.png
Read: templates/fresh_blue_pink/references/single_example.png

# 3. Agent 检查清单
- 主体完整？✓
- 边缘清晰？✓
- 位置正确？✗（偏左了）
- 文字正确？✓

# 4. Agent 决策：需要调整位置
# 重新执行，调整 anchor 参数
python orchestrate.py --session-id 02323 --params-file adjusted_params.json --resume-from composition
```

## 相关文件

- `.cursor/rules/agent-skill-mode.mdc` - Agent 介入规范
- `.cursor/skills/design-orchestrator/scripts/orchestrate.py` - 需要修复的主文件
- `.cursor/skills/design-orchestrator/references/QUALITY_CHECKLIST.md` - 质量检查清单

---

**创建日期**: 2026-02-07  
**状态**: ❌ **核心功能缺失，需要立即修复**  
**影响**: Agent 无法执行视觉质量检查，违反规范要求
