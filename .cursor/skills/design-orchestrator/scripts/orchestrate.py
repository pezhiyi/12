#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
设计编排器 v4.0 - 三层架构重构版

架构：
1. 入口层 (Entry) - main() 解析参数，路由到执行层
2. 执行层 (Execution) - step_xxx() 方法，职责单一
3. 基础层 (Foundation) - ConfigManager/StateManager/CheckpointManager

核心原则：
1. 读懂模板需求（通过 ConfigManager）
2. 统一状态管理（通过 StateManager）
3. 检查点标准化（通过 CheckpointManager）
4. 调用 Skill 时设置环境变量（ORCHESTRATOR_CALLER）
"""

import argparse
import json
import sys
import os
import base64
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Any
from datetime import datetime

# Windows UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

PROJECT_ROOT = Path(__file__).resolve().parents[4].as_posix()

# 导入管理器模块
from managers import ConfigManager, StateManager, CheckpointManager


class DesignOrchestrator:
    """
    设计编排器 v4.0 - 三层架构
    
    使用管理器模块统一管理配置、状态、检查点
    """
    
    def __init__(self, session_id: str, template_id: str = None):
        self.session_id = session_id
        self.template_id = template_id
        self.session_dir = f"{PROJECT_ROOT}/data/sessions/{session_id}"
        
        # 确保目录存在
        os.makedirs(f"{self.session_dir}/input", exist_ok=True)
        os.makedirs(f"{self.session_dir}/process/extraction", exist_ok=True)
        os.makedirs(f"{self.session_dir}/process/composition", exist_ok=True)
        os.makedirs(f"{self.session_dir}/process/text", exist_ok=True)
        os.makedirs(f"{self.session_dir}/output", exist_ok=True)
        
        # 初始化管理器（基础层）
        self.state = StateManager(self.session_dir)
        self.config: Optional[ConfigManager] = None
        self.checkpoint: Optional[CheckpointManager] = None
        
        # 兼容旧代码的属性
        self.template_config = None
        self.business_analysis = None
        
        if template_id:
            self._init_managers(template_id)

    def _session_path(self) -> Path:
        return Path(f"{PROJECT_ROOT}/data/sessions/{self.session_id}")

    def _list_artifacts(self) -> Dict[str, Any]:
        """Return session artifacts without prescribing an execution order."""
        session_dir = self._session_path()
        input_dir = session_dir / "input"
        extraction_dir = session_dir / "process" / "extraction"
        composition_dir = session_dir / "process" / "composition"
        output_dir = session_dir / "output"

        input_images = []
        if input_dir.exists():
            input_images = sorted([p.as_posix() for p in input_dir.glob("*.*") if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}])

        def _latest(glob_pat: str, base: Path) -> Optional[str]:
            """按文件名排序获取最新文件"""
            files = sorted(base.glob(glob_pat))
            return files[-1].as_posix() if files else None
        
        def _latest_by_mtime(*patterns: str, base: Path) -> Optional[str]:
            """按修改时间获取多个模式中最新的文件
            
            用于识别 Agent 额外调用产生的文件（如 extract_*.png）
            """
            all_files = []
            for pat in patterns:
                all_files.extend(base.glob(pat))
            if not all_files:
                return None
            # 按修改时间排序，取最新
            latest = max(all_files, key=lambda f: f.stat().st_mtime)
            return latest.as_posix()

        # 获取最新的编辑输出（edit_*.png）
        latest_edit = _latest("edit_*.png", extraction_dir)
        # 获取最新的抠图输出（支持 head_*.png 和 extract_*.png，按修改时间取最新）
        latest_extraction = _latest_by_mtime("head_*.png", "extract_*.png", base=extraction_dir)
        
        return {
            "session_dir": session_dir.as_posix(),
            "input_images": input_images,
            "latest_edit": latest_edit,  # 新增：跟踪编辑步骤输出
            "latest_extraction": latest_extraction,
            # 优先使用编辑输出（如果存在），否则使用抠图输出
            "latest_process": latest_edit or latest_extraction,
            "latest_composition": _latest("compose_*.png", composition_dir),
            "final_output": (output_dir / "final.png").as_posix() if (output_dir / "final.png").exists() else None,
            "text_input_file": (session_dir / "text_input.json").as_posix(),
            "text_config_file": (session_dir / "text_config.json").as_posix(),
            "state_file": (session_dir / "state.json").as_posix(),
        }

    def _eval_condition(self, expr: Optional[str], subject_count: int) -> bool:
        """Minimal condition evaluator for simple subject_count comparisons."""
        if not expr:
            return True
        expr = expr.strip()
        ops = ["<=", ">=", "==", "!=", "<", ">"]
        for op in ops:
            if op in expr:
                left, right = [s.strip() for s in expr.split(op, 1)]
                if left != "subject_count":
                    return True
                try:
                    rhs = int(right)
                except ValueError:
                    return True
                if op == "<=":
                    return subject_count <= rhs
                if op == ">=":
                    return subject_count >= rhs
                if op == "==":
                    return subject_count == rhs
                if op == "!=":
                    return subject_count != rhs
                if op == "<":
                    return subject_count < rhs
                if op == ">":
                    return subject_count > rhs
        return True

    def _pipeline_actions(self, subject_count: int) -> List[Dict[str, Any]]:
        """Derive ordered actions from template pipeline.steps."""
        if not self.template_config:
            return []
        steps = (self.template_config.get("pipeline") or {}).get("steps", [])
        if not steps:
            return []
        ordered = sorted([s for s in steps if s.get("enabled", True)], key=lambda s: s.get("order", 0))

        action_map = {
            "input": "analyze",
            "preprocessing": "analyze",
            "extraction": "extract",
            "postprocessing": "extract",
            "normalization": "extract",
            "placement": "compose",
            "composition": "compose",
            "text": "text",
            "output": "commit_version",
        }

        actions = []
        for step in ordered:
            if not self._eval_condition(step.get("condition"), subject_count):
                continue
            action = action_map.get(step.get("type"))
            if not action:
                continue
            actions.append({
                "pipeline_step": step.get("id"),
                "type": step.get("type"),
                "name": step.get("name"),
                "action": action,
                "checkpoint": step.get("checkpoint"),
            })
        return actions

    # ========== 模板识别相关方法 (v4.1 新增) ==========
    
    def _list_templates(self) -> List[Dict[str, Any]]:
        """列出所有可用模板"""
        templates_dir = Path(PROJECT_ROOT) / "templates"
        result = []
        
        for tpl_dir in templates_dir.iterdir():
            if not tpl_dir.is_dir() or tpl_dir.name.startswith("_"):
                continue
            config_path = tpl_dir / "config.json"
            if not config_path.exists():
                continue
            
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                result.append({
                    "id": tpl_dir.name,
                    "name": config.get("name", tpl_dir.name),
                    "aliases": config.get("template_meta", {}).get("aliases", []),
                    "description": config.get("description", ""),
                })
            except Exception:
                continue
        
        return result

    def _match_template(self, hint: str) -> Optional[str]:
        """
        根据用户输入匹配模板
        优先级: id > name > aliases
        """
        if not hint:
            return None
        
        hint = hint.strip()
        templates_dir = Path(PROJECT_ROOT) / "templates"
        
        for tpl_dir in templates_dir.iterdir():
            if not tpl_dir.is_dir() or tpl_dir.name.startswith("_"):
                continue
            config_path = tpl_dir / "config.json"
            if not config_path.exists():
                continue
            
            # 精确匹配目录名/id
            if tpl_dir.name == hint:
                return tpl_dir.name
            
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                
                # 精确匹配 config.id
                if config.get("id") == hint:
                    return tpl_dir.name
                
                # 精确匹配 name
                if config.get("name") == hint:
                    return tpl_dir.name
                
                # 匹配 aliases
                aliases = config.get("template_meta", {}).get("aliases", [])
                if hint in aliases:
                    return tpl_dir.name
                    
            except Exception:
                continue
        
        return None

    def step_resolve_template(self, template_hint: str = None) -> Dict[str, Any]:
        """
        Step 0: 模板识别（必须首先执行）
        
        识别来源优先级:
        1. 已有会话的 state.template
        2. template_hint 匹配 (id > name > aliases)
        3. 无法识别时列出可用模板
        """
        # 1. 如果会话已存在，从 state.json 读取
        state = self._load_state()
        if state.get("template"):
            template_id = state["template"]
            config_path = f"templates/{template_id}/config.json"
            
            # 初始化管理器
            if not self.template_config:
                self._init_managers(template_id)
            
            # 获取 pipeline.steps 摘要
            pipeline_steps = (self.template_config or {}).get("pipeline", {}).get("steps", [])
            steps_summary = [
                {
                    "id": s.get("id"),
                    "order": s.get("order"),
                    "type": s.get("type"),
                    "api": s.get("api"),
                    "name": s.get("name"),
                }
                for s in sorted(pipeline_steps, key=lambda x: x.get("order", 0))
            ]
            
            return {
                "step": "resolve-template",
                "status": "success",
                "source": "session_state",
                "template_id": template_id,
                "config_path": config_path,
                "pipeline_steps": steps_summary,
                "agent_must": [
                    f"读取 {config_path} 查看完整配置",
                    "查看 pipeline.steps 确定执行步骤顺序",
                    "按 pipeline.steps[].api 依次调用 --step pipeline-action",
                ],
            }
        
        # 2. 从用户输入匹配模板
        if template_hint:
            template_id = self._match_template(template_hint)
            if template_id:
                config_path = f"templates/{template_id}/config.json"
                
                # 初始化管理器
                self._init_managers(template_id)
                
                # 更新 state.json
                state["template"] = template_id
                self._save_state(state)
                
                # 获取 pipeline.steps 摘要
                pipeline_steps = (self.template_config or {}).get("pipeline", {}).get("steps", [])
                steps_summary = [
                    {
                        "id": s.get("id"),
                        "order": s.get("order"),
                        "type": s.get("type"),
                        "api": s.get("api"),
                        "name": s.get("name"),
                    }
                    for s in sorted(pipeline_steps, key=lambda x: x.get("order", 0))
                ]
                
                return {
                    "step": "resolve-template",
                    "status": "success",
                    "source": "user_hint",
                    "matched_from": template_hint,
                    "template_id": template_id,
                    "config_path": config_path,
                    "pipeline_steps": steps_summary,
                    "agent_must": [
                        f"读取 {config_path} 查看完整配置",
                        "查看 pipeline.steps 确定执行步骤顺序",
                        "按 pipeline.steps[].api 依次调用 --step pipeline-action",
                    ],
                }
            else:
                # 未匹配到，列出可用模板
                available = self._list_templates()
                return {
                    "step": "resolve-template",
                    "status": "no_match",
                    "hint_provided": template_hint,
                    "available_templates": available,
                    "agent_must": ["请用户从可用模板中选择"],
                }
        
        # 3. 列出可用模板让用户选择
        available = self._list_templates()
        return {
            "step": "resolve-template",
            "status": "need_selection",
            "available_templates": available,
            "agent_must": ["请用户选择模板"],
        }

    # ========== Pipeline Action 相关方法 (v4.1 新增) ==========
    
    def _find_pipeline_step(self, action_id: str) -> Optional[Dict[str, Any]]:
        """根据 action_id 查找 pipeline 步骤配置"""
        if not self.template_config:
            return None
        
        steps = (self.template_config.get("pipeline") or {}).get("steps", [])
        for step in steps:
            if step.get("id") == action_id:
                return step
        return None

    def step_pipeline_action(self, action_id: str, input_image: str = None,
                              prompt_override: str = None, model_override: str = None,
                              dry_run: bool = False) -> Dict[str, Any]:
        """
        执行模板定义的单个 pipeline 步骤
        
        模板配置是**参考**，Agent 可根据实际情况覆盖参数。
        
        Args:
            action_id: 步骤 ID（如 subject_1_step_1）
            input_image: 输入图片路径（可选，默认使用上一步输出）
            prompt_override: Agent 自定义 prompt（Base64 编码，覆盖模板默认值）
            model_override: Agent 自定义模型（覆盖模板默认值）
            dry_run: 如果为 True，只返回模板参考配置，不执行
        """
        # 检查模板是否加载
        if not self.template_config:
            return {
                "step": "pipeline-action",
                "status": "error",
                "error": "模板未加载，请先执行 --step resolve-template",
            }
        
        # 查找步骤配置
        step_config = self._find_pipeline_step(action_id)
        if not step_config:
            available_steps = [
                s.get("id") for s in 
                (self.template_config.get("pipeline") or {}).get("steps", [])
            ]
            return {
                "step": "pipeline-action",
                "status": "error",
                "error": f"未找到步骤 {action_id}",
                "available_steps": available_steps,
            }
        
        template_api = step_config.get("api", "")
        # 兼容 config 与 params：模板可能将 prompt 放在 config 中
        template_params = {**step_config.get("config", {}), **step_config.get("params", {})}
        step_type = step_config.get("type", "")
        step_name = step_config.get("name", action_id)
        
        # ========== 智能 API/模型选择（核心修复） ==========
        # 优先级：Agent 覆盖 > 图片分析推荐 > 模板默认
        # 模板只是参考，实际选择基于图片分析结果
        
        # 模型-API 映射表（提前定义，供多处使用）
        model_api_map = {
            # 编辑模型
            "nano-banana": "/api/nano-banana",
            "nano-banana-pro": "/api/nano-banana-pro",
            "flux-2-pro": "/api/flux-edit",
            "flux-1.1-pro": "/api/flux-edit",
            "flux-dev": "/api/flux-edit",
            "flux-schnell": "/api/flux-edit",
            # 抠图模型
            "birefnet": "/api/biref-remove-bg",
            "background-remover-851": "/api/basic-remove-bg",
            # 废弃模型（保留兼容）
            "flux-kontext": "/api/flux-edit",
            "rembg": "/api/biref-remove-bg",
        }
        
        # 加载 state.json 中的智能分析结果
        state = self._load_state()
        model_rec = state.get("model_recommendation", {})
        image_analysis = state.get("image_analysis", {})
        generated_prompt = state.get("generated_prompt", {})
        
        # ========== 智能 API 选择（基于图片难度 + 模板参考） ==========
        # 核心逻辑：
        # 1. 模板 API 是参考，表明任务类型偏好
        # 2. 图片难度决定是否需要升级/跨系列选择
        # 3. Agent 可通过 --model-override 覆盖
        
        api = template_api  # 默认使用模板 API
        smart_selection_info = None
        
        # 各模型能力矩阵
        MODEL_CAPABILITIES = {
            # Flux 系列：语义理解强，适合复杂 prompt
            "flux-2-pro": {"strength": "semantic", "edge_quality": "medium", "cost": 0.05, "complex_prompt": True},
            "flux-dev": {"strength": "semantic", "edge_quality": "low", "cost": 0.025, "complex_prompt": False},
            # Nano Banana 系列：边缘处理强，适合难抠图
            "nano-banana": {"strength": "edge", "edge_quality": "medium", "cost": 0.02, "complex_prompt": False},
            "nano-banana-pro": {"strength": "edge", "edge_quality": "high", "cost": 0.08, "complex_prompt": False},
        }
        
        # 编辑类 API 列表
        edit_apis = [
            "/api/nano-banana", "/api/nano-banana-pro",
            "/api/flux-edit", "/api/flux-kontext-edit", "/api/flux-2-pro-edit"
        ]
        # 抠图类 API 列表
        extract_apis = ["/api/biref-remove-bg", "/api/basic-remove-bg"]
        
        # 判断模板 API 系列
        template_is_flux = template_api in ["/api/flux-edit", "/api/flux-kontext-edit", "/api/flux-2-pro-edit"]
        template_is_nano = template_api in ["/api/nano-banana", "/api/nano-banana-pro"]
        
        # 判断步骤类型（兼容 edit/editing/extraction）
        if step_type in ["edit", "editing", "extraction"] and not model_override:
            is_edit_step = step_type in ["edit", "editing"] or template_api in edit_apis
            is_extract_step = template_api in extract_apis
            
            if is_edit_step and image_analysis:
                # ========== 核心：基于图片特征的智能选择 ==========
                difficulty = image_analysis.get("extraction_difficulty", {})
                difficulty_level = difficulty.get("level", "medium")
                difficulty_reasons = difficulty.get("reasons", [])
                bg_info = image_analysis.get("background", {})
                head_info = image_analysis.get("head", {})
                
                # 判断图片特征
                has_fuzzy_boundary = head_info.get("boundary_clarity") == "fuzzy" or \
                                    "边界模糊" in str(difficulty_reasons)
                has_complex_bg = bg_info.get("complexity") in ["complex", "high"] or \
                                bg_info.get("contrast_with_subject") == "low"
                needs_high_edge_quality = has_fuzzy_boundary or has_complex_bg
                
                # 智能选择逻辑
                selected_model = None
                selection_reason = ""
                
                if difficulty_level == "easy":
                    # 简单图片：使用模板推荐（成本优化）
                    if template_is_flux:
                        selected_model = "flux-dev"  # 用便宜的 Flux
                        selection_reason = "图片简单，使用 Flux 系列（成本优化）"
                    else:
                        selected_model = "nano-banana"
                        selection_reason = "图片简单，使用基础模型"
                        
                elif difficulty_level == "medium":
                    # 中等难度：根据模板偏好选择
                    if template_is_flux:
                        selected_model = "flux-2-pro"  # 保持 Flux，但用 Pro
                        selection_reason = "中等难度，保持模板推荐的 Flux 系列"
                    else:
                        selected_model = "nano-banana"
                        selection_reason = "中等难度，使用基础模型，不满意可升级"
                        
                elif difficulty_level == "hard":
                    # 困难图片：优先边缘处理能力
                    if needs_high_edge_quality:
                        # 边界模糊/背景复杂 → nano-banana-pro（边缘处理更强）
                        selected_model = "nano-banana-pro"
                        selection_reason = f"图片困难（{', '.join(difficulty_reasons[:2])}），nano-banana-pro 边缘处理更强"
                    elif template_is_flux:
                        # 模板用 Flux 且 prompt 复杂 → 保持 Flux-2-pro
                        selected_model = "flux-2-pro"
                        selection_reason = "图片困难，但模板 prompt 针对 Flux 优化，保持 Flux-2-pro"
                    else:
                        selected_model = "nano-banana-pro"
                        selection_reason = "图片困难，升级到 nano-banana-pro"
                
                # 应用选择
                if selected_model and selected_model in model_api_map:
                    api = model_api_map[selected_model]
                    smart_selection_info = {
                        "source": "smart_analysis",
                        "template_api": template_api,
                        "template_series": "flux" if template_is_flux else ("nano" if template_is_nano else "other"),
                        "selected_model": selected_model,
                        "reason": selection_reason,
                        "difficulty_level": difficulty_level,
                        "image_features": {
                            "fuzzy_boundary": has_fuzzy_boundary,
                            "complex_background": has_complex_bg,
                            "needs_high_edge_quality": needs_high_edge_quality,
                        },
                        "confidence": difficulty.get("confidence"),
                    }
                    
            elif is_extract_step:
                # 纯抠图步骤：使用推荐的抠图模型
                recommended_model = model_rec.get("extract_model", "birefnet") if model_rec else "birefnet"
                if recommended_model and recommended_model in model_api_map:
                    api = model_api_map[recommended_model]
                    smart_selection_info = {
                        "source": "image_analysis",
                        "selected_model": recommended_model,
                        "reason": "智能抠图模型选择",
                    }
        
        # 构建模板参考配置（供 Agent 参考）
        template_reference = {
            "api": template_api,  # 显示原始模板 API
            "type": step_type,
            "name": step_name,
            "params": {
                "prompt": template_params.get("prompt", ""),
                "prompt_preview": template_params.get("prompt", "")[:200] + "..." if len(template_params.get("prompt", "")) > 200 else template_params.get("prompt", ""),
                "other": {k: v for k, v in template_params.items() if k != "prompt"}
            }
        }
        
        # dry_run 模式：返回模板参考 + 智能选择信息
        if dry_run:
            result = {
                "step": "pipeline-action",
                "status": "dry_run",
                "action_id": action_id,
                "template_reference": template_reference,
                "smart_selection": smart_selection_info or {"source": "template", "reason": "无图片分析结果，使用模板默认"},
                "will_use": {
                    "api": api,
                    "model": smart_selection_info.get("selected_model") if smart_selection_info else "模板默认",
                },
                "agent_should": [
                    "1. 查看智能选择结果（smart_selection）",
                    "2. 系统基于图片难度 + 模板参考智能选择最优模型",
                    "3. 如需覆盖，使用 --model-override 指定模型",
                    "4. 如需修改 prompt，使用 --prompt-b64 覆盖",
                    "5. 去掉 --dry-run 参数执行",
                ],
                "example_commands": {
                    "use_smart_selection": f"python orchestrate.py --step pipeline-action --session-id {self.session_id} --action-id {action_id}",
                    "with_custom_prompt": f"python orchestrate.py --step pipeline-action --session-id {self.session_id} --action-id {action_id} --prompt-b64 <your_prompt_b64>",
                    "with_custom_model": f"python orchestrate.py --step pipeline-action --session-id {self.session_id} --action-id {action_id} --model-override nano-banana-pro",
                }
            }
            # 如果有智能生成的 prompt，也显示出来
            if generated_prompt.get("text"):
                result["smart_prompt"] = {
                    "text_preview": generated_prompt["text"][:300] + "..." if len(generated_prompt.get("text", "")) > 300 else generated_prompt.get("text", ""),
                    "b64": generated_prompt.get("b64"),
                    "note": "基于图片分析生成的定制化 prompt，不传 --prompt-b64 时自动使用",
                }
            return result
        
        print(f"🔧 Pipeline Action: {step_name}")
        if smart_selection_info:
            print(f"   🤖 智能选择 API: {api} (模型: {smart_selection_info.get('recommended_model')})")
            print(f"   📊 基于: {smart_selection_info.get('reason')}")
            if smart_selection_info.get('difficulty_level'):
                print(f"   📈 难度: {smart_selection_info.get('difficulty_level')} (置信度: {smart_selection_info.get('confidence', 'N/A')})")
        else:
            print(f"   📋 模板 API: {api}")
        print(f"   Type: {step_type}")
        
        # 确定最终使用的参数（Agent 覆盖 > 智能生成 > 模板默认）
        final_params = template_params.copy()
        prompt_source = "template"
        
        if prompt_override:
            # 解码 Agent 提供的 prompt
            try:
                custom_prompt = base64.b64decode(prompt_override).decode('utf-8')
                final_params["prompt"] = custom_prompt
                prompt_source = "agent_override"
                print(f"   ✏️ 使用 Agent 自定义 prompt")
            except Exception as e:
                return {
                    "step": "pipeline-action",
                    "status": "error",
                    "error": f"prompt_override 解码失败: {e}",
                }
        elif generated_prompt.get("text") and step_type in ["edit", "extraction"]:
            # 使用智能生成的 prompt（基于图片分析）
            final_params["prompt"] = generated_prompt["text"]
            prompt_source = "smart_generated"
            print(f"   🤖 使用智能生成 prompt (基于图片分析)")
        else:
            print(f"   📋 使用模板默认 prompt")
        
        if model_override:
            # Agent 显式指定模型，覆盖智能选择
            if model_override in model_api_map:
                api = model_api_map[model_override]
                print(f"   ✏️ Agent 覆盖: 使用指定模型 {model_override}")
                smart_selection_info = None  # 清除智能选择信息
        
        # 确定输入图片
        if not input_image:
            artifacts = self._list_artifacts()
            step_order = step_config.get("order", 0)
            
            # 根据步骤类型和顺序选择输入
            if step_type == "extraction" and step_order == 1:
                # 第一个抠图步骤，使用原始输入
                input_images = artifacts.get("input_images", [])
                if input_images:
                    input_image = input_images[0]
            else:
                # 其他步骤，优先使用最新处理输出（编辑 > 抠图 > 原始输入）
                # 修复：添加 latest_process 优先级，确保编辑步骤输出被正确使用
                input_image = artifacts.get("latest_process") or \
                             artifacts.get("latest_extraction") or \
                             (artifacts.get("input_images") or [None])[0]
        
        if not input_image:
            return {
                "step": "pipeline-action",
                "status": "error",
                "error": "未找到输入图片，请通过 --input 指定",
            }
        
        # API 路由表（使用最终参数）
        # 修复：添加完整的 API 处理器映射
        api_handlers = {
            # 抠图 API
            "/api/basic-remove-bg": lambda: self._run_basic_extraction(input_image, final_params),
            "/api/biref-remove-bg": lambda: self._run_extraction(input_image),
            # 编辑 API - Flux 系列（已修复：Agent 智能选择模型）
            "/api/flux-2-pro-edit": lambda: self._run_flux_edit(input_image, final_params),    # 新版本（推荐）
            "/api/flux-edit": lambda: self._run_flux_edit(input_image, final_params),          # 别名
            "/api/flux-kontext-edit": lambda: self._run_flux_edit(input_image, final_params),  # 已废弃（保留兼容）
            # 编辑 API - Nano Banana 系列
            "/api/nano-banana": lambda: self._run_nano_edit(input_image, final_params),
            "/api/nano-banana-pro": lambda: self._run_nano_edit(input_image, final_params, pro=True),
        }
        
        handler = api_handlers.get(api)
        if not handler:
            return {
                "step": "pipeline-action",
                "status": "error",
                "error": f"未知 API: {api}",
                "supported_apis": list(api_handlers.keys()),
            }
        
        # 执行
        result = handler()
        
        if result.get("success"):
            # 加载检查点配置
            checkpoint_name = f"after_{step_type}" if step_type else None
            checkpoint_config = self._load_checkpoint_config(checkpoint_name) if checkpoint_name else {}
            
            return {
                "step": "pipeline-action",
                "status": "success",
                "action_id": action_id,
                "api": api,
                "step_name": step_name,
                "input": input_image,
                "output": result.get("output"),
                "params_used": {
                    "prompt_source": prompt_source,  # template / smart_generated / agent_override
                    "model_source": "agent_override" if model_override else ("smart_selection" if smart_selection_info else "template"),
                    "prompt_preview": final_params.get("prompt", "")[:100] + "..." if len(final_params.get("prompt", "")) > 100 else final_params.get("prompt", ""),
                },
                "smart_selection": smart_selection_info,  # 智能选择信息（如果有）
                "template_reference": template_reference,
                "checkpoint": {
                    "name": checkpoint_name,
                    "required": checkpoint_config.get("enabled", False),
                    "reference_image": self._get_reference_image_path(),
                } if checkpoint_config else None,
                "agent_must": [
                    f"用 Read 工具查看输出图片: {result.get('output')}",
                    "检查结果是否符合预期",
                    "如果不满意，可以调整 prompt 后重新执行",
                    "如果满意，继续下一个 pipeline 步骤",
                ],
            }
        else:
            return {
                "step": "pipeline-action",
                "status": "error",
                "action_id": action_id,
                "api": api,
                "smart_selection": smart_selection_info,
                "template_reference": template_reference,
                "error": result.get("error"),
                "agent_should": [
                    "检查错误原因",
                    "考虑调整 prompt 或模型后重试",
                    "可以使用 --model-override 尝试不同模型",
                ],
            }

    def _run_basic_extraction(self, input_image: str, params: Dict) -> Dict[str, Any]:
        """执行基础抠图 (birefnet)
        
        注意：原 rembg 模型已废弃，统一使用 birefnet
        可用模型：birefnet, background-remover-851
        """
        print(f"   执行: basic-remove-bg (birefnet)")
        
        # 统一使用序号命名
        output_dir = Path(self.session_dir) / "process" / "extraction"
        output_dir.mkdir(parents=True, exist_ok=True)
        existing = list(output_dir.glob("head_*.png"))
        seq = len(existing) + 1
        output_path = str(output_dir / f"head_{seq:03d}.png")
        
        cmd = [
            "python", f"{PROJECT_ROOT}/.cursor/skills/subject-extraction/scripts/extract.py",
            "--input", input_image,
            "--output", output_path,
            "--model", "birefnet"  # 修复：rembg → birefnet
        ]
        
        try:
            proc = self._run_subprocess(cmd, timeout=60)
            if proc.returncode == 0:
                self.state.update_current_file("extraction", output_path)
                return {"success": True, "output": output_path}
            return {"success": False, "error": proc.stderr or "Unknown error"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _select_flux_model(self, prompt: str, image_count: int = 1, budget_constraint: Optional[float] = None) -> str:
        """智能选择 Flux 模型（Agent 决策）
        
        根据任务需求选择最合适的模型：
        - flux-2-pro: 最强（8图参考、文字优秀、JSON prompt）
        - flux-dev: 中等（单图、低成本）
        - flux-1.1-pro: 艺术（无文字能力）
        - flux-schnell: 快速预览（生成专用）
        
        决策规则（优先级从高到低）：
        1. 需要多参考图 → flux-2-pro（唯一支持8图）
        2. 需要文字渲染 → flux-2-pro（文字能力最强）
        3. 成本约束严格 → flux-dev（最便宜）
        4. 默认 → flux-2-pro（最可靠）
        """
        # 检查是否需要多图参考
        if image_count > 1:
            return "flux-2-pro"
        
        # 检查是否需要文字渲染
        text_keywords = ["文字", "text", "letter", "word", "字", "符号", "symbol", "写", "add text", "render"]
        if any(keyword.lower() in prompt.lower() for keyword in text_keywords):
            return "flux-2-pro"
        
        # 检查 JSON 结构化 prompt
        if prompt.strip().startswith("{"):
            return "flux-2-pro"  # JSON prompt 需要 flux-2-pro
        
        # 成本约束检查
        if budget_constraint and budget_constraint < 0.025:
            # 预算 < $0.025 时用 flux-schnell（仅生成模式）
            # 但如果需要编辑，至少用 flux-dev
            return "flux-dev"
        
        # 默认：flux-2-pro（最强、最可靠）
        return "flux-2-pro"

    def _run_flux_edit(self, input_image: str, params: Dict) -> Dict[str, Any]:
        """执行 Flux 编辑 - Agent 智能模型选择
        
        注意：原 flux-kontext 模型已废弃
        使用 Agent 智能选择机制选择最合适的 Flux 模型：
        - 多参考图 → flux-2-pro
        - 需要文字 → flux-2-pro
        - 成本敏感 → flux-dev
        - 其他 → flux-2-pro（默认）
        """
        prompt = params.get("prompt", "")
        if not prompt:
            return {"success": False, "error": "params.prompt 未定义"}
        
        # Agent 智能选择模型
        image_count = params.get("image_count", 1)
        max_cost = params.get("max_cost")
        
        flux_model = self._select_flux_model(
            prompt=prompt,
            image_count=image_count,
            budget_constraint=max_cost
        )
        
        print(f"   执行: flux-edit (Agent 选择: {flux_model})")
        print(f"      提示词分析：{len(prompt)} 字符，{image_count} 图参考")
        
        output_dir = f"{self.session_dir}/process/extraction"
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        output_format = params.get("outputFormat", "png")
        if output_format not in ("png", "jpg", "webp"):
            output_format = "png"
        
        # Base64 编码 prompt
        prompt_b64 = base64.b64encode(prompt.encode('utf-8')).decode('ascii')
        
        cmd = [
            "python", f"{PROJECT_ROOT}/.cursor/skills/image-generator/scripts/edit.py",
            "--input", input_image,
            "--prompt-b64", prompt_b64,
            "--model", flux_model,  # 使用 Agent 选择的模型
            "--out-dir", output_dir,
            "--output-format", output_format
        ]
        
        try:
            proc = self._run_subprocess(cmd, timeout=120)
            if proc.returncode == 0:
                # 查找输出文件（按模板指定的格式）
                output_files = sorted(Path(output_dir).glob(f"edit_*.{output_format}"))
                if output_files:
                    output_path = str(output_files[-1])
                    # 更新 extraction 和 latest_edit（用于 pipeline 跟踪）
                    self.state.update_current_file("extraction", output_path)
                    self.state.update_current_file("latest_edit", output_path)
                    print(f"      ✓ 编辑成功: {output_path}")
                    return {"success": True, "output": output_path, "model_used": flux_model}
                return {"success": False, "error": "未找到输出文件"}
            return {"success": False, "error": proc.stderr or "Unknown error"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _run_nano_edit(self, input_image: str, params: Dict, pro: bool = False) -> Dict[str, Any]:
        """执行 nano-banana 编辑
        
        输出文件由 edit.py 自动生成: edit_{NNN}.png
        支持 outputFormat 参数（模板可指定 png 以保留透明通道）
        """
        model = "nano-banana-pro" if pro else "nano-banana"
        print(f"   执行: {model}")
        
        prompt = params.get("prompt", "")
        if not prompt:
            return {"success": False, "error": "params.prompt 未定义"}
        
        output_dir = f"{self.session_dir}/process/extraction"
        output_format = params.get("outputFormat", "png")
        if output_format not in ("png", "jpg", "webp"):
            output_format = "png"
        
        # Base64 编码 prompt
        prompt_b64 = base64.b64encode(prompt.encode('utf-8')).decode('ascii')
        
        cmd = [
            "python", f"{PROJECT_ROOT}/.cursor/skills/image-generator/scripts/edit.py",
            "--input", input_image,
            "--prompt-b64", prompt_b64,
            "--model", model,
            "--out-dir", output_dir,
            "--output-format", output_format
        ]
        
        try:
            proc = self._run_subprocess(cmd, timeout=120)
            if proc.returncode == 0:
                # 查找输出文件
                output_files = sorted(Path(output_dir).glob(f"edit_*.png"))
                if output_files:
                    output_path = str(output_files[-1])
                    self.state.update_current_file("extraction", output_path)
                    return {"success": True, "output": output_path}
                return {"success": False, "error": "未找到输出文件"}
            return {"success": False, "error": proc.stderr or "Unknown error"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ========== 原有方法 ==========

    def run_pipeline(self, input_image: Optional[str], budget: float, model: str, scale: float,
                     anchor: str, subject_count: int) -> Dict[str, Any]:
        """Execute steps in template-defined pipeline order."""
        if not self.template_config:
            return {"step": "run-pipeline", "status": "error", "error": "template not loaded"}

        actions = self._pipeline_actions(subject_count)
        if not actions:
            return {"step": "run-pipeline", "status": "error", "error": "pipeline.steps not defined"}

        results: List[Dict[str, Any]] = []

        for action in actions:
            action_type = action.get("action")
            if action_type == "analyze":
                if not input_image or not self.template_id:
                    return {
                        "step": "run-pipeline",
                        "status": "error",
                        "error": "analyze requires --input and --template",
                    }
                results.append(self.step_analyze(input_image, budget))
            elif action_type == "extract":
                results.append(self.step_extract(model, ""))  # prompt from state.json if available
            elif action_type == "compose":
                results.append(self.step_compose(scale, anchor, None))
            elif action_type == "text":
                results.append(self.step_text(None))
            elif action_type == "commit_version":
                results.append({
                    "step": "commit_version",
                    "status": "pending",
                    "reason": "use order-history-manager to record version",
                })
            else:
                results.append({
                    "step": action_type,
                    "status": "skipped",
                    "reason": "unsupported action type",
                })

        return {
            "step": "run-pipeline",
            "status": "success",
            "pipeline_actions": actions,
            "results": results,
        }

    def step_next(self, subject_count: int = 1) -> Dict[str, Any]:
        """
        Dynamic recommendation entrypoint.

        This step does NOT execute any editing. It returns:
        - current session artifacts (paths for Agent visual inspection)
        - template workflow/pipeline hints
        - suggested actions (non-binding), so the Agent can decide after viewing images
        """
        state = self._load_state()
        artifacts = self._list_artifacts()

        # Ensure template is loaded if possible
        if not self.template_id:
            self.template_id = state.get("template")
        if self.template_id and not self.template_config:
            self._load_template()

        template_meta = (self.template_config or {}).get("template_meta", {})
        agent_summary = (self.template_config or {}).get("_agent_summary", {})
        template_workflow = agent_summary.get("workflow", {})
        pipeline_steps = (self.template_config or {}).get("pipeline", {}).get("steps", [])
        pipeline_actions = self._pipeline_actions(subject_count)

        reference_image = self._get_reference_image_path() if self.template_id else None
        placement_guide = self._get_reference_placement_guide() if self.template_id else None

        suggested_actions: List[Dict[str, Any]] = []

        if not self.template_id:
            suggested_actions.append({
                "action": "provide_template",
                "reason": "未找到 template（建议传 --template，或先运行 analyze 让 state.json 记录 template）",
            })
            return {
                "step": "next",
                "status": "error",
                "error": "template not loaded",
                "artifacts": artifacts,
                "suggested_actions": suggested_actions,
            }

        # Recommend analyze only when there's no prompt/model decision cached
        has_cached_prompt = bool(state.get("generated_prompt", {}).get("b64"))
        has_input = bool(artifacts.get("input_images"))

        if has_input and not has_cached_prompt:
            suggested_actions.append({
                "action": "analyze",
                "command": f"python orchestrate.py --step analyze --session-id {self.session_id} --template {self.template_id} --input <path-to-input>",
                "reason": "需要基于模板 + 输入图生成 prompt/model 决策（会写入 state.json 供后续步骤复用）",
                "agent_must": [
                    "查看模板 config.json 的 _agent_summary.workflow / pipeline.steps",
                    "查看参考图（如有）理解目标效果",
                ],
            })

        # Recommend extract if no extracted head yet (based on artifacts)
        if has_input and not artifacts.get("latest_extraction"):
            if has_cached_prompt:
                suggested_actions.append({
                    "action": "extract",
                    "command": f"python orchestrate.py --step extract --session-id {self.session_id} --model <model>",
                    "reason": "当前会话没有抠图产物；可使用 state.json 中缓存的 prompt（或传 --prompt-b64 覆盖）",
                    "agent_must": [
                        "执行后用 Read 查看抠图结果，并按 checkpoint.must_check 逐项检查",
                    ],
                })
            else:
                suggested_actions.append({
                    "action": "extract_requires_analyze",
                    "reason": "当前会话没有抠图产物，但也没有缓存 prompt；建议先 analyze，再 extract",
                })

        # Recommend compose if extraction exists but composition does not
        if artifacts.get("latest_extraction") and not artifacts.get("latest_composition"):
            suggested_actions.append({
                "action": "compose",
                "command": f"python orchestrate.py --step compose --session-id {self.session_id} --scale <scale> --anchor <x,y>",
                "reason": "已有抠图产物但没有合成产物；Agent 应基于当前输出图和参考图决定 scale/anchor",
                "agent_must": [
                    "Read 当前合成输出与参考图对比（位置/大小/遮挡）",
                    "如 placement_guide 有 target_center/area_ratio，按容差定量检查",
                ],
            })

        # Recommend text if template enables text and no final output yet
        text_enabled = bool((self.template_config or {}).get("text", {}).get("enabled", False))
        if artifacts.get("latest_composition") and text_enabled and not artifacts.get("final_output"):
            suggested_actions.append({
                "action": "text",
                "command": f"python orchestrate.py --step text --session-id {self.session_id}",
                "reason": "模板启用文字且已有合成产物；文字内容必须通过 text_input.json 传入",
                "agent_must": [
                    "先写入 text_input.json，再执行 text",
                    "执行后用 Read 查看最终图，按 checkpoint.must_rollback_if 判断是否回退",
                ],
            })

        # If final exists, recommend version logging
        if artifacts.get("final_output"):
            suggested_actions.append({
                "action": "commit_version",
                "reason": "已有最终输出；按规则建议调用 order-history-manager 记录版本",
            })

        # Always provide context action
        suggested_actions.append({
            "action": "get_edit_context",
            "command": f"python orchestrate.py --step get-edit-context --session-id {self.session_id}",
            "reason": "读取当前图层参数、历史产物与编辑决策约束，便于增量调整",
        })

        return {
            "step": "next",
            "status": "success",
            "template": {
                "id": self.template_id,
                "meta": template_meta,
                "agent_summary": {
                    "task_type": agent_summary.get("task_type"),
                    "extraction_target": agent_summary.get("extraction_target"),
                    "text_enabled": agent_summary.get("text_enabled"),
                    "max_subjects": agent_summary.get("max_subjects"),
                    "workflow": template_workflow,
                },
                "pipeline_steps": [
                    {
                        "id": s.get("id"),
                        "order": s.get("order"),
                        "type": s.get("type"),
                        "category": s.get("category"),
                        "api": s.get("api"),
                        "name": s.get("name"),
                        "checkpoint": s.get("checkpoint"),
                    }
                    for s in (pipeline_steps or [])
                ],
            },
            "subject_count": subject_count,
            "artifacts": artifacts,
            "pipeline_actions": pipeline_actions,
            "inspection_targets": {
                "reference_image": reference_image,
                "placement_guide": placement_guide,
                "current_output": state.get("current_output") or artifacts.get("final_output") or artifacts.get("latest_composition") or artifacts.get("latest_extraction"),
            },
            "suggested_actions": suggested_actions,
            "note": "编排器不执行硬编码步骤链路；Agent 必须先 Read 当前输出图和参考图，再决定执行哪一步。",
        }

    def _init_managers(self, template_id: str):
        """
        初始化管理器（新方法 - 使用基础层）
        
        Args:
            template_id: 模板ID
        """
        self.template_id = template_id
        template_dir = f"{PROJECT_ROOT}/templates/{template_id}"
        
        # 初始化配置管理器
        self.config = ConfigManager(template_id, PROJECT_ROOT)
        if self.config.load():
            self.config.load_variant()  # 自动选择变体
        
        # 初始化检查点管理器
        self.checkpoint = CheckpointManager(template_dir)
        self.checkpoint.load()
        
        # 兼容旧代码：保持 template_config 和 business_analysis
        self.template_config = self.config.config
        self.business_analysis = self.config.analyze_business_goal()
        
        # 初始化会话状态
        self.state.initialize(template_id)
        
        print(f"   ✅ 管理器初始化完成: template={template_id}")
    
    def _load_template(self):
        """
        加载模板配置
        
        内部调用 _init_managers() 统一初始化
        """
        if self.config:
            # 如果管理器已初始化，直接返回
            return
        
        # 使用统一的初始化方法
        if self.template_id:
            self._init_managers(self.template_id)
    
    def step_analyze(self, input_image: str, budget: float = 0.30) -> Dict:
        """
        Analyze: 智能分析 - 结合模板需求和图片特征
        
        流程：
        1. 读取模板，了解任务目标（如：抠头）
        2. 深度分析输入图片（头部位置、清晰度、边界、背景等）
        3. 基于图片分析结果选择模型
        4. 生成针对当前图片的定制化提示词
        """
        print(f"📊 Analyze: 智能分析（模板需求 + 图片特征）...")
        
        if not self.business_analysis:
            return {"step": "analyze", "status": "error", "error": "模板未加载"}
        
        # 复制输入图片到 session/input 目录
        import shutil
        input_path = Path(input_image).resolve()
        input_dest = Path(f"{self.session_dir}/input/{input_path.name}").resolve()
        input_dest.parent.mkdir(parents=True, exist_ok=True)
        
        # 检查源文件和目标文件是否相同，避免 SameFileError
        if input_path.exists() and input_path != input_dest:
            shutil.copy(input_path, input_dest)
            print(f"   📁 输入图片已复制到: {input_dest}")
        elif input_path == input_dest:
            print(f"   📁 输入图片已在目标位置: {input_dest}")
        
        ba = self.business_analysis
        
        # ========== 核心：深度分析输入图片 ==========
        print(f"   🔍 正在分析输入图片特征...")
        image_analysis = self._analyze_input_image(input_image)
        
        # ========== 基于图片分析选择模型 ==========
        print(f"   🤖 基于图片特征选择最优模型...")
        model_recommendation = self._recommend_model_for_quality(budget, input_image, image_analysis)
        
        # ========== 生成针对当前图片的定制化提示词 ==========
        print(f"   📝 生成定制化提示词...")
        customized_prompt = self._generate_customized_prompt(ba, image_analysis)
        prompt_b64 = base64.b64encode(customized_prompt.encode('utf-8')).decode('utf-8')
        
        # 构建结果
        result = {
            "step": "analyze",
            "status": "success",
            "input_image": input_image,
            "template": self.template_id,
            
            # 核心：业务目标理解
            "business_understanding": ba["business_understanding"],
            
            # ========== 新增：图片分析结果 ==========
            "image_analysis": {
                "status": image_analysis.get("status"),
                "head": image_analysis.get("head", {}),
                "subject": image_analysis.get("subject", {}),
                "background": image_analysis.get("background", {}),
                "quality": image_analysis.get("quality", {}),
                "extraction_difficulty": image_analysis.get("extraction_difficulty", {}),
            },
            
            # 决策策略
            "decisions": ba["decisions"],
            
            # 原始配置
            "template_requirements": ba["raw_config"],
            
            # ========== 定制化提示词 ==========
            "generated_prompt": {
                "text": customized_prompt,
                "b64": prompt_b64,
                "customization_notes": image_analysis.get("prompt_suggestions", {}),
                "strategy": ba["prompt_strategy"]
            },
            
            # ========== 智能模型推荐 ==========
            "model_recommendation": model_recommendation,
            
            # Agent 决策摘要
            "smart_decision_summary": self._generate_decision_summary(
                ba, image_analysis, model_recommendation, customized_prompt
            ),
            
            # 编辑决策检查点（强制 Agent 介入）
            "edit_decision_checkpoint": {
                "warning": "⚠️ 调用编辑 API 前，必须执行四步决策流程！",
                "business_goal": ba["business_understanding"]["core_value"],
                "not_allowed": ba["business_understanding"].get("what_NOT_to_do", []),
                "four_step_required": True,
                "must_output_before_edit": [
                    "Step 1 - 业务目标：{从模板读取}",
                    "Step 2 - 核心价值：{什么不能动}",
                    "Step 3 - 用户需求：{具体要改什么}",
                    "Step 4 - Prompt：{包含禁止项}"
                ]
            }
        }
        
        # 保存状态（包含图片分析）
        state = {
            "template": self.template_id, 
            "input": input_image,
            "business_analysis": ba,
            "image_analysis": image_analysis,
            "model_recommendation": model_recommendation,
            # Cache prompt so later steps don't require command-line Chinese/Base64 juggling.
            "generated_prompt": {
                "text": customized_prompt,
                "b64": prompt_b64,
            },
        }
        with open(f"{self.session_dir}/state.json", 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
        
        return result
    
    def _generate_customized_prompt(self, ba: Dict, image_analysis: Dict) -> str:
        """基于模板需求和图片分析生成定制化提示词"""
        
        extraction_target = ba["raw_config"].get("extraction_target", "head")
        understanding = ba["business_understanding"]
        suggestions = image_analysis.get("prompt_suggestions", {})
        
        prompt_parts = []
        
        # 1. 基础任务指令
        if extraction_target == "head":
            head_desc = suggestions.get("head_description", "the pet's head")
            prompt_parts.append(f"Extract {head_desc} from this image.")
            prompt_parts.append("Remove everything except the head - no neck, no body, no background.")
        else:
            prompt_parts.append("Extract the main subject from this image, remove the background.")
        
        # 2. 位置提示（帮助 AI 找到目标）
        location_hint = suggestions.get("location_hint")
        if location_hint:
            prompt_parts.append(location_hint)
        
        # 3. 边缘处理指令（基于图片分析）
        edge_instruction = suggestions.get("edge_instruction")
        if edge_instruction:
            prompt_parts.append(edge_instruction)
        
        # 4. 特征保留指令（基于业务目标）
        if not understanding.get("allow_modification", False):
            prompt_parts.append("Preserve ALL original features exactly - ears, eyes, nose, fur pattern, expression.")
            prompt_parts.append("Do NOT modify the shape or remove any features.")
        
        # 5. 特殊注意事项
        special_notes = suggestions.get("special_notes", [])
        for note in special_notes:
            prompt_parts.append(note)
        
        # 6. 边缘质量要求（基于模板）
        prompt_parts.append("Create clean, smooth edges with natural fur/hair transition.")
        
        # 7. 背景设置
        prompt_parts.append("Output with transparent background or solid light pink (#fdc4ca) background.")
        
        return " ".join(prompt_parts)
    
    def _generate_decision_summary(self, ba: Dict, image_analysis: Dict, 
                                   model_rec: Dict, prompt: str) -> Dict:
        """生成智能决策摘要"""
        
        difficulty = image_analysis.get("extraction_difficulty", {})
        head = image_analysis.get("head", {})
        subject = image_analysis.get("subject", {})
        bg = image_analysis.get("background", {})
        
        summary = {
            "任务": f"从图片中抠出{ba['raw_config'].get('extraction_target', '主体')}",
            
            "图片分析结论": {
                "主体类型": subject.get("type", "未知"),
                "头部清晰度": head.get("clarity", "未知"),
                "头身边界": head.get("boundary_clarity") or head.get("boundary_with_body", "未知"),
                "背景复杂度": bg.get("complexity", "未知"),
                "抠图难度": difficulty.get("level", "未知"),
            },
            
            "智能决策": {
                "选择模型": model_rec.get("edit_model"),
                "选择理由": difficulty.get("reasons", []),
                "置信度": f"{difficulty.get('confidence', 0.5) * 100:.0f}%",
            },
            
            "提示词定制": {
                "是否定制": "是" if image_analysis.get("prompt_suggestions") else "否",
                "定制内容": list(image_analysis.get("prompt_suggestions", {}).keys()),
            },
            
            "执行建议": f"使用 {model_rec.get('edit_model')} 模型执行抠图" + (
                "，建议先试基础版，效果不好再升级 Pro" 
                if difficulty.get("level") == "medium" else ""
            )
        }
        
        return summary
    
    def _generate_business_driven_prompt(self) -> str:
        """基于业务目标生成 prompt"""
        ba = self.business_analysis
        understanding = ba["business_understanding"]
        strategy = ba["prompt_strategy"]
        extraction_target = ba["raw_config"]["extraction_target"]
        
        # 基础抠图指令
        if extraction_target == "head":
            prompt = "Remove the background and body, keep only the pet's head."
        else:
            prompt = "Remove the background, keep only the main subject."
        
        # 根据业务目标添加指令
        if not understanding.get("allow_modification", False):
            # 还原型：强调保持原貌
            prompt += " Preserve ALL original features exactly as they are."
            prompt += " Do NOT modify the shape or remove any features."
            prompt += " Keep ears, eyes, nose, fur pattern exactly as they are."
        
        # 边缘质量（这是允许的优化）
        prompt += " " + strategy.get("edge_instruction", "Create clean edges.")
        
        # 背景色
        prompt += " Background: solid light pink (#fdc4ca)."
        
        return prompt
    
    def _recommend_model_for_quality(self, budget: float, input_image: str = None, 
                                       image_analysis: Dict = None) -> Dict:
        """
        智能模型选择 - 结合三个维度：
        1. 输入图片特征（复杂度、毛发、背景）
        2. 模板需求（quality hints）
        3. 预算限制
        """
        
        # ==================== 模型能力矩阵 ====================
        MODEL_CAPABILITIES = {
            "nano-banana": {
                "cost": 0.02,
                "strengths": ["通用编辑", "快速", "成本低"],
                "weaknesses": ["复杂毛发边缘一般", "精细度中等"],
                "best_for": ["简单背景", "清晰主体", "快速预览"],
                "edge_quality": 6,  # 1-10
                "detail_preservation": 6,
                "fur_handling": 5
            },
            "nano-banana-pro": {
                "cost": 0.08,
                "strengths": ["高分辨率", "精细边缘", "复杂毛发处理好"],
                "weaknesses": ["成本较高", "速度较慢"],
                "best_for": ["宠物毛发", "高质量要求", "复杂边缘"],
                "edge_quality": 9,
                "detail_preservation": 9,
                "fur_handling": 9
            },
            "flux-2-pro": {
                "cost": 0.045,
                "strengths": ["角色一致性", "精确文字"],
                "weaknesses": ["通用编辑一般"],
                "best_for": ["需要文字", "角色设计"],
                "edge_quality": 7,
                "detail_preservation": 7,
                "fur_handling": 6
            }
        }
        
        EXTRACT_MODELS = {
            "birefnet": {
                "cost": 0.0014,
                "strengths": ["专业级边缘", "毛发处理优秀"],
                "edge_quality": 9
            }
        }
        
        # ==================== 分析模板需求 ====================
        template_requirements = self._analyze_template_requirements()
        
        # ==================== 使用已有的图片分析结果 ====================
        # 如果没有传入分析结果，则进行分析
        if image_analysis is None and input_image:
            image_analysis = self._analyze_input_image(input_image)
        
        # ==================== 智能选择逻辑 ====================
        recommendation = self._smart_model_selection(
            MODEL_CAPABILITIES, 
            template_requirements, 
            image_analysis, 
            budget
        )
        
        return recommendation
    
    def _analyze_template_requirements(self) -> Dict:
        """从模板配置中提取质量需求"""
        if not self.business_analysis:
            return {"quality_level": "medium", "special_needs": []}
        
        ba = self.business_analysis
        raw_config = ba.get("raw_config", {})
        subject_hint = raw_config.get("subject_hint", "")
        design_style = raw_config.get("design_style", "")
        subject_type = raw_config.get("subject_type", "")
        
        requirements = {
            "quality_level": "medium",
            "special_needs": [],
            "priority_scores": {
                "edge_quality": 5,
                "detail_preservation": 5,
                "fur_handling": 5
            }
        }
        
        # 解析 subject_hint 中的质量需求
        hint_lower = subject_hint.lower()
        
        # 边缘质量需求
        if any(kw in subject_hint for kw in ["毛躁", "边缘", "锯齿", "平滑", "圆润", "自然"]):
            requirements["special_needs"].append("high_edge_quality")
            requirements["priority_scores"]["edge_quality"] = 9
            requirements["quality_level"] = "high"
        
        # 宠物毛发处理
        if subject_type == "pet" or "宠物" in subject_hint:
            requirements["special_needs"].append("fur_handling")
            requirements["priority_scores"]["fur_handling"] = 8
        
        # 细节保留需求
        if any(kw in subject_hint for kw in ["完整", "保留", "细节", "清晰"]):
            requirements["special_needs"].append("detail_preservation")
            requirements["priority_scores"]["detail_preservation"] = 8
        
        # 设计风格影响
        if "清新" in design_style or "可爱" in design_style:
            # 这类风格对边缘要求高
            requirements["priority_scores"]["edge_quality"] = max(
                requirements["priority_scores"]["edge_quality"], 7
            )
        
        # 综合判断质量等级
        avg_score = sum(requirements["priority_scores"].values()) / 3
        if avg_score >= 7.5:
            requirements["quality_level"] = "high"
        elif avg_score >= 5:
            requirements["quality_level"] = "medium"
        else:
            requirements["quality_level"] = "low"
        
        return requirements
    
    def _analyze_input_image(self, input_image: str) -> Dict:
        """
        深度分析输入图片特征 - 这是智能决策的核心
        
        分析内容：
        1. 头部位置、大小、清晰度
        2. 头部与身体的边界是否清晰
        3. 背景复杂度
        4. 毛发边缘情况
        5. 整体图片质量
        
        基于分析结果决定：
        - 选择什么模型
        - 生成什么提示词
        - 需要什么后处理
        """
        analysis = {
            "status": "pending",
            # 头部分析
            "head": {
                "detected": False,
                "location": None,  # "center", "left", "right", "top", "bottom"
                "size_ratio": None,  # 头部占图片比例
                "clarity": None,  # "clear", "medium", "blurry"
                "boundary_clarity": None,  # 头部与身体边界清晰度 "sharp", "fuzzy", "unclear"
            },
            # 主体分析
            "subject": {
                "type": None,  # "cat", "dog", "person", "other"
                "description": None,
                "fur_type": None,  # "short", "long", "fluffy", "smooth"
                "color": None,
            },
            # 背景分析
            "background": {
                "complexity": None,  # "simple", "medium", "complex"
                "color": None,
                "contrast_with_subject": None,  # "high", "medium", "low"
            },
            # 质量分析
            "quality": {
                "resolution": None,  # "high", "medium", "low"
                "lighting": None,  # "good", "medium", "poor"
                "issues": [],  # ["blur", "noise", "overexposed", "underexposed"]
            },
            # 抠图难度评估
            "extraction_difficulty": {
                "level": "medium",  # "easy", "medium", "hard"
                "reasons": [],
                "recommended_model": "nano-banana",
                "confidence": 0.5
            },
            # 生成的定制化提示词建议
            "prompt_suggestions": {
                "head_description": "",
                "location_hint": "",
                "edge_instruction": "",
                "special_notes": []
            }
        }
        
        # 调用 visual-analyzer 获取详细分析
        try:
            # 添加项目根目录到 path
            import sys
            if PROJECT_ROOT not in sys.path:
                sys.path.insert(0, PROJECT_ROOT)
            
            # 使用更详细的分析 prompt
            from lib.api.image_understanding import IsaacClient
            
            client = IsaacClient()
            
            # 专门针对"抠头"任务的分析 prompt
            extraction_analysis_prompt = """Analyze this image for pet head extraction task. Provide detailed JSON:
{
  "head": {
    "detected": true/false,
    "location": "center/left/right/top/bottom",
    "position_percent": {"x": 0-100, "y": 0-100},
    "size_percent": 0-100,
    "clarity": "clear/medium/blurry",
    "boundary_with_body": "sharp/fuzzy/unclear - how clear is the line between head and body/neck"
  },
  "subject": {
    "type": "cat/dog/other",
    "breed_guess": "if recognizable",
    "fur_type": "short/long/fluffy/smooth",
    "fur_color": "description",
    "ear_shape": "pointed/round/folded"
  },
  "background": {
    "complexity": "simple/medium/complex",
    "main_color": "color name",
    "contrast_with_subject": "high/medium/low - easy to separate?"
  },
  "quality": {
    "resolution": "high/medium/low",
    "sharpness": "sharp/medium/blurry",
    "lighting": "good/medium/poor",
    "issues": ["list any: blur, noise, shadow, overexposed"]
  },
  "extraction_assessment": {
    "difficulty": "easy/medium/hard",
    "reasons": ["why easy or hard"],
    "problem_areas": ["ears", "whiskers", "fur edges", etc if any],
    "recommended_approach": "simple background removal / AI semantic extraction / manual refinement needed"
  }
}"""
            
            raw = client.analyze(input_image, extraction_analysis_prompt, max_new_tokens=512)
            
            # 解析结果
            parsed = self._parse_image_analysis(raw)
            if parsed:
                analysis.update(parsed)
                analysis["status"] = "success"
                analysis["raw"] = raw
                
                # 基于分析结果评估抠图难度和推荐模型
                self._evaluate_extraction_difficulty(analysis)
                
                # 生成定制化提示词建议
                self._generate_prompt_suggestions(analysis)
            else:
                analysis["status"] = "parse_failed"
                analysis["raw"] = raw
                
        except Exception as e:
            analysis["status"] = "error"
            analysis["error"] = str(e)
            # 分析失败时使用保守默认值
            analysis["extraction_difficulty"]["level"] = "medium"
            analysis["extraction_difficulty"]["recommended_model"] = "nano-banana"
        
        return analysis
    
    def _parse_image_analysis(self, raw: str) -> Optional[Dict]:
        """解析 Isaac 返回的图片分析结果"""
        import re
        
        try:
            # 尝试提取 JSON
            m = re.search(r'\{[\s\S]*\}', raw)
            if m:
                return json.loads(m.group())
        except json.JSONDecodeError:
            pass
        
        # 如果 JSON 解析失败，尝试从文本提取关键信息
        result = {}
        raw_lower = raw.lower()
        
        # 提取头部信息
        result["head"] = {
            "detected": any(kw in raw_lower for kw in ["head", "face", "头"]),
            "clarity": "clear" if "clear" in raw_lower or "sharp" in raw_lower else "medium",
            "boundary_clarity": "sharp" if any(kw in raw_lower for kw in ["sharp boundary", "clear separation"]) else "fuzzy"
        }
        
        # 提取主体类型
        if "cat" in raw_lower or "猫" in raw:
            result["subject"] = {"type": "cat"}
        elif "dog" in raw_lower or "狗" in raw:
            result["subject"] = {"type": "dog"}
        
        # 提取背景复杂度
        if any(kw in raw_lower for kw in ["simple background", "plain", "solid"]):
            result["background"] = {"complexity": "simple", "contrast_with_subject": "high"}
        elif any(kw in raw_lower for kw in ["complex", "busy", "cluttered"]):
            result["background"] = {"complexity": "complex", "contrast_with_subject": "low"}
        else:
            result["background"] = {"complexity": "medium", "contrast_with_subject": "medium"}
        
        # 提取难度评估
        if any(kw in raw_lower for kw in ["easy", "simple", "straightforward"]):
            result["extraction_assessment"] = {"difficulty": "easy"}
        elif any(kw in raw_lower for kw in ["hard", "difficult", "challenging", "complex fur"]):
            result["extraction_assessment"] = {"difficulty": "hard"}
        else:
            result["extraction_assessment"] = {"difficulty": "medium"}
        
        return result if result else None
    
    def _evaluate_extraction_difficulty(self, analysis: Dict) -> None:
        """基于图片分析评估抠图难度并推荐模型"""
        
        difficulty_score = 50  # 基础分 50 (中等)
        reasons = []
        
        # 头部边界清晰度
        head = analysis.get("head", {})
        boundary = head.get("boundary_clarity") or head.get("boundary_with_body")
        if boundary == "sharp":
            difficulty_score -= 15
            reasons.append("头部与身体边界清晰，容易分离")
        elif boundary == "unclear" or boundary == "fuzzy":
            difficulty_score += 20
            reasons.append("头部与身体边界模糊，需要 AI 语义理解")
        
        # 头部清晰度
        if head.get("clarity") == "clear":
            difficulty_score -= 10
            reasons.append("头部清晰")
        elif head.get("clarity") == "blurry":
            difficulty_score += 15
            reasons.append("头部模糊，边缘难以判断")
        
        # 背景复杂度
        bg = analysis.get("background", {})
        if bg.get("complexity") == "simple":
            difficulty_score -= 15
            reasons.append("背景简单，对比度高")
        elif bg.get("complexity") == "complex":
            difficulty_score += 20
            reasons.append("背景复杂，主体难以分离")
        
        # 对比度
        if bg.get("contrast_with_subject") == "high":
            difficulty_score -= 10
            reasons.append("主体与背景对比度高")
        elif bg.get("contrast_with_subject") == "low":
            difficulty_score += 15
            reasons.append("主体与背景颜色接近")
        
        # 毛发类型
        subject = analysis.get("subject", {})
        fur = subject.get("fur_type")
        if fur == "long" or fur == "fluffy":
            difficulty_score += 20
            reasons.append("长毛/蓬松毛发，边缘处理困难")
        elif fur == "smooth" or fur == "short":
            difficulty_score -= 5
            reasons.append("短毛/光滑，边缘相对清晰")
        
        # 质量问题
        quality = analysis.get("quality", {})
        issues = quality.get("issues", [])
        if issues:
            for issue in issues:
                if "blur" in str(issue).lower():
                    difficulty_score += 10
                    reasons.append("图片模糊")
                if "noise" in str(issue).lower():
                    difficulty_score += 5
                    reasons.append("图片噪点")
        
        # 直接使用 extraction_assessment 的结果（如果有）
        ext_assess = analysis.get("extraction_assessment", {})
        if ext_assess.get("difficulty") == "easy":
            difficulty_score = min(difficulty_score, 35)
        elif ext_assess.get("difficulty") == "hard":
            difficulty_score = max(difficulty_score, 70)
        
        # 添加 extraction_assessment 中的原因
        if ext_assess.get("reasons"):
            reasons.extend(ext_assess.get("reasons", []))
        
        # 确定难度等级和推荐模型
        if difficulty_score < 40:
            level = "easy"
            recommended_model = "nano-banana"
            confidence = 0.85
        elif difficulty_score < 65:
            level = "medium"
            recommended_model = "nano-banana"  # 中等难度先试基础模型
            confidence = 0.65
        else:
            level = "hard"
            recommended_model = "nano-banana-pro"  # 高难度用 Pro
            confidence = 0.80
        
        # 更新分析结果
        analysis["extraction_difficulty"] = {
            "level": level,
            "score": difficulty_score,
            "reasons": reasons,
            "recommended_model": recommended_model,
            "confidence": confidence
        }
    
    def _generate_prompt_suggestions(self, analysis: Dict) -> None:
        """基于图片分析生成定制化提示词"""
        
        suggestions = {
            "head_description": "",
            "location_hint": "",
            "edge_instruction": "",
            "special_notes": []
        }
        
        # 头部描述
        head = analysis.get("head", {})
        subject = analysis.get("subject", {})
        
        subject_type = subject.get("type", "pet")
        fur_color = subject.get("fur_color", "")
        fur_type = subject.get("fur_type", "")
        ear_shape = subject.get("ear_shape", "")
        
        # 构建头部描述
        desc_parts = []
        if subject_type:
            desc_parts.append(f"the {subject_type}'s")
        if fur_color:
            desc_parts.append(fur_color)
        desc_parts.append("head")
        if ear_shape:
            desc_parts.append(f"with {ear_shape} ears")
        
        suggestions["head_description"] = " ".join(desc_parts)
        
        # 位置提示
        location = head.get("location") or head.get("position_percent")
        if isinstance(location, dict):
            x, y = location.get("x", 50), location.get("y", 50)
            if x < 40:
                suggestions["location_hint"] = "The head is on the left side of the image."
            elif x > 60:
                suggestions["location_hint"] = "The head is on the right side of the image."
            else:
                suggestions["location_hint"] = "The head is centered in the image."
        elif location:
            suggestions["location_hint"] = f"The head is located at the {location} of the image."
        
        # 边缘处理指令
        boundary = head.get("boundary_clarity") or head.get("boundary_with_body")
        if boundary == "sharp":
            suggestions["edge_instruction"] = "The head-body boundary is clear, cut precisely along the natural edge."
        elif boundary == "fuzzy":
            suggestions["edge_instruction"] = "The head-body boundary is fuzzy, use AI understanding to find the natural separation point below the chin."
        else:
            suggestions["edge_instruction"] = "Find the natural separation between head and body, typically at the chin/neck line."
        
        # 特殊注意事项
        if fur_type == "long" or fur_type == "fluffy":
            suggestions["special_notes"].append("Handle fluffy fur edges carefully, preserve natural fur texture.")
        
        if ear_shape == "pointed":
            suggestions["special_notes"].append("Preserve pointed ear shapes exactly, do not round them.")
        elif ear_shape == "folded":
            suggestions["special_notes"].append("Keep the folded ear characteristic intact.")
        
        bg = analysis.get("background", {})
        if bg.get("contrast_with_subject") == "low":
            suggestions["special_notes"].append("Background color is similar to subject, use semantic understanding to separate.")
        
        quality = analysis.get("quality", {})
        if quality.get("sharpness") == "blurry":
            suggestions["special_notes"].append("Image is slightly blurry, maintain soft edges naturally.")
        
        analysis["prompt_suggestions"] = suggestions
    
    def _smart_model_selection(self, models: Dict, template_req: Dict, 
                               image_analysis: Dict, budget: float) -> Dict:
        """
        智能模型选择 - 核心是基于图片分析结果
        
        决策逻辑：
        1. 图片分析结果中的 extraction_difficulty 是最重要的参考
        2. 简单图片（清晰、边界清晰、背景简单）→ 基础模型
        3. 复杂图片（模糊、边界不清、背景复杂）→ Pro 模型
        4. 模板需求作为辅助参考
        """
        
        # ========== 核心：基于图片分析的难度判断 ==========
        if image_analysis:
            difficulty = image_analysis.get("extraction_difficulty", {})
            difficulty_level = difficulty.get("level", "medium")
            recommended_from_analysis = difficulty.get("recommended_model", "nano-banana")
            difficulty_reasons = difficulty.get("reasons", [])
            confidence = difficulty.get("confidence", 0.5)
        else:
            difficulty_level = "medium"
            recommended_from_analysis = "nano-banana"
            difficulty_reasons = ["未分析图片，使用默认模型"]
            confidence = 0.3
        
        # 模板需求作为辅助
        template_quality = template_req.get("quality_level", "medium")
        special_needs = template_req.get("special_needs", [])
        
        # ========== 决策逻辑 ==========
        # 图片分析优先，模板需求辅助
        
        if difficulty_level == "easy":
            # 简单图片：用基础模型，省钱
            best_model = "nano-banana"
            reason = "图片分析：" + "；".join(difficulty_reasons[:2]) + " → 基础模型足够"
            
        elif difficulty_level == "hard":
            # 困难图片：必须用 Pro
            if models.get("nano-banana-pro", {}).get("cost", 999) <= budget:
                best_model = "nano-banana-pro"
                reason = "图片分析：" + "；".join(difficulty_reasons[:2]) + " → 需要 Pro 模型"
            else:
                best_model = "nano-banana"
                reason = "图片需要 Pro 但超预算，使用基础模型（可能效果不佳）"
                
        else:  # medium
            # 中等难度：看模板要求和预算
            if template_quality == "high" and "high_edge_quality" in special_needs:
                # 模板要求高质量，升级到 Pro
                if models.get("nano-banana-pro", {}).get("cost", 999) <= budget:
                    best_model = "nano-banana-pro"
                    reason = "中等难度图片 + 模板要求高质量边缘 → 选择 Pro 确保质量"
                else:
                    best_model = "nano-banana"
                    reason = "中等难度，先试基础模型"
            else:
                # 标准情况：先试基础模型
                best_model = "nano-banana"
                reason = "中等难度，先试基础模型，不满意再升级"
        
        # 计算成本
        model_cost = models.get(best_model, {}).get("cost", 0.02)
        total_cost = model_cost + 0.0014  # + birefnet
        
        # 生成结果
        result = {
            "edit_model": best_model,
            "extract_model": "birefnet",
            "reason": reason,
            "estimated_cost": total_cost,
            "selection_basis": {
                "primary": "图片分析",
                "image_difficulty": difficulty_level,
                "image_analysis_reasons": difficulty_reasons,
                "analysis_confidence": f"{confidence * 100:.0f}%",
                "template_quality": template_quality,
                "template_special_needs": special_needs,
            },
            "budget": budget,
            "within_budget": total_cost <= budget
        }
        
        # 升级建议
        if best_model == "nano-banana":
            if difficulty_level == "medium" or difficulty_level == "hard":
                result["upgrade_suggestion"] = {
                    "model": "nano-banana-pro",
                    "when": "如果基础模型效果不好（边缘粗糙、毛发处理差）",
                    "cost_increase": 0.06,
                    "expected_improvement": ["更平滑边缘", "更好毛发处理", "2K 分辨率"]
                }
        
        return result
    
    def _generate_selection_reason(self, model: str, template_req: Dict, 
                                   image_analysis: Dict) -> str:
        """生成模型选择理由"""
        reasons = []
        
        quality_level = template_req.get("quality_level", "medium")
        special_needs = template_req.get("special_needs", [])
        
        if model == "nano-banana-pro":
            if "high_edge_quality" in special_needs:
                reasons.append("模板要求高质量边缘")
            if "fur_handling" in special_needs:
                reasons.append("需要处理宠物毛发")
            if image_analysis and image_analysis.get("has_fur"):
                reasons.append("检测到图片包含毛发")
            reasons.append("选择 Pro 版本以确保最佳质量")
        elif model == "nano-banana":
            reasons.append("标准质量需求")
            reasons.append("成本优化选择")
        elif model == "flux-2-pro":
            reasons.append("需要角色一致性或文字处理")
        
        return "；".join(reasons) if reasons else "默认选择"
    
    def step_extract(self, model: str, prompt_b64: str) -> Dict:
        """
        [已废弃] Extract: 执行抠图
        
        ⚠️ 此方法已废弃，推荐使用 --step pipeline-action --action-id <step_id>
        新方法会根据模板 pipeline.steps[].api 自动选择正确的抠图/编辑 API
        """
        print("⚠️ 警告: step_extract 已废弃，推荐使用 --step pipeline-action --action-id <step_id>")
        print(f"✂️ Extract: 执行抠图...")
        print(f"   模型: {model}")
        print(f"   策略: 保持所有原始特征")
        
        # 找到输入图片
        input_files = list(Path(f"{self.session_dir}/input").glob("*.png")) + \
                     list(Path(f"{self.session_dir}/input").glob("*.jpg"))
        if not input_files:
            return {"step": "extract", "status": "error", "error": "未找到输入图片"}
        
        input_image = str(input_files[0])
        
        # Allow prompt to be loaded from state.json (generated by analyze)
        if not prompt_b64:
            state = self._load_state()
            prompt_b64 = (state.get("generated_prompt") or {}).get("b64", "")
        if not prompt_b64:
            return {
                "step": "extract",
                "status": "error",
                "error": "未提供 prompt_b64，且 state.json 中不存在 generated_prompt.b64（建议先执行 --step analyze）",
            }

        # 执行图像编辑
        edit_result = self._run_image_edit(input_image, prompt_b64, model)
        if not edit_result['success']:
            return {"step": "extract", "status": "error", "error": edit_result['error']}
        
        # 执行 BiRefNet 抠图
        extract_result = self._run_extraction(edit_result['output'])
        if not extract_result['success']:
            return {"step": "extract", "status": "error", "error": extract_result['error']}
        
        # 加载业务分析
        ba = self._load_business_analysis()
        
        # 加载检查点配置
        checkpoint_config = self._load_checkpoint_config("after_extraction")
        
        result = {
            "step": "extract",
            "status": "success",
            "edit_output": edit_result['output'],
            "extract_output": extract_result['output'],
            "model_used": model,
            
            # 基于业务目标的判断标准
            "quality_checklist": {
                "business_goal": ba["business_understanding"]["core_value"] if ba else "还原原貌",
                "check_items": [
                    "特征完整性: 耳朵、眼睛、鼻子、毛色都保留了吗？",
                    "边缘质量: 边缘是否干净自然？",
                    "背景残留: 是否有背景残留？",
                    "像原图吗: 用户能认出是自己的宠物吗？"
                ],
                "NOT_quality_issues": [
                    "❌ '耳朵太尖' 不是问题 - 这是宠物原本的样子",
                    "❌ '形状不够圆' 不是问题 - 宠物本来就不是圆的",
                    "❌ '毛发太乱' 不是问题 - 这是宠物的特征"
                ]
            },
            
            # ===== 强制检查点（模板定义）=====
            "checkpoint": {
                "name": "after_extraction",
                "required": checkpoint_config.get("enabled"),
                "description": checkpoint_config.get("description"),
                
                # 必须检查项（模板定义）
                "must_check": checkpoint_config.get("must_check"),
                
                # 必须回退条件
                "must_rollback_if": checkpoint_config.get("must_rollback_if"),
                
                # 禁止的结论
                "forbidden_conclusions": checkpoint_config.get("forbidden_conclusions"),
                
                # Agent 必须输出的判断格式
                "required_output_format": checkpoint_config.get("required_output_format")
            },
            
            # 编辑决策检查点
            "edit_decision_checkpoint": {
                "warning": "⚠️ 如需编辑图片，必须先执行四步决策流程！",
                "four_step_flow": [
                    "Step 1: 读取模板 → 了解业务目标",
                    "Step 2: 理解核心价值 → 什么不能动",
                    "Step 3: 结合用户需求 → 具体要改什么",
                    "Step 4: 生成安全 Prompt → 精确描述 + 禁止项"
                ],
                "must_output": "【编辑决策】\nStep 1 - 业务目标：xxx\nStep 2 - 核心价值：xxx\nStep 3 - 用户需求：xxx\nStep 4 - Prompt：xxx"
            },
            
            # Agent 决策：不要硬编码步骤顺序
            "agent_decision_required": True
        }
        
        return result
    
    def step_compose(self, scale: float = 0.62, anchor: str = "0.5,0.5",
                    rotation: float = None, input_image: str = None) -> Dict:
        """
        Compose: 图层合成
        
        Args:
            scale: 缩放比例
            anchor: 锚点位置 "x,y"
            rotation: 旋转角度（度），正值顺时针。None 表示使用模板默认或自动检测
            input_image: 输入图片路径
        """
        print(f"🎨 Compose: 图层合成...")
        
        # 找到最新的主体图（优先 edit > head > extract）
        if not input_image:
            artifacts = self._list_artifacts()
            input_image = artifacts.get("latest_process") or artifacts.get("latest_extraction")
            if not input_image:
                extract_dir = Path(f"{self.session_dir}/process/extraction")
                extract_files = sorted(extract_dir.glob("head_*.png")) + sorted(extract_dir.glob("edit_*.png"))
                if not extract_files:
                    return {"step": "compose", "status": "error", "error": "未找到抠图/编辑结果"}
                input_image = str(extract_files[-1])
        
        # 找到背景
        bg_path = f"{PROJECT_ROOT}/templates/{self.template_id}/backgrounds"
        bg_files = list(Path(bg_path).glob("*.png"))
        if not bg_files:
            return {"step": "compose", "status": "error", "error": "未找到背景"}
        background = str(bg_files[0])
        
        # 获取模板定义的旋转角度
        template_rotation = self._get_template_rotation()
        
        # 确定最终使用的旋转角度
        final_rotation = rotation if rotation is not None else (template_rotation or 0.0)
        
        # 确定 layout mode（用于加载模板 config，使 frame/decorations 生效）
        layout_mode = (
            self.state.state.get("variant")
            or (self.template_config or {}).get("variants", {}).get("default")
            or "single"
        )

        output_dir = f"{self.session_dir}/process/composition"
        cmd = [
            "python", ".cursor/skills/layer-composition/scripts/compose.py",
            "--template", self.template_id,
            "--mode", layout_mode,
            "--subjects", input_image,
            "--background", background,
            "--scales", str(scale),
            "--anchors", anchor,
            "--output-dir", output_dir
        ]
        
        # 如果有旋转角度，添加到命令中
        if final_rotation and final_rotation != 0:
            cmd.extend(["--rotations", str(final_rotation)])
        
        try:
            proc = self._run_subprocess(cmd, timeout=30)
            if proc.returncode != 0:
                return {"step": "compose", "status": "error", "error": proc.stderr}
            
            compose_files = sorted(Path(output_dir).glob("compose_*.png"))
            if not compose_files:
                return {"step": "compose", "status": "error", "error": "合成失败"}
            
            output_path = str(compose_files[-1])
            anchor_list = [float(x) for x in anchor.split(",")]
            
            # 使用 StateManager 更新状态
            self.state.update_current_file("composition", output_path)
            self.state.update_subject(0, source_file=input_image, scale=scale, anchor=anchor_list, rotation=final_rotation)
            
            # 兼容旧代码
            self._update_layers_state(
                subject_file=input_image,
                scale=scale,
                anchor=anchor_list,
                output_file=output_path
            )
            
            # 总是加载 checkpoint_config（修复：变量未定义 bug）
            checkpoint_config = self._load_checkpoint_config("after_composition")
            
            # 使用 CheckpointManager 构建检查点（如果可用）
            if self.checkpoint:
                checkpoint_response = self.checkpoint.build_response("after_composition", output_path)
            else:
                checkpoint_response = None
            
            reference_image = self._get_reference_image_path()
            placement_guide = self._get_reference_placement_guide()
            
            return {
                "step": "compose",
                "status": "success",
                "output": output_path,
                "placement": {
                    "scale": scale, 
                    "anchor": anchor_list,
                    "rotation": final_rotation,
                    "rotation_source": "user" if rotation is not None else ("template" if template_rotation else "none")
                },
                
                # ===== 强制检查点（模板定义）=====
                "checkpoint": {
                    "name": "after_composition",
                    "required": checkpoint_config.get("enabled"),
                    "description": checkpoint_config.get("description"),
                    
                    # 参考图（Agent 必须读取对比）
                    "reference_image": reference_image,
                    
                    # 定量标准（从模板读取）
                    "quantitative_check": {
                        "target_center": placement_guide.get("target_center") if placement_guide else None,
                        "target_area_ratio": placement_guide.get("target_area_ratio") if placement_guide else None,
                        "tolerance": checkpoint_config.get("tolerance") or (placement_guide.get("tolerance") if placement_guide else None)
                    },
                    
                    # 必须检查项（模板定义）
                    "must_check": checkpoint_config.get("must_check"),
                    
                    # 必须回退条件（触发任一即回退）
                    "must_rollback_if": checkpoint_config.get("must_rollback_if"),
                    
                    # 禁止的结论（不允许用这些词敷衍）
                    "forbidden_conclusions": checkpoint_config.get("forbidden_conclusions"),
                    
                    # Agent 必须输出的判断格式
                    "required_output_format": checkpoint_config.get("required_output_format")
                },
                
                "agent_decision_required": True
            }
        except Exception as e:
            return {"step": "compose", "status": "error", "error": str(e)}
    
    def _get_template_rotation(self) -> Optional[float]:
        """获取模板定义的旋转角度"""
        if not self.template_config:
            return None
        
        # 从 variant 或 layout 中获取旋转配置
        layout = self.template_config.get("layout", {})
        subjects = layout.get("subjects", [])
        if subjects:
            rotation = subjects[0].get("rotation", None)
            if rotation is not None:
                # 兼容 rotation 为 dict 格式 {"default": 0, "range": null}
                if isinstance(rotation, dict):
                    rotation = rotation.get("default", 0)
                return float(rotation)
        
        # 也检查 reference_subjects_info
        ref_info = self.template_config.get("reference_subjects_info", [])
        if ref_info:
            rotation = ref_info[0].get("rotation", None)
            if rotation is not None:
                if isinstance(rotation, dict):
                    rotation = rotation.get("default", 0)
                return float(rotation)
        
        return None
    
    def _get_rotation_correction_hint(self, visual_rotation_check: Dict = None) -> Optional[Dict]:
        """
        根据视觉中心/旋转检查结果，生成旋转校正提示
        
        Args:
            visual_rotation_check: 视觉中心和旋转检查结果
            
        Returns:
            旋转校正提示，如果不需要则返回 None
        """
        if not visual_rotation_check:
            return None
        
        # 检查是否需要旋转校正
        if not visual_rotation_check.get("rotation_correction_needed", False):
            return None
        
        tilt_detection = visual_rotation_check.get("tilt_detection", {})
        suggested_rotation = visual_rotation_check.get("suggested_rotation", 0)
        
        return {
            "needs_correction": True,
            "detected_tilt": tilt_detection.get("tilt_angle", 0),
            "suggested_rotation": suggested_rotation,
            "confidence": tilt_detection.get("confidence", "unknown"),
            "action_hint": f"建议使用 --rotation {suggested_rotation:.1f} 重新合成以校正倾斜",
            "command_example": f"python orchestrate.py --step compose --session-id {self.session_id} --rotation {suggested_rotation:.1f} --allow-out-of-pipeline"
        }
    
    def step_text(self, input_image: str = None) -> Dict:
        """
        Text: 文字渲染
        
        【唯一输入方式 - text_input.json 文件】
        Agent 必须使用 Write 工具创建 {session_dir}/text_input.json:
        {
            "content": "爱你崽崽"
        }
        然后调用: python orchestrate.py --step text --session-id xxx
        
        【强制规则】
        1. 文字内容只能通过 text_input.json 传入
        2. 所有样式配置从模板读取，禁止硬编码
        3. 禁止直接调用 path_text.py
        
        【为什么只用文件方式】
        PowerShell 编码问题无法可靠解决，文件方式 100% 避免乱码
        """
        print(f"📝 Text: 文字渲染...")
        
        # === 唯一方式：从 text_input.json 读取 ===
        text_input_file = Path(self.session_dir) / "text_input.json"
        
        if not text_input_file.exists():
            return {
                "step": "text",
                "status": "error",
                "error": "未找到 text_input.json 文件",
                "solution": "Agent 必须先创建文字输入文件",
                "required_file": str(text_input_file),
                "file_format": {
                    "content": "你的文字内容",
                    "layout": "可选，覆盖排版类型：circular | arc | wave | line"
                },
                "example": {
                    "content": "爱你崽崽",
                    "layout": "circular"
                }
            }
        
        try:
            with open(text_input_file, 'r', encoding='utf-8') as f:
                text_input = json.load(f)
            text_content = text_input.get("content", "")
            # 排版类型：用户可通过 layout 覆盖模板默认，支持 circular/arc/wave/line
            layout_override = text_input.get("layout") or text_input.get("pathType", "")
        except Exception as e:
            return {
                "step": "text",
                "status": "error",
                "error": f"读取 text_input.json 失败: {e}",
                "file": str(text_input_file)
            }
        
        if not text_content:
            return {
                "step": "text",
                "status": "error",
                "error": "text_input.json 中 content 字段为空",
                "file": str(text_input_file),
                "expected_format": {"content": "你的文字内容"}
            }
        
        print(f"   ✓ 文字内容: {text_content}")
        
        # 确定输入图片
        if not input_image:
            compose_files = sorted(Path(f"{self.session_dir}/process/composition").glob("compose_*.png"))
            if not compose_files:
                return {"step": "text", "status": "error", "error": "未找到合成结果"}
            input_image = str(compose_files[-1])
        
        output_path = f"{self.session_dir}/output/final.png"
        
        # === 从模板读取文字配置（不硬编码）===
        template_text_config = self._get_template_text_config()
        
        # 构建文字渲染配置（基于模板配置，layout_override 可覆盖任一模板）
        text_config = self._build_text_config(
            text_content=text_content,
            input_image=input_image,
            output_path=output_path,
            template_config=template_text_config,
            layout_override=layout_override
        )
        
        config_src = f"用户 layout={layout_override}" if layout_override else f"模板 '{self.template_id}'"
        print(f"   配置来源: {config_src}")
        print(f"   路径类型: {text_config.get('pathType')}")
        print(f"   字体大小: {text_config.get('fontSize')}")
        print(f"   字体: {text_config.get('fontFamily')}")
        
        # 保存配置文件
        config_path = f"{self.session_dir}/text_config.json"
        with open(config_path, 'w', encoding='utf-8') as f:
            json.dump(text_config, f, indent=2, ensure_ascii=False)
        
        # 调用 text-layout skill（使用统一的 subprocess 方法）
        cmd = ["python", ".cursor/skills/text-layout/scripts/path_text.py",
               "--config", config_path]
        
        try:
            proc = self._run_subprocess(cmd, timeout=30)
            if proc.returncode != 0:
                return {"step": "text", "status": "error", "error": proc.stderr}
            
            # 使用 StateManager 更新状态
            self.state.update_current_file("text", output_path)
            self.state.update_current_file("final", output_path)
            self.state.update_text_layer(0, content=text_content)
            
            # 兼容旧代码
            self._update_layers_state(
                text_content=text_content,
                output_file=output_path
            )
            
            # 兼容旧方式
            checkpoint_config = self._load_checkpoint_config("after_text")
            reference_image = self._get_reference_image_path()
            
            # ===== 视觉中心和旋转检查（v4.2 新增）=====
            # 使用 CheckpointManager 构建最终检查点（包含倾斜检测）
            visual_rotation_check = None
            if self.checkpoint:
                try:
                    # 构建包含视觉中心和旋转检查的最终检查点
                    visual_rotation_check = self.checkpoint.build_final_checkpoint(
                        output_file=output_path,
                        template_config=self.template_config,
                        include_tilt_check=True
                    )
                except Exception as e:
                    print(f"⚠️ 视觉中心/旋转检查跳过: {e}")
                    visual_rotation_check = None
            
            # 合并必须检查项
            base_must_check = checkpoint_config.get("must_check", []) or []
            extended_must_check = base_must_check + [
                "视觉中心检查：主体头部是否接近画面中心",
                "旋转检查：主体是否端正（除非模板定义了旋转角度）"
            ]
            
            # 合并回退条件
            base_rollback_if = checkpoint_config.get("must_rollback_if", []) or []
            extended_rollback_if = base_rollback_if + [
                "主体明显歪斜（倾斜角度>10°）且模板未定义旋转"
            ]
            
            return {
                "step": "text",
                "status": "success",
                "output": output_path,
                "text_rendered": text_content,
                "config_used": {
                    "pathType": text_config.get("pathType"),
                    "fontSize": text_config.get("fontSize"),
                    "fontFamily": text_config.get("fontFamily"),
                    "color": text_config.get("color"),
                    "radius": text_config.get("radius"),
                    "source": "template"
                },
                
                # ===== 最终检查点（模板定义 + 视觉中心/旋转检查）=====
                "checkpoint": {
                    "name": "after_text",
                    "required": checkpoint_config.get("enabled"),
                    "is_final": True,
                    "description": checkpoint_config.get("description") or "最终检查点：文字、视觉中心、旋转",
                    
                    # 参考图（Agent 必须读取对比）
                    "reference_image": reference_image,
                    
                    # 必须检查项（模板定义 + 新增）
                    "must_check": extended_must_check,
                    
                    # 必须回退条件（模板定义 + 新增）
                    "must_rollback_if": extended_rollback_if,
                    
                    # 禁止的结论
                    "forbidden_conclusions": checkpoint_config.get("forbidden_conclusions"),
                    
                    # Agent 必须输出的判断格式
                    "required_output_format": checkpoint_config.get("required_output_format"),
                    
                    # ===== 视觉中心和旋转检查结果（v4.2 新增）=====
                    "visual_rotation_check": visual_rotation_check
                },
                
                "agent_decision_required": True,
                
                # 如果检测到需要旋转校正，提示 Agent
                "rotation_correction_hint": self._get_rotation_correction_hint(visual_rotation_check)
            }
        except Exception as e:
            return {"step": "text", "status": "error", "error": str(e)}
    
    def _get_template_text_config(self) -> Dict:
        """
        从模板读取文字配置
        
        【不硬编码原则】
        - 所有文字配置从模板 config.json 的 text.headers[] 读取
        - 如果模板没有文字配置，返回空字典（让 Agent 决定）
        """
        if not self.template_config:
            return {}
        
        text_section = self.template_config.get("text", {})
        headers = text_section.get("headers", [])
        
        if not headers:
            return {}
        
        # 默认使用第一个 header 配置
        header = headers[0]
        
        return {
            "type": header.get("type", "circular_path"),
            "text": header.get("text", {}),
            "style": header.get("style", {}),
            "path": header.get("path", {}),
            "position": header.get("position", {}),
            "transform": header.get("transform", {})
        }
    
    def _build_text_config(self, text_content: str, input_image: str, 
                          output_path: str, template_config: Dict,
                          layout_override: str = "") -> Dict:
        """
        基于模板配置构建文字渲染配置
        
        【强制规则 - 禁止绕过】
        1. 此方法只能由 step_text() 调用
        2. 配置参数优先从 text_input.layout 用户覆盖，其次从模板读取
        3. text_content 来自 text_input.json
        4. 禁止 Agent 自己创建 text_config.json 文件（由本方法生成）
        
        【layout 覆盖 - 适用于任一模板】
        text_input.json 可传入 "layout": "circular" | "arc" | "wave" | "line"
        覆盖模板的排版类型，使圆形/弧形/波浪/直线文字可应用于任何模板。
        
        配置来源优先级：
        1. layout_override（用户 text_input.layout）
        2. 模板 text.headers[0]
        3. 默认值
        
        【尺寸自适应】
        - 使用百分比（radius_percent）而非像素值
        - path_text.py 根据实际图片尺寸计算
        """
        # 从模板读取各部分配置
        text_cfg = template_config.get("text", {})
        style_cfg = template_config.get("style", {})
        path_cfg = template_config.get("path", {})
        position_cfg = template_config.get("position", {})
        
        # 字体名到文件路径的映射
        font_mapping = {
            "Aa HuanLe Bao": "templates/fonts/AaHuanLeBao-2.ttf",
            "AaHuanLeBao": "templates/fonts/AaHuanLeBao-2.ttf",
            "Microsoft YaHei": "templates/fonts/msyh.ttc",
            "SimHei": "templates/fonts/simhei.ttf",
            "Happy": "templates/fonts/happy.ttf"
        }
        
        # 获取字体（支持字体名或直接路径）
        font_name = style_cfg.get("font", "")
        if font_name in font_mapping:
            font_family = font_mapping[font_name]
        elif font_name and os.path.exists(f"templates/fonts/{font_name}"):
            font_family = f"templates/fonts/{font_name}"
        elif font_name and os.path.exists(font_name):
            font_family = font_name
        else:
            # 默认字体
            font_family = "templates/fonts/AaHuanLeBao-2.ttf"
        
        # 获取模板画布尺寸
        canvas = self.template_config.get("canvas", {})
        template_canvas_width = canvas.get("width", 1024)
        template_canvas_height = canvas.get("height", 1024)
        
        # 计算字体大小缩放比例
        # 如果实际图片比模板大，需要相应放大字体
        try:
            from PIL import Image
            with Image.open(input_image) as img:
                actual_width, actual_height = img.size
            scale_factor = min(actual_width, actual_height) / min(template_canvas_width, template_canvas_height)
        except:
            scale_factor = 1.0
        
        # 获取模板字体大小并按比例缩放
        template_font_size = style_cfg.get("font_size", 62)
        scaled_font_size = int(template_font_size * scale_factor)
        
        # 构建配置（全部从模板读取，不硬编码）
        # 【重要】使用 radius（百分比）而不是 radiusInPixels（像素）
        # 这样 path_text.py 会根据实际图片尺寸计算正确的半径
        config = {
            # 基础信息
            "text": text_content,
            "inputImage": input_image.replace("\\", "/"),
            "outputPath": output_path.replace("\\", "/"),
            
            # 路径配置（从模板 path 读取）
            # 【关键】只用 radius_percent，不用 radiusInPixels
            "pathType": path_cfg.get("type", "circular"),
            "radius": path_cfg.get("radius_percent", 80),  # 使用百分比
            # 不传 radiusInPixels，让 path_text.py 根据实际图片计算
            "direction": path_cfg.get("direction", "clockwise"),
            "groupCount": path_cfg.get("group_count"),
            "groupSpacing": path_cfg.get("group_spacing", 15),
            "charSpacing": path_cfg.get("char_spacing", 4),
            "startAngle": path_cfg.get("start_angle", 0),
            "autoAdjust": path_cfg.get("auto_adjust", True),
            
            # 文字配置（从模板 text 读取）
            "repeat": text_cfg.get("repeat", True),
            "separator": text_cfg.get("separator", ""),
            
            # 样式配置（从模板 style 读取，字体大小按比例缩放）
            "fontSize": scaled_font_size,
            "fontFamily": font_family,
            "color": style_cfg.get("color", "#fdc4ca"),
            "strokeColor": style_cfg.get("stroke_color", ""),
            "strokeWidth": style_cfg.get("stroke_width", 0)
            
            # 【关键】不传 centerX/centerY，让 path_text.py 自动使用图片中心
            # 这样无论图片多大，文字都会正确居中
        }
        
        # 清理空字符串和 None 值
        config = {k: v for k, v in config.items() if v is not None and v != ""}
        
        print(f"   图片尺寸: {actual_width}x{actual_height}, 缩放比例: {scale_factor:.2f}")
        print(f"   模板字体: {template_font_size}, 缩放后: {scaled_font_size}")
        
        return config
    
    # ==================== 辅助方法 ====================
    
    def get_edit_context(self) -> Dict:
        """
        获取编辑上下文
        
        用于编辑任务开始时，Agent 读取完整的上下文信息，包括：
        - 历史记录（最近的版本和操作）
        - 当前图层信息（scale、anchor 等参数）
        - 关键文件列表
        
        返回格式供 Agent 做决策使用
        """
        state = self._load_state()
        
        # 读取历史记录
        history = []
        versions_file = f"{self.session_dir}/history/versions.jsonl"
        if os.path.exists(versions_file):
            with open(versions_file, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        try:
                            history.append(json.loads(line))
                        except:
                            pass
        
        # 获取文件列表
        files = {
            "extraction": [],
            "composition": [],
            "edit": [],
            "output": []
        }
        
        extract_dir = Path(f"{self.session_dir}/process/extraction")
        if extract_dir.exists():
            files["extraction"] = sorted([f.name for f in extract_dir.glob("*.png")])
        
        compose_dir = Path(f"{self.session_dir}/process/composition")
        if compose_dir.exists():
            files["composition"] = sorted([f.name for f in compose_dir.glob("*.png")])
        
        edit_dir = Path(f"{self.session_dir}/process/edit")
        if edit_dir.exists():
            files["edit"] = sorted([f.name for f in edit_dir.glob("*.png")])
        
        output_dir = Path(f"{self.session_dir}/output")
        if output_dir.exists():
            files["output"] = sorted([f.name for f in output_dir.glob("*.png")])
        
        return {
            "session_id": self.session_id,
            "template": self.template_id,
            "current_version": state.get("current_version"),
            "current_output": state.get("current_output"),
            "layers": state.get("layers", {
                "subjects": [],
                "text_layers": [],
                "background": None
            }),
            "history": history[-5:] if history else [],  # 最近5条
            "files": files,
            "tips": [
                "判断修改意图：图片编辑 vs 参数修改",
                "图片编辑（换颜色/加装饰）→ nano-banana-pro API",
                "参数修改（大小/位置/文字）→ compose/text 步骤",
                "编辑后如果位置/大小变化，需要重新计算 scale/anchor"
            ],
            
            # ⚠️ 编辑决策检查点（强制 Agent 介入）
            "edit_decision_checkpoint": {
                "warning": "⚠️ 调用编辑 API 前，必须执行四步决策流程！禁止跳过！",
                "four_step_flow": {
                    "step_1": "先读模板 → 了解业务目标（这个产品是什么）",
                    "step_2": "理解核心价值 → 什么是不能动的",
                    "step_3": "结合用户需求 → 用户具体要改什么",
                    "step_4": "综合判断 → 在保护核心价值的前提下生成 Prompt"
                },
                "must_output_format": (
                    "【编辑决策 - 四步流程】\n"
                    "Step 1 - 业务目标：{从模板读取}\n"
                    "Step 2 - 核心价值：{什么不能动}\n"
                    "Step 3 - 用户需求：{具体要改什么}\n"
                    "Step 4 - Prompt：{包含禁止项}\n"
                    "→ 执行编辑 API"
                ),
                "forbidden": [
                    "❌ 不读模板直接生成 prompt",
                    "❌ 不思考核心价值直接编辑",
                    "❌ 笼统理解需求（让它更好看）",
                    "❌ prompt 不包含禁止项"
                ]
            }
        }
    
    def _load_business_analysis(self) -> Optional[Dict]:
        """从会话状态加载业务分析"""
        state_file = f"{self.session_dir}/state.json"
        if os.path.exists(state_file):
            with open(state_file, 'r', encoding='utf-8') as f:
                state = json.load(f)
                return state.get('business_analysis')
        return None
    
    def _load_state(self) -> Dict:
        """加载完整会话状态"""
        state_file = f"{self.session_dir}/state.json"
        if os.path.exists(state_file):
            with open(state_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}
    
    def _load_checkpoint_config(self, checkpoint_name: str) -> Dict:
        """
        从模板 references.json 加载检查点配置
        
        参数:
            checkpoint_name: 检查点名称，如 'after_extraction', 'after_composition', 'after_text'
        
        返回:
            检查点配置字典，包含 must_check, must_rollback_if, tolerance 等
        """
        # 1) Prefer checkpoint defined in template pipeline/workflow
        if self.template_config:
            pipeline_steps = (self.template_config.get("pipeline") or {}).get("steps", [])
            for step in pipeline_steps:
                cp = step.get("checkpoint")
                if cp and cp.get("name") == checkpoint_name:
                    return cp

            workflow = (self.template_config.get("_agent_summary") or {}).get("workflow", {})
            for _, step in workflow.items():
                cp = (step or {}).get("checkpoint")
                if cp and cp.get("name") == checkpoint_name:
                    return cp

        # 2) Fallback to references.json (legacy)
        refs_path = f"{PROJECT_ROOT}/templates/{self.template_id}/references/references.json"
        if not os.path.exists(refs_path):
            return {"enabled": False, "reason": "references.json not found"}

        try:
            with open(refs_path, 'r', encoding='utf-8') as f:
                refs = json.load(f)

            checkpoint_config = refs.get("checkpoint_config", {})
            config = checkpoint_config.get(checkpoint_name, {})

            if not config:
                return {"enabled": False, "reason": f"checkpoint '{checkpoint_name}' not defined"}

            return config
        except Exception as e:
            print(f"Warning: Failed to load checkpoint config: {e}")
            return {"enabled": False, "reason": str(e)}
    
    def _get_reference_image_path(self) -> Optional[str]:
        """
        获取参考图路径
        
        从模板的 references.json 中读取参考图文件名，返回完整路径
        """
        refs_path = f"{PROJECT_ROOT}/templates/{self.template_id}/references/references.json"
        if not os.path.exists(refs_path):
            return None
        
        try:
            with open(refs_path, 'r', encoding='utf-8') as f:
                refs = json.load(f)
            
            items = refs.get("items", [])
            if items:
                ref_file = items[0].get("file", "single_example.png")
                return f"{PROJECT_ROOT}/templates/{self.template_id}/references/{ref_file}"
        except:
            pass
        
        return None
    
    def _get_reference_placement_guide(self) -> Optional[Dict]:
        """
        获取参考图的放置指南
        
        返回参考图中主体的定量信息：位置、大小、容差
        """
        refs_path = f"{PROJECT_ROOT}/templates/{self.template_id}/references/references.json"
        if not os.path.exists(refs_path):
            return None
        
        try:
            with open(refs_path, 'r', encoding='utf-8') as f:
                refs = json.load(f)
            
            items = refs.get("items", [])
            if items:
                item = items[0]
                guide = item.get("agent_placement_guide", {})
                subject_info = item.get("subject_info", {})
                
                return {
                    "target_center": subject_info.get("center_percent", {}),
                    "target_area_ratio": subject_info.get("area_ratio", {}).get("value"),
                    "tolerance": guide.get("tolerance", {
                        "position": "±5%",
                        "area_ratio": "±3%"
                    }),
                    "layout_summary": item.get("layout_summary", {})
                }
        except:
            pass
        
        return None
    
    def _save_state(self, state: Dict):
        """保存会话状态"""
        state["updated_at"] = datetime.now().isoformat()
        with open(f"{self.session_dir}/state.json", 'w', encoding='utf-8') as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
    
    def _update_layers_state(self, subject_file: str = None, scale: float = None, 
                             anchor: list = None, text_content: str = None,
                             output_file: str = None):
        """
        更新 state.json 中的 layers 信息
        
        用于编辑任务时记录当前图层参数，供下次编辑时读取
        """
        state = self._load_state()
        
        # 初始化 layers 结构
        if "layers" not in state:
            state["layers"] = {
                "subjects": [],
                "text_layers": [],
                "background": None
            }
        
        # 更新主体信息
        if subject_file or scale is not None or anchor is not None:
            if not state["layers"]["subjects"]:
                state["layers"]["subjects"].append({
                    "id": "subject_0",
                    "source_file": None,
                    "scale": 0.62,
                    "anchor": [0.5, 0.5],
                    "rotation": 0,
                    "z_index": 0
                })
            
            subject = state["layers"]["subjects"][0]
            if subject_file:
                subject["source_file"] = subject_file
            if scale is not None:
                subject["scale"] = scale
            if anchor is not None:
                subject["anchor"] = anchor if isinstance(anchor, list) else [float(x) for x in anchor.split(",")]
        
        # 更新文字信息
        if text_content is not None:
            if not state["layers"]["text_layers"]:
                state["layers"]["text_layers"].append({
                    "id": "text_0",
                    "content": text_content
                })
            else:
                state["layers"]["text_layers"][0]["content"] = text_content
        
        # 更新当前输出
        if output_file:
            state["current_output"] = output_file
        
        self._save_state(state)
        print(f"   ✅ 已更新 state.json layers 信息")
    
    def _run_subprocess(self, cmd: List[str], timeout: int = 60) -> subprocess.CompletedProcess:
        """
        统一的 subprocess 调用方法
        
        特性：
        1. 设置 ORCHESTRATOR_CALLER 环境变量（用于 Skill 检测调用来源）
        2. 统一的编码和超时处理
        
        Args:
            cmd: 命令列表
            timeout: 超时秒数
            
        Returns:
            CompletedProcess 对象
        """
        # 复制环境变量并添加标识
        env = os.environ.copy()
        env["ORCHESTRATOR_CALLER"] = "design-orchestrator"
        
        return subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            cwd=PROJECT_ROOT,
            timeout=timeout,
            encoding='utf-8',
            env=env
        )
    
    def _run_image_edit(self, input_image: str, prompt_b64: str, model: str) -> Dict:
        """执行图像编辑"""
        output_dir = f"{self.session_dir}/process/extraction"
        cmd = [
            "python", ".cursor/skills/image-generator/scripts/edit.py",
            "--input", input_image,
            "--prompt-b64", prompt_b64,
            "--model", model,
            "--out-dir", output_dir
        ]
        
        try:
            proc = self._run_subprocess(cmd, timeout=120)
            if proc.returncode == 0:
                edit_files = sorted(Path(output_dir).glob("edit_*.png"))
                if edit_files:
                    return {'success': True, 'output': str(edit_files[-1])}
            return {'success': False, 'error': proc.stderr or "Unknown error"}
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def _run_extraction(self, input_image: str) -> Dict:
        """执行 BiRefNet 抠图"""
        output_path = f"{self.session_dir}/process/extraction/head_{len(list(Path(f'{self.session_dir}/process/extraction').glob('head_*.png'))) + 1:03d}.png"
        cmd = [
            "python", ".cursor/skills/subject-extraction/scripts/extract.py",
            "--input", input_image,
            "--output", output_path,
            "--model", "birefnet"
        ]
        
        try:
            proc = self._run_subprocess(cmd, timeout=60)
            if proc.returncode == 0:
                # 更新 StateManager
                self.state.update_current_file("extraction", output_path)
                self.state.update_subject(0, source_file=output_path, model="birefnet")
                return {'success': True, 'output': output_path}
            return {'success': False, 'error': proc.stderr or "Unknown error"}
        except Exception as e:
            return {'success': False, 'error': str(e)}


def main():
    parser = argparse.ArgumentParser(description="设计编排器 v4.1 - 模板驱动流程")
    
    parser.add_argument("--step", required=True,
                       choices=[
                           "resolve-template",  # Step 0: 模板识别（新增）
                           "pipeline-action",   # Step 1+: 执行 pipeline 步骤（新增）
                           "next", "run-pipeline", "analyze", "extract", "compose", "text", "get-edit-context"
                       ])
    parser.add_argument("--session-id", required=True)
    parser.add_argument("--input", help="输入图片")
    parser.add_argument("--template", help="模板ID")
    parser.add_argument("--template-hint", help="模板名称提示（用于匹配模板，支持 id/name/aliases）")
    parser.add_argument("--action-id", help="Pipeline 步骤 ID（用于 --step pipeline-action）")
    parser.add_argument("--dry-run", action="store_true", help="只返回模板参考配置，不执行（用于 Agent 查看参考后决策）")
    parser.add_argument("--model-override", help="覆盖模板默认模型（nano-banana/nano-banana-pro/flux-2-pro/flux-dev/birefnet）")
    parser.add_argument("--budget", type=float, default=0.30)
    parser.add_argument("--model", default="nano-banana")
    parser.add_argument("--prompt-b64", help="Base64 prompt（用于覆盖模板默认 prompt）")
    parser.add_argument("--scale", type=float, default=0.62)
    parser.add_argument("--anchor", default="0.5,0.5")
    parser.add_argument("--rotation", type=float, default=None, help="旋转角度（度），正值顺时针。不指定则使用模板默认或自动检测")
    parser.add_argument("--subject-count", type=int, default=1, help="主体数量（用于模板 workflow/variant 决策提示）")
    parser.add_argument("--allow-out-of-pipeline", action="store_true", help="允许不按 pipeline.steps 执行（不推荐）")
    # 文字内容通过 text_input.json 文件传入，不再使用命令行参数
    
    args = parser.parse_args()
    
    # 加载模板
    template = args.template
    if not template and args.step != "analyze":
        state_file = f"{PROJECT_ROOT}/data/sessions/{args.session_id}/state.json"
        if os.path.exists(state_file):
            with open(state_file, 'r', encoding='utf-8') as f:
                state = json.load(f)
                template = state.get('template')
    
    orchestrator = DesignOrchestrator(args.session_id, template)
    
    # ========== 新增步骤 (v4.1) ==========
    
    if args.step == "resolve-template":
        # Step 0: 模板识别
        result = orchestrator.step_resolve_template(args.template_hint or args.template)
    
    elif args.step == "pipeline-action":
        # Step 1+: 执行 pipeline 步骤（支持参数覆盖）
        if not args.action_id:
            print(json.dumps({"status": "error", "error": "需要 --action-id 指定要执行的步骤 ID"}))
            sys.exit(1)
        result = orchestrator.step_pipeline_action(
            action_id=args.action_id,
            input_image=args.input,
            prompt_override=args.prompt_b64,  # Agent 自定义 prompt
            model_override=args.model_override,  # Agent 自定义模型
            dry_run=args.dry_run  # 只查看模板参考配置
        )
    
    # ========== 原有步骤 ==========
    
    elif args.step == "next":
        result = orchestrator.step_next(subject_count=args.subject_count)

    elif args.step == "run-pipeline":
        result = orchestrator.run_pipeline(args.input, args.budget, args.model, args.scale, args.anchor, args.subject_count)

    elif args.step == "analyze":
        if not args.input or not args.template:
            print(json.dumps({"status": "error", "error": "需要 --input 和 --template"}))
            sys.exit(1)
        result = orchestrator.step_analyze(args.input, args.budget)
    
    elif args.step == "extract":
        if (orchestrator.template_config or {}).get("pipeline", {}).get("steps") and not args.allow_out_of_pipeline:
            print(json.dumps({"status": "error", "error": "模板定义了 pipeline.steps，请使用 --step run-pipeline 执行；如需单步请加 --allow-out-of-pipeline"}))
            sys.exit(1)
        result = orchestrator.step_extract(args.model, args.prompt_b64)
    
    elif args.step == "compose":
        if (orchestrator.template_config or {}).get("pipeline", {}).get("steps") and not args.allow_out_of_pipeline:
            print(json.dumps({"status": "error", "error": "模板定义了 pipeline.steps，请使用 --step run-pipeline 执行；如需单步请加 --allow-out-of-pipeline"}))
            sys.exit(1)
        result = orchestrator.step_compose(args.scale, args.anchor, args.rotation, args.input)
    
    elif args.step == "text":
        if (orchestrator.template_config or {}).get("pipeline", {}).get("steps") and not args.allow_out_of_pipeline:
            print(json.dumps({"status": "error", "error": "模板定义了 pipeline.steps，请使用 --step run-pipeline 执行；如需单步请加 --allow-out-of-pipeline"}))
            sys.exit(1)
        # 文字内容只能通过 text_input.json 文件传入
        result = orchestrator.step_text(args.input)
    
    elif args.step == "get-edit-context":
        result = orchestrator.get_edit_context()
    
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
