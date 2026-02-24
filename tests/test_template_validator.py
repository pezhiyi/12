# -*- coding: utf-8 -*-
"""engine.template_validator 模块测试"""

import pytest
from engine.template_validator import (
    validate_with_schema,
    extract_layer_paths,
    get_layer_path_rules,
)


class TestValidateWithSchema:
    """validate_with_schema 测试"""

    _MINIMAL_SCHEMA = {
        "required": ["id", "name", "canvas", "layers"],
        "properties": {
            "id": {"type": "string"},
            "name": {"type": "string"},
            "canvas": {"type": "object"},
            "layers": {"type": "array"},
        },
    }

    def test_valid_minimal_config(self):
        """最小有效配置"""
        config = {
            "id": "test",
            "name": "Test Template",
            "canvas": {"width": 800, "height": 600},
            "layers": [],
        }
        is_valid, errors = validate_with_schema(config, schema=self._MINIMAL_SCHEMA)
        assert is_valid is True
        assert errors == []

    def test_missing_required_field(self):
        """缺少必填字段"""
        config = {"id": "test", "name": "Test"}
        is_valid, errors = validate_with_schema(config, schema=self._MINIMAL_SCHEMA)
        assert is_valid is False
        assert any("canvas" in e or "layers" in e for e in errors)

    def test_none_required_treated_as_missing(self):
        """必填字段为 None 视为缺失"""
        config = {
            "id": "test",
            "name": "Test",
            "canvas": {"width": 800, "height": 600},
            "layers": None,
        }
        is_valid, errors = validate_with_schema(config, schema=self._MINIMAL_SCHEMA)
        assert is_valid is False


class TestExtractLayerPaths:
    """extract_layer_paths 测试"""

    def test_extract_paths_from_layers(self):
        """从 layers 提取 path"""
        config = {
            "layers": [
                {"path": "backgrounds/bg.png", "type": "image"},
                {"path": "elements/decoration.png", "type": "image"},
                {"type": "text"},  # 无 path
            ]
        }
        paths = extract_layer_paths(config)
        assert paths == ["backgrounds/bg.png", "elements/decoration.png"]

    def test_empty_layers(self):
        """空 layers"""
        config = {"layers": []}
        assert extract_layer_paths(config) == []

    def test_no_layers_key(self):
        """无 layers 键"""
        config = {}
        assert extract_layer_paths(config) == []

    def test_custom_path_field(self):
        """自定义 path 字段名（通过 schema）"""
        config = {"layers": [{"src": "custom.png"}]}
        schema = {
            "_engine_meta": {
                "layer_path_extraction": {
                    "array_key": "layers",
                    "path_field": "src",
                }
            }
        }
        paths = extract_layer_paths(config, schema=schema)
        assert paths == ["custom.png"]


class TestGetLayerPathRules:
    """get_layer_path_rules 测试"""

    def test_default_rules(self):
        """默认规则"""
        rules = get_layer_path_rules({})
        assert rules["array_key"] == "layers"
        assert rules["path_field"] == "path"

    def test_custom_rules(self):
        """自定义规则"""
        schema = {
            "_engine_meta": {
                "layer_path_extraction": {
                    "array_key": "items",
                    "path_field": "file",
                }
            }
        }
        rules = get_layer_path_rules(schema)
        assert rules["array_key"] == "items"
        assert rules["path_field"] == "file"
