# -*- coding: utf-8 -*-
"""lib.utils.path_helper 模块测试"""

from pathlib import Path

import pytest
from lib.utils.path_helper import PathHelper, generate_session_id, get_next_seq


class TestPathHelperGenerateSessionId:
    """PathHelper.generate_session_id 测试"""

    def test_format(self):
        """会话 ID 格式正确"""
        sid = PathHelper.generate_session_id()
        parts = sid.split("_")
        assert len(parts) == 3
        assert len(parts[0]) == 8 and parts[0].isdigit()
        assert len(parts[1]) == 6 and parts[1].isdigit()
        assert len(parts[2]) == 4
        assert all(c in "0123456789abcdef" for c in parts[2])


class TestPathHelperIsValidSessionId:
    """PathHelper.is_valid_session_id 测试"""

    def test_valid_timestamp_format(self):
        """时间戳格式有效"""
        assert PathHelper.is_valid_session_id("20260208_153042_a7b2") is True

    def test_valid_custom_id(self):
        """自定义 ID 有效"""
        assert PathHelper.is_valid_session_id("happy_can_001") is True
        assert PathHelper.is_valid_session_id("session-123") is True

    def test_invalid_format(self):
        """无效格式"""
        assert PathHelper.is_valid_session_id("") is False
        assert PathHelper.is_valid_session_id("invalid!@#") is False


class TestPathHelperInputFilename:
    """PathHelper.input_filename 测试"""

    def test_img_a_png(self):
        """生成 img_a.png"""
        assert PathHelper.input_filename("img", "a", "png") == "img_a.png"

    def test_bg_b_jpg(self):
        """生成 bg_b.jpg"""
        assert PathHelper.input_filename("bg", "b", "jpg") == "bg_b.jpg"


class TestGetNextSeq:
    """get_next_seq 测试"""

    def test_empty_dir_returns_1(self, tmp_path):
        """空目录返回 1"""
        assert get_next_seq(tmp_path, "edit") == 1

    def test_existing_increments(self, tmp_path):
        """已有文件时递增"""
        (tmp_path / "edit_001.png").write_bytes(b"x")
        assert get_next_seq(tmp_path, "edit") == 2

    def test_skips_gaps(self, tmp_path):
        """跳过空缺（取最大+1）"""
        (tmp_path / "edit_001.png").write_bytes(b"x")
        (tmp_path / "edit_003.png").write_bytes(b"x")
        assert get_next_seq(tmp_path, "edit") == 4
