# -*- coding: utf-8 -*-
"""lib.utils.encoding 模块测试"""

import pytest
from lib.utils.encoding import (
    decode_base64_text,
    encode_text_to_base64,
    get_text_with_b64_fallback,
)


class TestDecodeBase64Text:
    """decode_base64_text 测试"""

    def test_decode_chinese(self):
        """解码中文 UTF-8 文本"""
        b64 = "5bCP6aO85bCP6aO8"  # 小花花
        assert decode_base64_text(b64) == "小花花"

    def test_decode_ascii(self):
        """解码 ASCII 文本"""
        b64 = encode_text_to_base64("hello")
        assert decode_base64_text(b64) == "hello"

    def test_decode_none_returns_none(self):
        """输入 None 返回 None"""
        assert decode_base64_text(None) is None

    def test_decode_invalid_raises(self):
        """无效 Base64 抛出 ValueError"""
        with pytest.raises(ValueError, match="Base64 decode failed"):
            decode_base64_text("!!!invalid!!!")

    def test_decode_empty_string(self):
        """空字符串解码"""
        b64 = encode_text_to_base64("")
        assert decode_base64_text(b64) == ""


class TestEncodeTextToBase64:
    """encode_text_to_base64 测试"""

    def test_encode_chinese(self):
        """编码中文"""
        text = "柯基小狗"
        encoded = encode_text_to_base64(text)
        assert decode_base64_text(encoded) == text

    def test_encode_roundtrip(self):
        """编码解码往返"""
        for text in ["hello", "中文", "emoji: 🐶", ""]:
            assert decode_base64_text(encode_text_to_base64(text)) == text


class TestGetTextWithB64Fallback:
    """get_text_with_b64_fallback 测试"""

    def test_prefer_b64_over_plain(self):
        """优先使用 b64_text"""
        plain = "plain"
        b64 = encode_text_to_base64("from_b64")
        assert get_text_with_b64_fallback(plain, b64) == "from_b64"

    def test_fallback_to_plain_when_no_b64(self):
        """无 b64 时使用 plain_text"""
        assert get_text_with_b64_fallback("plain_only", None) == "plain_only"

    def test_return_none_when_both_empty(self):
        """两者都为空时返回 None"""
        assert get_text_with_b64_fallback(None, None) is None

    def test_invalid_b64_falls_back_to_plain(self):
        """b64 解码失败时回退到 plain"""
        result = get_text_with_b64_fallback("fallback", "!!!invalid!!!")
        assert result == "fallback"
