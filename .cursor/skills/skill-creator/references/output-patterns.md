# 输出格式模式

本文档定义 Skill 脚本的标准输出格式。

## 基本原则

1. 所有输出使用 JSON 格式
2. 使用 UTF-8 编码
3. 包含 status 字段表示执行结果
4. 错误信息清晰明确

## 成功输出格式

```json
{
  "status": "success",
  "output": "path/to/result.png",
  "metrics": {
    "duration_ms": 1234,
    "key": "value"
  }
}
```

### 字段说明

| 字段 | 必需 | 说明 |
|-----|-----|------|
| status | 是 | 固定为 "success" |
| output | 视情况 | 输出文件路径 |
| metrics | 否 | 相关指标 |

## 错误输出格式

```json
{
  "status": "error",
  "error": "Error message",
  "error_code": "ERROR_CODE",
  "details": {}
}
```

### 常见错误码

| 错误码 | 说明 |
|-------|------|
| FILE_NOT_FOUND | 文件不存在 |
| INVALID_INPUT | 输入无效 |
| API_ERROR | API 调用失败 |
| VALIDATION_FAILED | 验证失败 |
| TIMEOUT | 操作超时 |

## 警告输出格式

```json
{
  "status": "warning",
  "output": "path/to/result.png",
  "warnings": [
    "Warning message 1",
    "Warning message 2"
  ]
}
```

## 进度输出格式

长时间运行的任务可输出进度信息：

```json
{
  "status": "progress",
  "step": "extraction",
  "progress": 0.5,
  "message": "Processing subject 2 of 4"
}
```

## 批量处理输出

```json
{
  "status": "success",
  "results": [
    {"input": "a.png", "output": "a_out.png", "status": "success"},
    {"input": "b.png", "output": "b_out.png", "status": "success"}
  ],
  "summary": {
    "total": 2,
    "success": 2,
    "failed": 0
  }
}
```

## 日志输出

使用标准 logger，不要直接 print 调试信息。

```python
from lib.utils.logger import get_logger

logger = get_logger(__name__)

logger.info("Processing started")
logger.warning("Low quality detected")
logger.error("Processing failed")
```

## Python 实现模板

```python
import json
import sys

def output_success(data: dict):
    """输出成功结果"""
    result = {"status": "success", **data}
    print(json.dumps(result, indent=2, ensure_ascii=False))

def output_error(message: str, code: str = None, details: dict = None):
    """输出错误结果"""
    result = {"status": "error", "error": message}
    if code:
        result["error_code"] = code
    if details:
        result["details"] = details
    print(json.dumps(result, indent=2, ensure_ascii=False))
    sys.exit(1)

def output_warning(data: dict, warnings: list):
    """输出警告结果"""
    result = {"status": "warning", "warnings": warnings, **data}
    print(json.dumps(result, indent=2, ensure_ascii=False))
```

## 命令行参数格式

使用 argparse，参数命名遵循以下规范：

- 使用 `--kebab-case` 格式
- 必需参数使用 `required=True`
- 提供有意义的 help 文本

```python
parser = argparse.ArgumentParser(description="Skill description")
parser.add_argument("--input", required=True, help="Input file path")
parser.add_argument("--output", default="output.png", help="Output file path")
parser.add_argument("--scale", type=float, default=1.0, help="Scale factor")
```
