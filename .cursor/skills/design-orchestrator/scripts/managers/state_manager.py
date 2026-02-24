#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
StateManager - 统一状态管理

职责：
1. 加载和保存会话状态 (state.json)
2. 更新 current_files（当前有效文件）
3. 更新 pipeline_state（流程执行状态）
4. 更新 layers（图层参数）
5. 生成 files_manifest（文件清单）
"""

import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional, Any

# Windows UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class StateManager:
    """统一的状态管理器"""
    
    def __init__(self, session_dir: str):
        """
        初始化状态管理器
        
        Args:
            session_dir: 会话目录路径
        """
        self.session_dir = Path(session_dir)
        self.state_file = self.session_dir / "state.json"
        self._state: Optional[Dict] = None
    
    # ========== 基础加载/保存 ==========
    
    def load(self) -> Dict:
        """
        加载会话状态
        
        Returns:
            状态字典
        """
        if self._state is not None:
            return self._state
        
        if self.state_file.exists():
            try:
                with open(self.state_file, 'r', encoding='utf-8') as f:
                    self._state = json.load(f)
            except Exception as e:
                print(f"⚠️ 加载状态失败: {e}，使用空状态")
                self._state = self._create_empty_state()
        else:
            self._state = self._create_empty_state()
        
        return self._state
    
    def save(self):
        """保存会话状态"""
        if self._state is None:
            return
        
        self._state["updated_at"] = datetime.now().isoformat()
        
        # 确保目录存在
        self.session_dir.mkdir(parents=True, exist_ok=True)
        
        with open(self.state_file, 'w', encoding='utf-8') as f:
            json.dump(self._state, f, indent=2, ensure_ascii=False)
    
    def _create_empty_state(self) -> Dict:
        """创建空状态结构"""
        return {
            "session_id": self.session_dir.name,
            "template_id": None,
            "status": "created",
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            
            "input": {
                "original_image": None,
                "image_size": None,
                "subject_type": None
            },
            
            "current_files": {
                "extraction": None,
                "composition": None,
                "text": None,
                "final": None
            },
            
            "layers": {
                "subjects": [],
                "text_layers": [],
                "background": None,
                "frame": None
            },
            
            "pipeline_state": {
                "source": None,
                "total_steps": 0,
                "completed_steps": [],
                "current_step": None,
                "last_step_output": None
            },
            
            "version": {
                "current": "v001",
                "total": 1
            },
            
            "edit_context": {
                "can_edit_subject": True,
                "can_edit_text": True,
                "can_edit_position": True,
                "last_instruction": None
            }
        }
    
    # ========== 状态属性访问 ==========
    
    @property
    def state(self) -> Dict:
        """获取当前状态"""
        return self.load()
    
    @property
    def session_id(self) -> str:
        """获取会话ID"""
        return self.state.get("session_id", self.session_dir.name)
    
    @property
    def template_id(self) -> Optional[str]:
        """获取模板ID"""
        return self.state.get("template_id")
    
    @property
    def current_files(self) -> Dict:
        """获取当前有效文件"""
        return self.state.get("current_files", {})
    
    @property
    def layers(self) -> Dict:
        """获取图层信息"""
        return self.state.get("layers", {})
    
    @property
    def pipeline_state(self) -> Dict:
        """获取流程状态"""
        return self.state.get("pipeline_state", {})
    
    @property
    def completed_steps(self) -> List[Dict]:
        """获取已完成步骤列表"""
        return self.pipeline_state.get("completed_steps", [])
    
    # ========== 初始化方法 ==========
    
    def initialize(self, template_id: str, input_image: str = None):
        """
        初始化会话状态
        
        Args:
            template_id: 模板ID
            input_image: 输入图片路径
        """
        state = self.load()
        state["template_id"] = template_id
        state["status"] = "initialized"
        
        if input_image:
            state["input"]["original_image"] = input_image
        
        self.save()
    
    # ========== current_files 更新 ==========
    
    def update_current_file(self, step: str, file_path: str):
        """
        更新当前有效文件
        
        Args:
            step: 步骤名称 (extraction/composition/text/final)
            file_path: 文件路径
        """
        state = self.load()
        
        if "current_files" not in state:
            state["current_files"] = {}
        
        state["current_files"][step] = file_path
        
        # 如果是最后一步，也更新 final
        if step == "text":
            state["current_files"]["final"] = file_path
        
        self.save()
        print(f"   ✅ 更新 current_files.{step}: {Path(file_path).name}")
    
    # ========== pipeline_state 更新 ==========
    
    def set_pipeline_source(self, source: str, total_steps: int):
        """
        设置 pipeline 来源
        
        Args:
            source: 来源描述（如 'template.pipeline.steps'）
            total_steps: 总步骤数
        """
        state = self.load()
        state["pipeline_state"]["source"] = source
        state["pipeline_state"]["total_steps"] = total_steps
        self.save()
    
    def add_completed_step(self, step_id: str, step_type: str, api: str, output: str):
        """
        添加已完成的步骤
        
        Args:
            step_id: 步骤ID
            step_type: 步骤类型 (extraction/editing/composition/text)
            api: 使用的 API
            output: 输出文件路径
        """
        state = self.load()
        
        completed_step = {
            "id": step_id,
            "type": step_type,
            "api": api,
            "output": output,
            "completed_at": datetime.now().isoformat()
        }
        
        state["pipeline_state"]["completed_steps"].append(completed_step)
        state["pipeline_state"]["last_step_output"] = output
        
        self.save()
    
    def set_current_step(self, step_id: Optional[str]):
        """设置当前执行步骤"""
        state = self.load()
        state["pipeline_state"]["current_step"] = step_id
        self.save()
    
    # ========== layers 更新 ==========
    
    def update_subject(self, index: int = 0, source_file: str = None,
                      scale: float = None, anchor: List[float] = None,
                      rotation: float = None, model: str = None,
                      quality_score: float = None):
        """
        更新主体图层信息
        
        Args:
            index: 主体索引
            source_file: 源文件路径
            scale: 缩放比例
            anchor: 锚点 [x, y]
            rotation: 旋转角度
            model: 使用的模型
            quality_score: 质量评分
        """
        state = self.load()
        layers = state.setdefault("layers", {})
        subjects = layers.setdefault("subjects", [])
        
        # 确保索引存在
        while len(subjects) <= index:
            subjects.append({
                "id": f"subject_{len(subjects)}",
                "source_file": None,
                "params": {
                    "scale": 0.62,
                    "anchor": [0.5, 0.5],
                    "rotation": 0,
                    "z_index": 5
                },
                "extraction_info": {
                    "model": None,
                    "quality_score": None
                }
            })
        
        subject = subjects[index]
        
        if source_file is not None:
            subject["source_file"] = source_file
        if scale is not None:
            subject["params"]["scale"] = scale
        if anchor is not None:
            subject["params"]["anchor"] = anchor
        if rotation is not None:
            subject["params"]["rotation"] = rotation
        if model is not None:
            subject["extraction_info"]["model"] = model
        if quality_score is not None:
            subject["extraction_info"]["quality_score"] = quality_score
        
        self.save()
    
    def update_text_layer(self, index: int = 0, content: str = None,
                         text_type: str = None, font: str = None,
                         font_size: int = None, color: str = None):
        """
        更新文字图层信息
        
        Args:
            index: 文字层索引
            content: 文字内容
            text_type: 文字类型 (circular/arc/wave/line)
            font: 字体
            font_size: 字号
            color: 颜色
        """
        state = self.load()
        layers = state.setdefault("layers", {})
        text_layers = layers.setdefault("text_layers", [])
        
        # 确保索引存在
        while len(text_layers) <= index:
            text_layers.append({
                "id": f"text_{len(text_layers)}",
                "content": None,
                "config": {}
            })
        
        text_layer = text_layers[index]
        
        if content is not None:
            text_layer["content"] = content
        if text_type is not None:
            text_layer["config"]["type"] = text_type
        if font is not None:
            text_layer["config"]["font"] = font
        if font_size is not None:
            text_layer["config"]["font_size"] = font_size
        if color is not None:
            text_layer["config"]["color"] = color
        
        self.save()
    
    def set_background(self, source: str, size: List[int]):
        """设置背景信息"""
        state = self.load()
        state["layers"]["background"] = {
            "source": source,
            "size": size
        }
        self.save()
    
    def set_frame(self, source: str, enabled: bool = True):
        """设置边框信息"""
        state = self.load()
        state["layers"]["frame"] = {
            "source": source,
            "enabled": enabled
        }
        self.save()
    
    # ========== 版本管理 ==========
    
    def increment_version(self) -> str:
        """
        递增版本号
        
        Returns:
            新版本号
        """
        state = self.load()
        version = state.setdefault("version", {"current": "v001", "total": 1})
        
        total = version.get("total", 1) + 1
        new_version = f"v{total:03d}"
        
        version["current"] = new_version
        version["total"] = total
        
        self.save()
        return new_version
    
    # ========== 编辑上下文 ==========
    
    def set_last_instruction(self, instruction: str):
        """记录最后的用户指令"""
        state = self.load()
        state.setdefault("edit_context", {})["last_instruction"] = instruction
        self.save()
    
    def set_status(self, status: str):
        """设置会话状态"""
        state = self.load()
        state["status"] = status
        self.save()
    
    # ========== 文件清单生成 ==========
    
    def generate_files_manifest(self) -> Dict:
        """
        生成当前版本的文件清单
        
        Returns:
            文件清单字典
        """
        state = self.load()
        current_files = state.get("current_files", {})
        layers = state.get("layers", {})
        pipeline_state = state.get("pipeline_state", {})
        
        manifest = {
            "version": state.get("version", {}).get("current", "v001"),
            "created_at": datetime.now().isoformat(),
            "files": {}
        }
        
        # 输入文件
        input_image = state.get("input", {}).get("original_image")
        if input_image:
            manifest["files"]["input"] = {
                "path": input_image,
                "type": "user_upload",
                "description": "用户上传的原始图片"
            }
        
        # 抠图结果
        if current_files.get("extraction"):
            subjects = layers.get("subjects", [])
            model_used = subjects[0].get("extraction_info", {}).get("model") if subjects else None
            manifest["files"]["extraction"] = {
                "path": current_files["extraction"],
                "type": "extracted_subject",
                "description": "抠图结果 - 主体",
                "model_used": model_used
            }
        
        # 合成结果
        if current_files.get("composition"):
            manifest["files"]["composition"] = {
                "path": current_files["composition"],
                "type": "composed_image",
                "description": "合成结果 - 主体 + 背景 + 边框",
                "layers_included": ["background", "subjects", "frame"]
            }
        
        # 文字结果
        if current_files.get("text"):
            text_layers = layers.get("text_layers", [])
            text_content = text_layers[0].get("content") if text_layers else None
            manifest["files"]["text"] = {
                "path": current_files["text"],
                "type": "final_layout",
                "description": f"文字渲染结果",
                "text_content": text_content
            }
        
        # 最终输出
        if current_files.get("final"):
            manifest["files"]["output"] = {
                "path": current_files["final"],
                "type": "final_output",
                "description": "最终输出"
            }
        
        return manifest
    
    def save_files_manifest(self, snapshot_dir: str):
        """
        保存文件清单到快照目录
        
        Args:
            snapshot_dir: 快照目录路径
        """
        manifest = self.generate_files_manifest()
        manifest_path = Path(snapshot_dir) / "files_manifest.json"
        
        with open(manifest_path, 'w', encoding='utf-8') as f:
            json.dump(manifest, f, indent=2, ensure_ascii=False)
        
        print(f"   ✅ 已保存文件清单: {manifest_path.name}")
    
    # ========== 工件列表 ==========
    
    def list_artifacts(self) -> Dict:
        """
        列出会话目录中的所有工件
        
        Returns:
            工件字典
        """
        artifacts = {
            "input_images": [],
            "extraction_files": [],
            "composition_files": [],
            "text_files": [],
            "output_files": [],
            "latest_extraction": None,
            "latest_composition": None,
            "latest_text": None,
            "final_output": None
        }
        
        # 输入文件
        input_dir = self.session_dir / "input"
        if input_dir.exists():
            for ext in ["*.png", "*.jpg", "*.jpeg"]:
                artifacts["input_images"].extend([str(f) for f in input_dir.glob(ext)])
        
        # 抠图文件
        extract_dir = self.session_dir / "process" / "extraction"
        if extract_dir.exists():
            head_files = sorted(extract_dir.glob("head_*.png"))
            artifacts["extraction_files"] = [str(f) for f in head_files]
            if head_files:
                artifacts["latest_extraction"] = str(head_files[-1])
        
        # 合成文件
        compose_dir = self.session_dir / "process" / "composition"
        if compose_dir.exists():
            compose_files = sorted(compose_dir.glob("compose_*.png"))
            artifacts["composition_files"] = [str(f) for f in compose_files]
            if compose_files:
                artifacts["latest_composition"] = str(compose_files[-1])
        
        # 文字文件
        text_dir = self.session_dir / "process" / "text"
        if text_dir.exists():
            text_files = sorted(text_dir.glob("layout_*.png"))
            artifacts["text_files"] = [str(f) for f in text_files]
            if text_files:
                artifacts["latest_text"] = str(text_files[-1])
        
        # 输出文件
        output_dir = self.session_dir / "output"
        if output_dir.exists():
            output_files = list(output_dir.glob("*.png"))
            artifacts["output_files"] = [str(f) for f in output_files]
            final = output_dir / "final.png"
            if final.exists():
                artifacts["final_output"] = str(final)
        
        return artifacts
