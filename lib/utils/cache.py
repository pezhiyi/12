#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
智能缓存系统

基于图片内容 hash 缓存抠图结果，避免重复 API 调用。

使用示例:
    from lib.utils.cache import ExtractionCache
    
    cache = ExtractionCache()
    
    # 尝试获取缓存
    cached = cache.get(image_path, model="birefnet")
    if cached:
        print(f"缓存命中: {cached}")
    else:
        # 执行抠图
        result = do_extraction(image_path)
        # 存入缓存
        cache.put(image_path, result, model="birefnet")
"""

import sys
import hashlib
import shutil
import json
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import logging

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class ExtractionCache:
    """
    抠图结果缓存
    
    基于图片内容 hash，避免重复 API 调用。
    
    Features:
    - 内容寻址：基于文件内容 hash，相同图片自动去重
    - TTL 过期：支持缓存过期时间
    - 自动清理：定期清理过期缓存
    - 统计信息：命中率统计
    """
    
    def __init__(
        self,
        cache_dir: Optional[Path] = None,
        ttl_days: int = 7,
        max_size_mb: int = 500,
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化缓存
        
        Args:
            cache_dir: 缓存目录
            ttl_days: 缓存有效期（天）
            max_size_mb: 最大缓存大小（MB）
            logger: 日志记录器
        """
        self.cache_dir = Path(cache_dir) if cache_dir else Path("data/cache/extraction")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        self.ttl = timedelta(days=ttl_days)
        self.max_size_bytes = max_size_mb * 1024 * 1024
        self.logger = logger or logging.getLogger(__name__)
        
        self.index_file = self.cache_dir / "index.json"
        self.stats_file = self.cache_dir / "stats.json"
        
        self._index = self._load_index()
        self._stats = self._load_stats()
    
    def get(
        self,
        image_path: Path,
        model: str = "birefnet",
        params_hash: Optional[str] = None
    ) -> Optional[Path]:
        """
        获取缓存的抠图结果
        
        Args:
            image_path: 原图路径
            model: 使用的模型
            params_hash: 参数 hash（可选，用于区分不同参数）
            
        Returns:
            缓存的抠图结果路径，如果不存在或过期则返回 None
        """
        if isinstance(image_path, str):
            image_path = Path(image_path)
        
        if not image_path.exists():
            return None
        
        cache_key = self._make_key(image_path, model, params_hash)
        
        if cache_key not in self._index:
            self._record_miss()
            return None
        
        entry = self._index[cache_key]
        
        # 检查是否过期
        cached_at = datetime.fromisoformat(entry["cached_at"])
        if datetime.now() - cached_at > self.ttl:
            self._remove(cache_key)
            self._record_miss()
            return None
        
        # 检查文件是否存在
        cached_path = Path(entry["path"])
        if not cached_path.exists():
            self._remove(cache_key)
            self._record_miss()
            return None
        
        self._record_hit()
        self.logger.debug(f"缓存命中: {cache_key}")
        
        return cached_path
    
    def put(
        self,
        image_path: Path,
        result_path: Path,
        model: str = "birefnet",
        params_hash: Optional[str] = None,
        metadata: Optional[Dict] = None
    ) -> Path:
        """
        存入缓存
        
        Args:
            image_path: 原图路径
            result_path: 抠图结果路径
            model: 使用的模型
            params_hash: 参数 hash
            metadata: 额外元数据
            
        Returns:
            缓存文件路径
        """
        if isinstance(image_path, str):
            image_path = Path(image_path)
        if isinstance(result_path, str):
            result_path = Path(result_path)
        
        cache_key = self._make_key(image_path, model, params_hash)
        
        # 复制结果到缓存目录
        cached_path = self.cache_dir / f"{cache_key}.png"
        shutil.copy(result_path, cached_path)
        
        # 更新索引
        self._index[cache_key] = {
            "original": str(image_path),
            "original_name": image_path.name,
            "path": str(cached_path),
            "model": model,
            "params_hash": params_hash,
            "cached_at": datetime.now().isoformat(),
            "file_size": cached_path.stat().st_size,
            "metadata": metadata or {}
        }
        self._save_index()
        
        self.logger.debug(f"缓存存入: {cache_key}")
        
        # 检查是否需要清理
        self._maybe_cleanup()
        
        return cached_path
    
    def has(
        self,
        image_path: Path,
        model: str = "birefnet",
        params_hash: Optional[str] = None
    ) -> bool:
        """检查是否有缓存"""
        return self.get(image_path, model, params_hash) is not None
    
    def invalidate(
        self,
        image_path: Path,
        model: str = "birefnet",
        params_hash: Optional[str] = None
    ):
        """使缓存失效"""
        if isinstance(image_path, str):
            image_path = Path(image_path)
        
        cache_key = self._make_key(image_path, model, params_hash)
        self._remove(cache_key)
    
    def clear(self):
        """清空所有缓存"""
        for key in list(self._index.keys()):
            self._remove(key)
        
        self._stats = {"hits": 0, "misses": 0, "created_at": datetime.now().isoformat()}
        self._save_stats()
        
        self.logger.info("缓存已清空")
    
    def cleanup_expired(self) -> int:
        """
        清理过期缓存
        
        Returns:
            清理的条目数
        """
        now = datetime.now()
        expired_keys = []
        
        for key, entry in self._index.items():
            cached_at = datetime.fromisoformat(entry["cached_at"])
            if now - cached_at > self.ttl:
                expired_keys.append(key)
        
        for key in expired_keys:
            self._remove(key)
        
        if expired_keys:
            self.logger.info(f"清理过期缓存: {len(expired_keys)} 条")
        
        return len(expired_keys)
    
    def cleanup_to_size(self, target_size_mb: Optional[int] = None) -> int:
        """
        清理缓存到指定大小
        
        按 LRU 策略清理最旧的缓存
        
        Args:
            target_size_mb: 目标大小（MB），默认为 max_size 的 80%
            
        Returns:
            清理的条目数
        """
        target_bytes = (target_size_mb * 1024 * 1024) if target_size_mb else int(self.max_size_bytes * 0.8)
        
        current_size = self._get_total_size()
        if current_size <= target_bytes:
            return 0
        
        # 按时间排序，最旧的在前
        sorted_entries = sorted(
            self._index.items(),
            key=lambda x: x[1]["cached_at"]
        )
        
        removed_count = 0
        for key, entry in sorted_entries:
            if current_size <= target_bytes:
                break
            
            file_size = entry.get("file_size", 0)
            self._remove(key)
            current_size -= file_size
            removed_count += 1
        
        if removed_count:
            self.logger.info(f"LRU 清理缓存: {removed_count} 条")
        
        return removed_count
    
    def get_stats(self) -> Dict[str, Any]:
        """获取缓存统计信息"""
        hits = self._stats.get("hits", 0)
        misses = self._stats.get("misses", 0)
        total = hits + misses
        
        return {
            "hits": hits,
            "misses": misses,
            "hit_rate": hits / total if total > 0 else 0,
            "total_entries": len(self._index),
            "total_size_mb": self._get_total_size() / (1024 * 1024),
            "max_size_mb": self.max_size_bytes / (1024 * 1024),
            "cache_dir": str(self.cache_dir),
            "ttl_days": self.ttl.days
        }
    
    def _make_key(
        self,
        image_path: Path,
        model: str,
        params_hash: Optional[str] = None
    ) -> str:
        """生成缓存 key"""
        # 基于文件内容 hash
        with open(image_path, "rb") as f:
            content_hash = hashlib.md5(f.read()).hexdigest()
        
        if params_hash:
            return f"{content_hash}_{model}_{params_hash}"
        return f"{content_hash}_{model}"
    
    def _load_index(self) -> Dict:
        """加载索引"""
        if self.index_file.exists():
            try:
                return json.loads(self.index_file.read_text(encoding="utf-8"))
            except Exception:
                return {}
        return {}
    
    def _save_index(self):
        """保存索引"""
        self.index_file.write_text(
            json.dumps(self._index, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
    
    def _load_stats(self) -> Dict:
        """加载统计"""
        if self.stats_file.exists():
            try:
                return json.loads(self.stats_file.read_text(encoding="utf-8"))
            except Exception:
                pass
        return {"hits": 0, "misses": 0, "created_at": datetime.now().isoformat()}
    
    def _save_stats(self):
        """保存统计"""
        self.stats_file.write_text(
            json.dumps(self._stats, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )
    
    def _remove(self, key: str):
        """移除缓存条目"""
        if key in self._index:
            cached_path = Path(self._index[key]["path"])
            if cached_path.exists():
                try:
                    cached_path.unlink()
                except Exception as e:
                    self.logger.warning(f"删除缓存文件失败: {e}")
            del self._index[key]
            self._save_index()
    
    def _get_total_size(self) -> int:
        """获取缓存总大小"""
        return sum(
            entry.get("file_size", 0)
            for entry in self._index.values()
        )
    
    def _record_hit(self):
        """记录命中"""
        self._stats["hits"] = self._stats.get("hits", 0) + 1
        self._save_stats()
    
    def _record_miss(self):
        """记录未命中"""
        self._stats["misses"] = self._stats.get("misses", 0) + 1
        self._save_stats()
    
    def _maybe_cleanup(self):
        """检查是否需要清理"""
        if self._get_total_size() > self.max_size_bytes:
            self.cleanup_to_size()


class CachedExtractor:
    """
    带缓存的抠图器
    
    自动查找缓存，未命中时执行抠图并缓存结果
    """
    
    def __init__(
        self,
        cache: Optional[ExtractionCache] = None,
        cache_dir: Optional[Path] = None
    ):
        """
        初始化
        
        Args:
            cache: 缓存实例
            cache_dir: 缓存目录（如果不提供 cache）
        """
        self.cache = cache or ExtractionCache(cache_dir)
    
    def extract(
        self,
        image_path: Path,
        model: str = "birefnet",
        output_path: Optional[Path] = None,
        force: bool = False,
        **kwargs
    ) -> Path:
        """
        抠图（带缓存）
        
        Args:
            image_path: 原图路径
            model: 抠图模型
            output_path: 输出路径
            force: 强制重新抠图（忽略缓存）
            
        Returns:
            抠图结果路径
        """
        if isinstance(image_path, str):
            image_path = Path(image_path)
        
        # 尝试获取缓存
        if not force:
            cached = self.cache.get(image_path, model)
            if cached:
                # 如果指定了 output_path，复制到目标位置
                if output_path:
                    output_path = Path(output_path)
                    output_path.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy(cached, output_path)
                    return output_path
                return cached
        
        # 执行抠图
        from lib.api.replicate_client import ReplicateClient
        
        client = ReplicateClient()
        
        if not output_path:
            output_path = image_path.parent / f"{image_path.stem}_extracted.png"
        else:
            output_path = Path(output_path)
        
        result = client.run_extraction(str(image_path), model=model, output_path=str(output_path), **kwargs)
        
        # 存入缓存
        self.cache.put(image_path, Path(result), model)
        
        return Path(result)


# ============================================================
# 命令行接口
# ============================================================

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="抠图缓存管理")
    parser.add_argument("--action", type=str, choices=["stats", "cleanup", "clear"],
                       default="stats", help="操作类型")
    parser.add_argument("--cache-dir", type=str, help="缓存目录")
    
    args = parser.parse_args()
    
    cache_dir = Path(args.cache_dir) if args.cache_dir else None
    cache = ExtractionCache(cache_dir)
    
    if args.action == "stats":
        stats = cache.get_stats()
        print("缓存统计：")
        print(f"  命中次数: {stats['hits']}")
        print(f"  未命中次数: {stats['misses']}")
        print(f"  命中率: {stats['hit_rate']:.2%}")
        print(f"  缓存条目: {stats['total_entries']}")
        print(f"  缓存大小: {stats['total_size_mb']:.2f} MB / {stats['max_size_mb']:.0f} MB")
        print(f"  缓存目录: {stats['cache_dir']}")
    
    elif args.action == "cleanup":
        expired = cache.cleanup_expired()
        lru = cache.cleanup_to_size()
        print(f"清理完成: 过期 {expired} 条, LRU {lru} 条")
    
    elif args.action == "clear":
        cache.clear()
        print("缓存已清空")
