#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
并行抠图处理模块

多主体时并行调用 API，减少总等待时间。

使用示例:
    from lib.image.parallel_extraction import ParallelExtractor
    
    extractor = ParallelExtractor(max_workers=4)
    
    # 同步方式
    results = extractor.extract_sync(images, model="birefnet")
    
    # 异步方式
    results = await extractor.extract_async(images, model="birefnet")
"""

import sys
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import List, Dict, Any, Optional, Callable
from datetime import datetime
import logging

# 确保 Windows 下 UTF-8 编码
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class ExtractionError(Exception):
    """抠图错误"""
    pass


class ParallelExtractor:
    """
    并行抠图处理器
    
    多主体时并行调用 API，减少总等待时间。
    支持进度回调、错误处理和部分失败恢复。
    
    Features:
    - 并行执行：使用 ThreadPoolExecutor 并行调用 API
    - 进度追踪：支持进度回调函数
    - 错误恢复：单个失败不影响其他任务
    - 结果排序：保证结果顺序与输入一致
    """
    
    def __init__(
        self,
        max_workers: int = 4,
        logger: Optional[logging.Logger] = None
    ):
        """
        初始化并行抠图处理器
        
        Args:
            max_workers: 最大并行数（建议 2-4，避免 API 限流）
            logger: 日志记录器
        """
        self.max_workers = max_workers
        self.executor = ThreadPoolExecutor(max_workers=max_workers)
        self.logger = logger or logging.getLogger(__name__)
    
    def extract_sync(
        self,
        images: List[Path],
        model: str = "birefnet",
        output_dir: Optional[Path] = None,
        on_progress: Optional[Callable[[int, int, str], None]] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        同步并行抠取多个图片
        
        Args:
            images: 图片路径列表
            model: 抠图模型 (birefnet/rembg)
            output_dir: 输出目录
            on_progress: 进度回调 (completed, total, current_file)
            **kwargs: 传递给抠图函数的额外参数
            
        Returns:
            结果列表，每个元素包含 {index, input, output, success, error}
        """
        if not images:
            return []
        
        total = len(images)
        results = [None] * total  # 预分配结果列表，保证顺序
        completed_count = 0
        
        self.logger.info(f"开始并行抠图: {total} 张图片, max_workers={self.max_workers}")
        start_time = datetime.now()
        
        # 提交所有任务
        future_to_index = {}
        for i, image in enumerate(images):
            future = self.executor.submit(
                self._extract_single,
                image,
                model,
                output_dir,
                i,
                kwargs
            )
            future_to_index[future] = i
        
        # 收集结果
        for future in as_completed(future_to_index):
            index = future_to_index[future]
            
            try:
                result = future.result()
                results[index] = result
            except Exception as e:
                results[index] = {
                    "index": index,
                    "input": str(images[index]),
                    "output": None,
                    "success": False,
                    "error": str(e)
                }
                self.logger.error(f"抠图失败 [{index}]: {e}")
            
            completed_count += 1
            
            if on_progress:
                on_progress(completed_count, total, str(images[index]))
        
        elapsed = (datetime.now() - start_time).total_seconds()
        success_count = sum(1 for r in results if r and r.get("success"))
        
        self.logger.info(
            f"并行抠图完成: {success_count}/{total} 成功, "
            f"耗时 {elapsed:.2f}s, "
            f"平均 {elapsed/total:.2f}s/张"
        )
        
        return results
    
    async def extract_async(
        self,
        images: List[Path],
        model: str = "birefnet",
        output_dir: Optional[Path] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        异步并行抠取多个图片
        
        Args:
            images: 图片路径列表
            model: 抠图模型
            output_dir: 输出目录
            
        Returns:
            结果列表
        """
        if not images:
            return []
        
        loop = asyncio.get_event_loop()
        
        tasks = [
            loop.run_in_executor(
                self.executor,
                self._extract_single,
                image,
                model,
                output_dir,
                i,
                kwargs
            )
            for i, image in enumerate(images)
        ]
        
        results = await asyncio.gather(*tasks, return_exceptions=True)
        
        # 处理异常
        processed_results = []
        for i, result in enumerate(results):
            if isinstance(result, Exception):
                processed_results.append({
                    "index": i,
                    "input": str(images[i]),
                    "output": None,
                    "success": False,
                    "error": str(result)
                })
            else:
                processed_results.append(result)
        
        return processed_results
    
    def _extract_single(
        self,
        image: Path,
        model: str,
        output_dir: Optional[Path],
        index: int,
        kwargs: dict
    ) -> Dict[str, Any]:
        """
        单张图片抠图
        
        Args:
            image: 图片路径
            model: 抠图模型
            output_dir: 输出目录
            index: 图片索引
            kwargs: 额外参数
            
        Returns:
            结果字典
        """
        from lib.api.replicate_client import ReplicateClient
        
        if isinstance(image, str):
            image = Path(image)
        
        self.logger.debug(f"开始抠图 [{index}]: {image.name}")
        
        try:
            client = ReplicateClient()
            
            # 确定输出路径
            if output_dir:
                output_dir = Path(output_dir)
                output_dir.mkdir(parents=True, exist_ok=True)
                output_path = output_dir / f"{image.stem}_extracted.png"
            else:
                output_path = image.parent / f"{image.stem}_extracted.png"
            
            # 调用抠图
            result_path = client.run_extraction(
                str(image),
                model=model,
                output_path=str(output_path),
                **kwargs
            )
            
            self.logger.debug(f"抠图完成 [{index}]: {result_path}")
            
            return {
                "index": index,
                "input": str(image),
                "output": str(result_path),
                "success": True,
                "error": None
            }
            
        except Exception as e:
            self.logger.error(f"抠图失败 [{index}] {image.name}: {e}")
            return {
                "index": index,
                "input": str(image),
                "output": None,
                "success": False,
                "error": str(e)
            }
    
    def extract_with_retry(
        self,
        images: List[Path],
        model: str = "birefnet",
        fallback_model: str = "rembg",
        max_retries: int = 2,
        output_dir: Optional[Path] = None,
        **kwargs
    ) -> List[Dict[str, Any]]:
        """
        带重试的并行抠图
        
        失败的图片会使用备选模型重试
        
        Args:
            images: 图片路径列表
            model: 主抠图模型
            fallback_model: 备选模型
            max_retries: 最大重试次数
            output_dir: 输出目录
            
        Returns:
            结果列表
        """
        # 第一轮：使用主模型
        results = self.extract_sync(images, model=model, output_dir=output_dir, **kwargs)
        
        # 找出失败的
        failed_indices = [
            r["index"] for r in results 
            if not r.get("success")
        ]
        
        if not failed_indices:
            return results
        
        self.logger.info(f"第一轮有 {len(failed_indices)} 张失败，使用备选模型重试")
        
        # 第二轮：使用备选模型重试失败的
        failed_images = [images[i] for i in failed_indices]
        retry_results = self.extract_sync(
            failed_images, 
            model=fallback_model, 
            output_dir=output_dir,
            **kwargs
        )
        
        # 更新结果
        for retry_result in retry_results:
            original_index = failed_indices[retry_result["index"]]
            retry_result["index"] = original_index
            retry_result["retried"] = True
            retry_result["retry_model"] = fallback_model
            results[original_index] = retry_result
        
        return results
    
    def shutdown(self):
        """关闭执行器"""
        self.executor.shutdown(wait=True)
    
    def __enter__(self):
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.shutdown()


def extract_multiple(
    images: List[Path],
    model: str = "birefnet",
    max_workers: int = 4,
    **kwargs
) -> List[Dict[str, Any]]:
    """
    便捷函数：并行抠取多个图片
    
    Args:
        images: 图片路径列表
        model: 抠图模型
        max_workers: 最大并行数
        
    Returns:
        结果列表
    """
    with ParallelExtractor(max_workers=max_workers) as extractor:
        return extractor.extract_sync(images, model=model, **kwargs)


# ============================================================
# 命令行接口
# ============================================================

if __name__ == "__main__":
    import argparse
    import json
    
    parser = argparse.ArgumentParser(description="并行抠图处理")
    parser.add_argument("--images", type=str, nargs="+", required=True, help="图片路径列表")
    parser.add_argument("--model", type=str, default="birefnet", help="抠图模型")
    parser.add_argument("--output-dir", type=str, help="输出目录")
    parser.add_argument("--max-workers", type=int, default=4, help="最大并行数")
    parser.add_argument("--with-retry", action="store_true", help="启用失败重试")
    
    args = parser.parse_args()
    
    # 设置日志
    logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
    
    images = [Path(p) for p in args.images]
    output_dir = Path(args.output_dir) if args.output_dir else None
    
    def progress_callback(completed, total, current):
        print(f"进度: {completed}/{total} - {current}")
    
    with ParallelExtractor(max_workers=args.max_workers) as extractor:
        if args.with_retry:
            results = extractor.extract_with_retry(
                images,
                model=args.model,
                output_dir=output_dir
            )
        else:
            results = extractor.extract_sync(
                images,
                model=args.model,
                output_dir=output_dir,
                on_progress=progress_callback
            )
    
    print(json.dumps(results, indent=2, ensure_ascii=False))
