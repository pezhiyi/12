# 快乐罐罐-樱花粉 

> 快乐罐罐-樱花粉  - 支持 1 主体

## 目录结构

```
快乐罐罐-樱花粉 /
├── config.json                    # 主配置文件
├── backgrounds/                   # 背景素材
├── elements/
│   ├── decorations/              # 装饰元素
│   ├── effects/                  # 特效
│   ├── frames/                   # 边框
│   └── masks/                    # 蒙版
├── references/
│   ├── references.json           # 参考图索引
│   └── single_example.png
├── text/
│   └── presets.json              # 文字预设
└── variants/
    └── single.json            # 单主体变体
```

## 模板信息

| 属性 | 值 |
|------|-----|
| 商品类型 | 地毯 |
| 通用名称 | 无 |
| 分类 | pet_customization |
| 子分类 | square_portrait |
| 模板类型 | general |
| 设计风格 | 清新可爱 |
| 主体类型 | pet |
| 画布尺寸 | 1536 × 1536 |
| 画布形状 | square |
| 支持主体数 | 1 |

## 使用方式

1. **加载配置**: 读取 `config.json` 获取基础配置
2. **选择变体**: 根据主体数量加载对应的 `variants/*.json`
3. **查看参考**: 查看 `references/` 目录中的参考图
4. **执行流程**: 按照 pipeline 步骤处理图片
5. **验证输出**: 对比参考图确认效果
