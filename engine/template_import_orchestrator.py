#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Template Import Orchestrator - 导入流程编排

统一入口，无逻辑分散。所有步骤通过引擎模块完成，无字段硬编码。
"""

import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Any, Optional

ENGINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = ENGINE_DIR.parent

# 确保项目根在 path 中
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from engine.template_validator import validate_with_schema, extract_layer_paths
from engine.template_engine import check_engine_compatibility, get_engine_version
from engine.template_migrator import migrate
from engine.schema_loader import load_schema
from engine.dependency_checker import scan_dependencies
from engine.registry_manager import register_template
from engine.resource_normalizer import normalize_layer_resources


def _is_ascii_safe(name: str) -> bool:
    if not name:
        return False
    return name.isascii() and all(c.isalnum() or c in "_-" for c in name)


def _folder_to_pinyin_slug(folder_name: str) -> str:
    try:
        from pypinyin import lazy_pinyin
        py_list = lazy_pinyin(folder_name)
        slug = "_".join(py_list).lower()
        slug = re.sub(r"[^a-z0-9_]+", "_", slug)
        slug = re.sub(r"_+", "_", slug).strip("_")
        return slug or "imported"
    except ImportError:
        safe = re.sub(r"[^a-zA-Z0-9_]+", "_", folder_name)
        return safe[:32].strip("_") or "imported"


def _resolve_template_id(
    folder_name: str,
    config: Dict,
    explicit_id: Optional[str],
    used_ids: List[str],
    templates_dir: Path,
) -> str:
    if explicit_id and _is_ascii_safe(explicit_id):
        base = explicit_id
    elif _is_ascii_safe(folder_name):
        base = folder_name
    else:
        base = _folder_to_pinyin_slug(folder_name)
    tid = base
    n = 1
    while tid in used_ids or (templates_dir / tid).exists():
        tid = f"{base}_{n}"
        n += 1
    used_ids.append(tid)
    return tid


def _collect_sources(source: Optional[Path], source_dir: Optional[Path]) -> List[tuple]:
    result = []
    if source and source.is_dir():
        result.append((source, None))
    elif source_dir and source_dir.is_dir():
        for sub in sorted(source_dir.iterdir()):
            if sub.is_dir() and (sub / "config.json").exists():
                result.append((sub, None))
    return result


def _compute_checksum(config: Dict) -> str:
    content = json.dumps(config, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def _run_engine_validate(template_id: str, project_root: Path) -> Dict:
    loader_script = project_root / ".cursor" / "skills" / "template-loader" / "scripts" / "loader.py"
    if not loader_script.exists():
        return {"status": "skip", "reason": "template-loader not found"}
    try:
        out = subprocess.run(
            [sys.executable, str(loader_script), "--action", "validate", "--template", template_id],
            capture_output=True,
            text=True,
            encoding="utf-8",
            cwd=str(project_root),
        )
        if out.returncode != 0:
            return {"status": "error", "stderr": out.stderr}
        data = json.loads(out.stdout)
        return {
            "status": "valid" if not data.get("errors", []) else "invalid",
            "errors": data.get("errors", []),
        }
    except Exception as e:
        return {"status": "error", "reason": str(e)}


def _import_one(
    source: Path,
    template_id_override: Optional[str],
    used_ids: List[str],
    overwrite: bool,
    dry_run: bool,
    run_validation: bool,
    project_root: Path,
    templates_dir: Path,
    schema: Dict,
) -> Dict[str, Any]:

    if not (source / "config.json").exists():
        return {"status": "failed", "source": str(source), "error": "config.json not found"}

    try:
        raw_config = json.loads((source / "config.json").read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        return {"status": "failed", "source": str(source), "error": f"Invalid config.json: {e}"}

    # Step 1: Engine Compatibility Check（先检查版本）
    compat_ok, compat_msg = check_engine_compatibility(raw_config)
    if not compat_ok:
        return {
            "status": "failed",
            "source": str(source),
            "error": compat_msg,
        }

    # Step 2: Auto Migration（迁移后再校验 Schema）
    config = migrate(raw_config)

    # Step 3: Schema Validate
    valid, schema_errors = validate_with_schema(config, schema)
    if not valid:
        return {
            "status": "failed",
            "source": str(source),
            "error": "Schema validation failed",
            "schema_errors": schema_errors,
        }

    # Step 4: Dependency Scan
    dep_result = scan_dependencies(config, schema)
    if not dep_result.get("dependencies_ok", True):
        return {
            "status": "failed",
            "source": str(source),
            "error": "Dependencies not satisfied",
            "missing_models": dep_result.get("missing_models", []),
            "missing_apis": dep_result.get("missing_apis", []),
        }

    tid = _resolve_template_id(
        source.name, config, template_id_override, used_ids, templates_dir
    )
    dest = templates_dir / tid

    if dest.exists() and not overwrite and not dry_run:
        return {
            "status": "failed",
            "source": str(source),
            "template_id": tid,
            "error": "Target exists, use --overwrite",
        }

    # 规则驱动：从 schema 提取 layer 路径
    layer_paths = extract_layer_paths(config, schema)
    missing_paths = [p for p in layer_paths if not (source / p).exists()]

    if dry_run:
        return {
            "status": "dry_run",
            "source": str(source),
            "template_id": tid,
            "display_name": config.get("name", source.name),
            "would_copy_to": str(dest),
            "layer_paths_ok": len(missing_paths) == 0,
            "missing_paths": missing_paths,
        }

    # 复制
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(source, dest)

    # 修正 config.id
    fixes_applied = []
    config_path = dest / "config.json"
    if config.get("id") != tid:
        config["id"] = tid
        config_path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
        fixes_applied.append(f"config.id 已同步为 {tid}（目录名）")

    if missing_paths:
        return {
            "status": "partial",
            "source": str(source),
            "template_id": tid,
            "display_name": config.get("name", source.name),
            "path": str(dest),
            "error": f"Layer paths not found: {missing_paths}",
        }

    # Step 5: Resource Normalization Check（记录超限资源，实际缩放在 render 时执行）
    norm_result = normalize_layer_resources(config, dest, write_back=False)
    resource_resized = [r[0] for r in norm_result.get("resized", [])]

    # Step 6: Generate Manifest
    manifest = {
        "id": tid,
        "version": config.get("version", "1.0"),
        "engine_compatible": True,
        "dependencies_ok": dep_result.get("dependencies_ok", True),
        "dependencies": {
            "models": dep_result.get("models", []),
            "apis": dep_result.get("apis", []),
        },
        "imported_at": datetime.utcnow().isoformat() + "Z",
        "checksum": _compute_checksum(config),
        "engine_version": get_engine_version(),
        "resource_normalization": {
            "resized_count": len(resource_resized),
            "resized_paths": resource_resized,
        },
    }
    (dest / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    # Step 7: Update Registry
    rel_path = f"templates/{tid}"
    register_template(
        template_id=tid,
        path=rel_path,
        version=config.get("version", "1.0"),
        engine_version=get_engine_version(),
        status="active",
    )

    # Step 8: Engine Validate (optional)
    validation = None
    if run_validation:
        validation = _run_engine_validate(tid, project_root)

    return {
        "status": "success",
        "source": str(source),
        "template_id": tid,
        "display_name": config.get("name", source.name),
        "path": str(dest),
        "manifest": manifest,
        "validation": validation,
        "fixes_applied": fixes_applied,
    }


def run_import(
    source: Optional[Path] = None,
    source_dir: Optional[Path] = None,
    template_id: Optional[str] = None,
    overwrite: bool = False,
    dry_run: bool = False,
    no_validate: bool = False,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    执行完整导入流程。

    Args:
        source: 单个模板源路径
        source_dir: 批量导入的父目录
        template_id: 指定模板 ID（仅单模板时有效）
        overwrite: 覆盖已存在
        dry_run: 仅检查不复制
        no_validate: 导入后不调用 template-loader 验证
        project_root: 项目根目录

    Returns:
        结构化结果 {"status", "imported", "failed"}
    """
    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")
        sys.stderr.reconfigure(encoding="utf-8")

    root = project_root or PROJECT_ROOT
    templates_dir = root / "templates"
    schema = load_schema()

    if not source and not source_dir:
        return {"status": "error", "error": "Provide --source or --source-dir", "imported": [], "failed": []}
    if source and source_dir:
        return {"status": "error", "error": "Use either --source or --source-dir", "imported": [], "failed": []}
    if source_dir and template_id:
        return {"status": "error", "error": "--id ignored when using --source-dir", "imported": [], "failed": []}

    src_path = source or source_dir
    if not src_path.exists():
        return {"status": "error", "error": f"Path not found: {src_path}", "imported": [], "failed": []}
    if not src_path.is_dir():
        return {"status": "error", "error": "Not a directory", "imported": [], "failed": []}

    sources = _collect_sources(source, source_dir)
    if not sources:
        return {"status": "error", "error": "No valid template folders (need config.json)", "imported": [], "failed": []}

    imported = []
    failed = []
    used_ids = []

    for src, _ in sources:
        res = _import_one(
            src,
            template_id if source else None,
            used_ids,
            overwrite,
            dry_run,
            run_validation=not no_validate,
            project_root=root,
            templates_dir=templates_dir,
            schema=schema,
        )
        if res.get("status") in ("success", "partial", "dry_run"):
            imported.append(res)
        else:
            failed.append(res)

    return {
        "status": "success" if not failed else ("partial" if imported else "failed"),
        "imported": imported,
        "failed": failed,
    }
