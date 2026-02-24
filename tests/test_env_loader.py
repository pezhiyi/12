# -*- coding: utf-8 -*-
"""lib.utils.env_loader 模块测试"""

import os
from pathlib import Path
from unittest.mock import patch

import pytest
from lib.utils.env_loader import get_replicate_token


class TestGetReplicateToken:
    """get_replicate_token 测试"""

    def test_from_env_var(self):
        """从环境变量读取"""
        with patch.dict(os.environ, {"REPLICATE_API_TOKEN": "r8_test_from_env"}, clear=False):
            assert get_replicate_token() == "r8_test_from_env"

    def test_env_overrides_file(self, tmp_path):
        """环境变量优先级高于 .env 文件"""
        env_file = tmp_path / ".env"
        env_file.write_text("REPLICATE_API_TOKEN=r8_from_file\n", encoding="utf-8")
        with patch.dict(os.environ, {"REPLICATE_API_TOKEN": "r8_from_env"}, clear=False):
            assert get_replicate_token(tmp_path) == "r8_from_env"

    def test_from_env_file(self, tmp_path):
        """从 .env 文件读取"""
        env_file = tmp_path / ".env"
        env_file.write_text("REPLICATE_API_TOKEN=r8_from_file\n", encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            # 清除可能存在的 REPLICATE_API_TOKEN
            os.environ.pop("REPLICATE_API_TOKEN", None)
            assert get_replicate_token(tmp_path) == "r8_from_file"

    def test_empty_token_returns_none(self, tmp_path):
        """空 token 返回 None"""
        env_file = tmp_path / ".env"
        env_file.write_text("REPLICATE_API_TOKEN=\n", encoding="utf-8")
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("REPLICATE_API_TOKEN", None)
            assert get_replicate_token(tmp_path) is None

    def test_missing_env_returns_none(self):
        """无配置时返回 None"""
        with patch.dict(os.environ, {}, clear=True):
            os.environ.pop("REPLICATE_API_TOKEN", None)
            # 使用不存在的目录，避免读取到项目 .env
            assert get_replicate_token(Path("/nonexistent/path/12345")) is None
