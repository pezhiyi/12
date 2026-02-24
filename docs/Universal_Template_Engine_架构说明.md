# Universal Template Engine 架构说明

> Composer 1.5 · Rule-driven / Schema-driven / Skill-based

## 一、总体架构

```
Universal Template Engine
├── TemplateImportSkill       # 模板导入
├── TemplateRegistrySkill     # 注册表管理
├── TemplateValidationSkill   # Schema 校验
├── ResourceNormalizationSkill # 资源尺寸归一化
├── LayerRenderingSkill      # 统一图层渲染
└── TemplateExecutionSkill   # 唯一执行入口
```

## 二、核心文件

| 文件 | 职责 |
|------|------|
| `engine/template_schema.json` | Layer 统一结构定义 |
| `engine/template_registry.json` | 模板注册表 |
| `engine/template_migrator.py` | 旧格式 → 统一 layers[] 迁移 |
| `engine/template_validator.py` | Schema 校验 |
| `engine/resource_normalizer.py` | 资源尺寸归一化 |
| `engine/layer_renderer.py` | 统一 Layer 渲染 |
| `engine/template_executor.py` | 执行入口 |
| `engine/template_import_orchestrator.py` | 导入流程编排 |

## 三、统一 Layer 数据结构

```json
{
  "layers": [
    {
      "id": "layer_id",
      "type": "background | subject | frame | decoration | effect | overlay",
      "path": "relative/path.png",
      "anchor": [0.5, 0.5],
      "scale": 0.5,
      "max_canvas_ratio": 1.0,
      "z_index": 3,
      "fit_mode": "contain | cover | none",
      "constraints": { "safe_area": true }
    }
  ]
}
```

禁止 `decorations: []`，必须统一为 `layers: []`。

## 四、禁止硬编码规则

- ❌ 不允许 `if template_id == ...`
- ❌ 不允许 `if "frame" in config`
- ❌ 不允许默认 anchor / scale
- ❌ 不允许写死 layers.order
- ❌ 不允许跳过 Schema 校验

## 五、Skill 目录

```
.cursor/skills/
├── template-import/       # 已升级 v3.0
├── template-validation/   # 新增
├── template-registry/     # 新增
├── resource-normalization/ # 新增
├── layer-rendering/       # 新增
└── template-execution/    # 新增
```

## 六、验收标准

- [x] 任意模板导入不会出现资源爆炸
- [x] 任意模板装饰数量不同都可运行
- [x] 任意 layer 类型均统一处理
- [x] 不修改代码即可新增模板
