# Interactive Courseware Generator

把「拖滑杆探索 + 先猜后验 + 自测题」的互动课件做成可复用的生成器：
写一份 JSON 配置，生成一个零依赖、离线可开的单文件 HTML 课件。

## 为什么

互动仿真对理科学习的证据很扎实（PhET 元分析效应量 d≈0.83），
但现成仿真不贴合国内教材进度和语言。这个生成器让老师/家长
用配置就能产出贴合自己章节的探索器课件：一次只改一个变量、
先预测再验证、最后自测——而不是把答案直接喂给孩子。

## 快速开始

```bash
python3 generate.py examples/lever.json -o lever.html
# 用浏览器打开 lever.html 即可，无需联网、无需安装任何包
```

## 配置格式

见 `examples/lever.json`：标题、说明、滑杆变量（名称/范围/单位）、
计算公式（JavaScript 表达式）、读数区、自测题与答案。

## 示例

- `examples/lever.html` — 杠杆原理探索器（初二物理，可直接打开试玩）
- `examples/ohm.html` — 欧姆定律探索器：拖动电压/电阻滑杆，读电流与电功率
- `examples/lens.html` — 凸透镜成像探索器：拖动物距/焦距滑杆，读像距与放大率

每个示例都是 `examples/<名字>.json`（配置）配 `examples/<名字>.html`（生成结果），
直接用浏览器打开 HTML 即可离线试玩。改配置后重新生成：

```bash
python3 generate.py examples/ohm.json -o examples/ohm.html
```

## 测试

只用 Python 标准库的 `unittest`，无需安装任何依赖：

```bash
python3 -m unittest discover tests
```

覆盖正常生成、必填字段缺失、滑杆 min/max/step 校验、公式与读数嵌入、
异常输入（文件不存在、JSON 错误、公式为空）的报错，以及示例 HTML 与生成器输出一致。

## 设计原则

1. **先猜后验**：每个课件带「想一想」，答案默认折叠。
2. **单变量探索**：滑杆一次改一个量，看结果怎么变。
3. **零依赖离线**：单文件 HTML，教室电脑、平板都能开。
4. **不收集数据**：无联网、无追踪、无账号。

## License

MIT
