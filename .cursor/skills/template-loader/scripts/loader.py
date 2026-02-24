#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Loader - 模板加载脚本

加载和验证模板配置，支持 Agent 友好的摘要输出和变体自动选择
"""

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Optional, List, Dict, Any

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 添加项目根目录到路径
PROJECT_ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(PROJECT_ROOT))

from lib.utils.logger import get_logger

logger = get_logger(__name__)


def _get_registry():
    """获取 template registry，若不存在或异常则返回空"""
    try:
        from engine.registry_manager import get_registry
        return get_registry()
    except Exception:
        return {"templates": {}}


def deep_merge(base: Dict, override: Dict) -> Dict:
    """深度合并两个字典，override 覆盖 base"""
    result = copy.deepcopy(base)
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result


class TemplateLoader:
    """模板加载器。优先从 registry 读取，registry 为空时回退到目录扫描。"""
    
    REQUIRED_CONFIG_FIELDS = ["id", "name"]
    
    def __init__(self, templates_dir: Path = None):
        self.templates_dir = templates_dir or PROJECT_ROOT / "templates"
        self._aliases_cache: Dict[str, str] = None
        self._project_root = PROJECT_ROOT
        
    def _get_template_dir(self, template_id: str) -> Optional[Path]:
        """获取模板目录：优先 registry，否则 templates_dir/{id}"""
        reg = _get_registry()
        entry = reg.get("templates", {}).get(template_id)
        if entry and entry.get("path"):
            full = self._project_root / entry["path"]
            if full.exists():
                return full
        fallback = self.templates_dir / template_id
        return fallback if fallback.exists() else None
        
    def _get_registered_template_ids(self) -> List[str]:
        """从 registry 获取已注册模板 ID 列表"""
        reg = _get_registry()
        return list(reg.get("templates", {}).keys())
        
    def _build_aliases_map(self) -> Dict[str, str]:
        """
        从所有模板的 config.json 中读取 template_meta.aliases 构建映射表。
        优先从 registry 获取模板列表，空则回退到目录扫描。
        """
        aliases_map = {}
        registered = self._get_registered_template_ids()
        template_ids = registered if registered else [
            d.name for d in self.templates_dir.iterdir()
            if d.is_dir() and not d.name.startswith("_")
        ]
        
        for tid in template_ids:
            template_dir = self._get_template_dir(tid) or (self.templates_dir / tid)
            if not template_dir or not template_dir.exists():
                continue
            config_path = template_dir / "config.json"
            if not config_path.exists():
                continue
                
            try:
                config = json.loads(config_path.read_text(encoding="utf-8"))
                template_id = tid
                
                # 1. 从 template_meta.aliases 读取
                meta = config.get("template_meta", {})
                aliases = meta.get("aliases", [])
                for alias in aliases:
                    if alias and alias not in aliases_map:
                        aliases_map[alias] = template_id
                
                # 2. 从 name 字段读取（模板中文名）
                name = config.get("name")
                if name and name not in aliases_map:
                    aliases_map[name] = template_id
                    
                # 3. 从 product_type 读取（注意：可能多个模板有相同产品类型，只取第一个）
                product_type = meta.get("product_type")
                if product_type and product_type not in aliases_map:
                    aliases_map[product_type] = template_id
                    
            except (json.JSONDecodeError, Exception) as e:
                logger.warning(f"Failed to load aliases from {tid}: {e}")
                continue
        
        logger.info(f"Built aliases map with {len(aliases_map)} entries")
        return aliases_map
    
    @property
    def aliases(self) -> Dict[str, str]:
        """获取别名映射表（延迟加载）"""
        if self._aliases_cache is None:
            self._aliases_cache = self._build_aliases_map()
        return self._aliases_cache
    
    def refresh_aliases(self):
        """刷新别名缓存（模板配置更新后调用）"""
        self._aliases_cache = None
        
    def resolve_template_id(self, template_id: str) -> str:
        """解析模板ID，支持别名映射"""
        # 先检查是否在 registry 或目录中存在
        if self._get_template_dir(template_id) or (self.templates_dir / template_id).exists():
            return template_id
        # 再检查别名映射
        if template_id in self.aliases:
            resolved = self.aliases[template_id]
            logger.info(f"Template alias resolved: {template_id} -> {resolved}")
            return resolved
            
        # 没有匹配的别名，返回原始ID
        return template_id
        
    def load(self, template_id: str) -> Dict[str, Any]:
        """加载模板配置（基础配置）"""
        resolved_id = self.resolve_template_id(template_id)
        template_dir = self._get_template_dir(resolved_id) or (self.templates_dir / resolved_id)
        
        if not template_dir or not template_dir.exists():
            registered = self._get_registered_template_ids()
            available = registered if registered else [
                d.name for d in self.templates_dir.iterdir()
                if d.is_dir() and (d / "config.json").exists()
            ]
            return {
                "status": "error",
                "error": f"Template '{template_id}' not found",
                "available_templates": available,
                "available_aliases": list(self.aliases.keys())
            }
            
        config_path = template_dir / "config.json"
        if not config_path.exists():
            return {"status": "error", "error": "config.json not found"}
            
        try:
            config = json.loads(config_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            return {"status": "error", "error": f"Invalid JSON: {e}"}
            
        # 添加路径信息
        config["_path"] = str(template_dir)
        config["_config_path"] = str(config_path)
        
        # 检查背景图（兼容新旧结构）
        bg_path = config.get("background", {}).get("path") or config.get("layers", {}).get("background", {}).get("path")
        if bg_path:
            full_bg_path = template_dir / bg_path
            config["_background_path"] = str(full_bg_path)
            config["_background_exists"] = full_bg_path.exists()
            
        # 加载参考图信息
        refs_dir = template_dir / "references"
        if refs_dir.exists():
            refs_json = refs_dir / "references.json"
            if refs_json.exists():
                config["_references"] = json.loads(refs_json.read_text(encoding="utf-8"))
            else:
                config["_references"] = [str(f.name) for f in refs_dir.glob("*.png")]
                
        logger.info(f"Loaded template: {resolved_id} (input: {template_id})")
        
        return {
            "status": "success",
            "template_id": resolved_id,
            "input_id": template_id,  # 保留原始输入（可能是别名）
            "config": config
        }
        
    def validate(self, template_id: str) -> Dict[str, Any]:
        """验证模板配置"""
        result = self.load(template_id)
        
        if result["status"] != "success":
            return result
            
        config = result["config"]
        errors = []
        warnings = []
        
        # 检查必需字段
        for field in self.REQUIRED_CONFIG_FIELDS:
            if field not in config:
                errors.append(f"Missing required field: {field}")
                
        # 检查背景图
        if not config.get("_background_exists", False):
            errors.append("Background image not found")
            
        # 检查布局配置
        layouts = config.get("layouts", {})
        for mode, layout in layouts.items():
            for subject, params in layout.items():
                if "scale" not in params:
                    warnings.append(f"{mode}.{subject} missing scale")
                if "anchor" not in params:
                    warnings.append(f"{mode}.{subject} missing anchor")
                    
        # 检查参考图
        if not config.get("_references"):
            warnings.append("No reference images found")
            
        return {
            "status": "valid" if not errors else "invalid",
            "template_id": template_id,
            "errors": errors,
            "warnings": warnings
        }
        
    def list_templates(self) -> List[Dict[str, Any]]:
        """列出所有模板。优先从 registry，空则目录扫描。"""
        templates = []
        registered = self._get_registered_template_ids()
        template_ids = registered if registered else [
            d.name for d in self.templates_dir.iterdir()
            if d.is_dir() and not d.name.startswith("_")
        ]
        
        for tid in template_ids:
            template_dir = self._get_template_dir(tid) or (self.templates_dir / tid)
            if not template_dir or not template_dir.exists():
                continue
            config_path = template_dir / "config.json"
            if config_path.exists():
                try:
                    config = json.loads(config_path.read_text(encoding="utf-8"))
                    templates.append({
                        "id": config.get("id", tid),
                        "name": config.get("name", tid),
                        "version": config.get("version", "unknown"),
                        "path": str(template_dir)
                    })
                except Exception:
                    templates.append({
                        "id": tid,
                        "name": tid,
                        "version": "unknown",
                        "path": str(template_dir),
                        "error": "Invalid config"
                    })
                        
        return templates
        
    def get_layout_params(self, template_id: str, mode: str) -> Dict[str, Any]:
        """获取指定模式的布局参数"""
        result = self.load(template_id)
        
        if result["status"] != "success":
            return result
            
        config = result["config"]
        layouts = config.get("layouts", {})
        
        if mode not in layouts:
            return {"status": "error", "error": f"Mode {mode} not found in template"}
            
        return {
            "status": "success",
            "mode": mode,
            "params": layouts[mode]
        }
        
    def get_intent_mapping(self, template_id: str) -> Dict[str, Any]:
        """获取意图映射配置"""
        result = self.load(template_id)
        
        if result["status"] != "success":
            return result
            
        config = result["config"]
        mapping = config.get("intent_mapping", {})
        
        return {
            "status": "success",
            "mapping": mapping
        }
        
    def get_summary(self, template_id: str) -> Dict[str, Any]:
        """
        获取 Agent 友好的模板摘要
        
        输出 _agent_summary 和变体列表，便于 Agent 快速理解模板能力和决策路径
        """
        result = self.load(template_id)
        
        if result["status"] != "success":
            return result
            
        config = result["config"]
        template_dir = Path(config["_path"])
        
        # 提取 _agent_summary
        agent_summary = config.get("_agent_summary", {})
        
        # 提取 template_meta
        template_meta = config.get("template_meta", {})
        
        # 提取变体信息
        variants_info = config.get("variants", {})
        available_variants = variants_info.get("available", [])
        
        # 构建变体摘要列表
        variants_summary = []
        for var in available_variants:
            var_file = template_dir / var.get("file", f"variants/{var['id']}.json")
            var_summary = {
                "id": var.get("id"),
                "subject_count": var.get("subject_count"),
                "label": var.get("label"),
                "file_exists": var_file.exists()
            }
            
            # 尝试读取变体的 _variant_summary
            if var_file.exists():
                try:
                    var_config = json.loads(var_file.read_text(encoding="utf-8"))
                    var_summary["_variant_summary"] = var_config.get("_variant_summary", {})
                except:
                    pass
                    
            variants_summary.append(var_summary)
        
        # 构建参考图列表
        refs_dir = template_dir / "references"
        reference_images = []
        if refs_dir.exists():
            for ref_file in refs_dir.glob("*.png"):
                reference_images.append({
                    "name": ref_file.name,
                    "path": str(ref_file)
                })
        
        return {
            "status": "success",
            "template_id": template_id,
            "template_name": config.get("name", template_id),
            "template_meta": template_meta,
            "agent_summary": agent_summary,
            "variants": {
                "available": variants_summary,
                "default": variants_info.get("default", "single"),
                "max_subjects": variants_info.get("max_subjects", 3),
                "auto_select": variants_info.get("auto_select", True)
            },
            "reference_images": reference_images,
            "quick_guide": {
                "task_type": agent_summary.get("task_type", "unknown"),
                "extraction_target": agent_summary.get("extraction_target", "unknown"),
                "composition_shape": agent_summary.get("composition_shape", "unknown"),
                "text_enabled": agent_summary.get("text_enabled", False),
                "workflow_steps": list(agent_summary.get("workflow", {}).keys()),
                "must_read_paths": agent_summary.get("must_read", [])
            }
        }
        
    def get_variant(self, template_id: str, subject_count: int) -> Dict[str, Any]:
        """
        根据主体数量获取合并后的完整配置
        
        自动选择对应的变体文件，与基础配置合并后返回
        合并规则：变体配置覆盖基础配置（深度合并）
        """
        result = self.load(template_id)
        
        if result["status"] != "success":
            return result
            
        config = result["config"]
        template_dir = Path(config["_path"])
        
        # 查找匹配的变体
        variants_info = config.get("variants", {})
        available_variants = variants_info.get("available", [])
        
        matched_variant = None
        for var in available_variants:
            if var.get("subject_count") == subject_count:
                matched_variant = var
                break
                
        # 如果没有精确匹配，使用默认变体
        if not matched_variant:
            default_id = variants_info.get("default", "single")
            for var in available_variants:
                if var.get("id") == default_id:
                    matched_variant = var
                    break
                    
        # 如果仍然没有找到，返回基础配置
        if not matched_variant:
            logger.warning(f"No variant found for subject_count={subject_count}, returning base config")
            return {
                "status": "success",
                "template_id": template_id,
                "variant_id": None,
                "subject_count": subject_count,
                "merged_config": config,
                "note": "No variant matched, using base config only"
            }
            
        # 加载变体配置
        var_file = template_dir / matched_variant.get("file", f"variants/{matched_variant['id']}.json")
        
        if not var_file.exists():
            return {
                "status": "error",
                "error": f"Variant file not found: {var_file}"
            }
            
        try:
            variant_config = json.loads(var_file.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            return {"status": "error", "error": f"Invalid variant JSON: {e}"}
            
        # 提取变体摘要
        variant_summary = variant_config.get("_variant_summary", {})
        
        # 深度合并：基础配置 + 变体覆盖
        merged = deep_merge(config, variant_config)
        
        # 应用 overrides（如果存在）
        overrides = variant_summary.get("overrides", {})
        for path, value in overrides.items():
            self._apply_path_override(merged, path, value)
            
        # 清理内部字段，保留必要的元信息
        merged["_variant_id"] = matched_variant["id"]
        merged["_variant_file"] = str(var_file)
        merged["_subject_count"] = subject_count
        
        # 提取 Agent 需要的关键参数
        key_params = variant_summary.get("key_params", {})
        quality_checklist = variant_config.get("agent_notes", {}).get("quality_checklist", [])
        
        # 提取 agent_summary 和 quick_guide（从基础配置）
        agent_summary = config.get("_agent_summary", {})
        template_meta = config.get("template_meta", {})
        
        # 构建 quick_guide
        quick_guide = {
            "task_type": agent_summary.get("task_type", "unknown"),
            "extraction_target": agent_summary.get("extraction_target", "unknown"),
            "composition_shape": agent_summary.get("composition_shape", "unknown"),
            "text_enabled": agent_summary.get("text_enabled", False),
            "workflow_steps": list(agent_summary.get("workflow", {}).keys()),
            "must_read_paths": agent_summary.get("must_read", []),
            "forbidden_actions": [f.get("id") for f in agent_summary.get("forbidden", [])]
        }
        
        # 构建参考图完整路径
        ref_image = variant_summary.get("reference_image", "")
        if ref_image and not Path(ref_image).is_absolute():
            ref_image_path = str(template_dir / "references" / Path(ref_image).name)
        else:
            ref_image_path = ref_image
        
        logger.info(f"Loaded variant {matched_variant['id']} for template {template_id}")
        
        return {
            "status": "success",
            "template_id": template_id,
            "variant_id": matched_variant["id"],
            "subject_count": subject_count,
            
            # Agent 摘要信息（一次调用获取全部）
            "template_meta": template_meta,
            "agent_summary": agent_summary,
            "quick_guide": quick_guide,
            
            # 变体特定信息
            "variant_summary": variant_summary,
            "key_params": key_params,
            "quality_checklist": quality_checklist,
            "reference_image": ref_image_path,
            
            # 完整合并配置
            "merged_config": merged
        }
        
    def _apply_path_override(self, config: Dict, path: str, value: Any):
        """
        应用路径式覆盖，如 "normalization.enabled" -> true
        
        支持点号分隔的嵌套路径
        """
        parts = path.split(".")
        current = config
        
        for i, part in enumerate(parts[:-1]):
            # 处理数组索引，如 headers[header_circle]
            if "[" in part:
                key = part.split("[")[0]
                index_str = part.split("[")[1].rstrip("]")
                
                if key not in current:
                    return
                    
                # 查找匹配的数组元素
                array = current[key]
                if isinstance(array, list):
                    for item in array:
                        if isinstance(item, dict) and item.get("id") == index_str:
                            current = item
                            break
                    else:
                        return
                else:
                    return
            else:
                if part not in current:
                    current[part] = {}
                current = current[part]
                
        # 设置最终值
        final_key = parts[-1]
        if "[" in final_key:
            key = final_key.split("[")[0]
            index_str = final_key.split("[")[1].rstrip("]")
            if key in current and isinstance(current[key], list):
                for item in current[key]:
                    if isinstance(item, dict) and item.get("id") == index_str:
                        item.update(value) if isinstance(value, dict) else None
                        break
        else:
            current[final_key] = value


def main():
    parser = argparse.ArgumentParser(description="Template Loader")
    parser.add_argument("--action", required=True,
                       choices=["load", "validate", "list", "layout", "intent", "summary", "variant"],
                       help="Action to perform")
    parser.add_argument("--template", help="Template ID")
    parser.add_argument("--mode", help="Layout mode (for layout action)")
    parser.add_argument("--subject-count", type=int, help="Subject count (for variant action)")
    
    args = parser.parse_args()
    
    loader = TemplateLoader()
    
    if args.action == "load":
        if not args.template:
            print(json.dumps({"status": "error", "error": "template required"}))
            return
        result = loader.load(args.template)
        
    elif args.action == "validate":
        if not args.template:
            print(json.dumps({"status": "error", "error": "template required"}))
            return
        result = loader.validate(args.template)
        
    elif args.action == "list":
        templates = loader.list_templates()
        result = {"status": "success", "templates": templates}
        
    elif args.action == "layout":
        if not args.template or not args.mode:
            print(json.dumps({"status": "error", "error": "template and mode required"}))
            return
        result = loader.get_layout_params(args.template, args.mode)
        
    elif args.action == "intent":
        if not args.template:
            print(json.dumps({"status": "error", "error": "template required"}))
            return
        result = loader.get_intent_mapping(args.template)
        
    elif args.action == "summary":
        if not args.template:
            print(json.dumps({"status": "error", "error": "template required"}))
            return
        result = loader.get_summary(args.template)
        
    elif args.action == "variant":
        if not args.template:
            print(json.dumps({"status": "error", "error": "template required"}))
            return
        subject_count = getattr(args, "subject_count", None)
        if subject_count is None:
            print(json.dumps({"status": "error", "error": "subject-count required for variant action"}))
            return
        result = loader.get_variant(args.template, subject_count)
        
    else:
        result = {"status": "error", "error": "Unknown action"}
        
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
