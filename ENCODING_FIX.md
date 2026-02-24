# Windows PowerShell 中文编码问题解决方案

## 问题描述

在 Windows PowerShell 环境下，通过命令行参数传递中文时，会出现编码乱码问题：

```powershell
python orchestrate.py --session-id 02323 --text "小猫"
# 实际接收到：娴嬭瘯涓枃 或 测试�\ue15f��
```

### 根本原因

1. **PowerShell 默认编码是 GB2312/GBK (CodePage 936)**
2. **Python argparse 期望 UTF-8 编码**
3. **编码转换过程中数据损坏**，无法通过简单的编码转换修复

## ✅ 推荐解决方案：Base64 编码

所有脚本现在支持 `--xxx-b64` 参数，使用 Base64 编码传递中文，**100% 可靠**。

### 使用方法

#### 1. orchestrate.py - 使用 `--text-b64`

```powershell
# PowerShell 中编码
$text = "小花花"
$bytes = [System.Text.Encoding]::UTF8.GetBytes($text)
$base64 = [Convert]::ToBase64String($bytes)

# 调用命令
python .cursor/skills/design-orchestrator/scripts/orchestrate.py `
  --session-id 02323 `
  --template fresh_blue_pink `
  --input pet.png `
  --text-b64 $base64
```

#### 2. edit.py - 使用 `--prompt-b64`

```powershell
$prompt = "换白色背景，添加文字'小花'"
$bytes = [System.Text.Encoding]::UTF8.GetBytes($prompt)
$base64 = [Convert]::ToBase64String($bytes)

python .cursor/skills/image-generator/scripts/edit.py `
  --input photo.png `
  --prompt-b64 $base64
```

#### 3. generate.py - 使用 `--prompt-b64`

```powershell
$prompt = "一只可爱的柯基犬"
$bytes = [System.Text.Encoding]::UTF8.GetBytes($prompt)
$base64 = [Convert]::ToBase64String($bytes)

python .cursor/skills/image-generator/scripts/generate.py `
  --prompt-b64 $base64
```

#### 4. analyze.py - 使用 `--checklist-b64`

```powershell
$checklist = "主体完整,抠图干净,位置正确"
$bytes = [System.Text.Encoding]::UTF8.GetBytes($checklist)
$base64 = [Convert]::ToBase64String($bytes)

python .cursor/skills/visual-analyzer/scripts/analyze.py `
  --mode final_check `
  --image output/final.png `
  --checklist-b64 $base64
```

### 常用中文的 Base64 编码（快速参考）

| 中文 | Base64 |
|------|--------|
| 小花 | 5bCP6Iqx |
| 小花花 | 5bCP6Iqx6Iqx |
| 测试中文 | 5rWL6K+V5Lit5paH |
| 换白色背景 | 5o2i55m96Imy6IOM5pmv |

### 生成 Base64 编码

```powershell
# PowerShell 函数（可加入 profile）
function ConvertTo-Base64UTF8($text) {
    $bytes = [System.Text.Encoding]::UTF8.GetBytes($text)
    return [Convert]::ToBase64String($bytes)
}

# 使用
$b64 = ConvertTo-Base64UTF8 "小花花"
python script.py --text-b64 $b64
```

```python
# Python 中生成（用于测试）
from lib.utils.encoding import encode_text_to_base64
print(encode_text_to_base64("小花花"))  # 输出: 5bCP6Iqx6Iqx
```

## 🔧 技术实现

### 工具函数

`lib/utils/encoding.py` 提供以下函数：

```python
from lib.utils.encoding import (
    decode_base64_text,        # 解码 Base64 文本
    encode_text_to_base64,     # 编码文本为 Base64
    get_text_with_b64_fallback # 优先使用 Base64，回退到普通文本
)
```

### 优先级规则

所有脚本的文本参数优先级：

```
--xxx-b64 (Base64) > --xxx (普通文本) > 配置文件 > 默认值
```

## 📋 支持 Base64 的参数列表

| 脚本 | 普通参数 | Base64 参数 |
|------|---------|------------|
| orchestrate.py | `--text` | `--text-b64` |
| edit.py | `--prompt` | `--prompt-b64` |
| generate.py | `--prompt` | `--prompt-b64` |
| analyze.py | `--checklist` | `--checklist-b64` |

## ⚠️ 旧方案（不再推荐）

### 配置文件方式

仍然支持，但 Base64 更简洁：

```powershell
# 创建配置文件
'{"text": "小花花"}' | Out-File -Encoding UTF8 params.json
python orchestrate.py --params-file params.json
```

### 设置 PowerShell 编码

不可靠，不推荐：

```powershell
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
# 仍然可能失败
```

---

**最后更新**: 2026-02-07
**状态**: ✅ 已修复（推荐使用 Base64 编码）
