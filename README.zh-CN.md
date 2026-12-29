# AI Ads Planner

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md)

**你的市场有多少 ChatGPT 广告案例可以参考？** 先看[公开数据](skills/lslabs-ai-ads-planner/data/cases.json)，再用自己的成本和已结算订单，算一算还差几笔才能回本。

2026-12-25 的快照收录了 **214 份报告，来自 173 个来源网址**。只有 **9 份**同时给出了点击成本和按点击计算的订单转化率。7 份为零，有成交的 2 份都缺少花费数据。9 份中有 6 份电商案例，没有台湾电商案例。这些样本无法预测你的回报。[查看统计口径和来源](DATA.md)。

## 离线试算

解压后，在项目根目录使用 Python 3.10 及以上版本运行，无需额外安装依赖。第一行统计可比案例，第二行用虚构的台湾店铺示例生成结果，保存在新文件夹里。

```sh
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind order --paired --format summary
python skills/lslabs-ai-ads-planner/scripts/strategy.py --example --out trial
```

**示例需要新增 50 笔订单才能回本。** 预算为 30,000 新台币，每笔订单在扣除广告费前贡献 600 新台币。`trial/plan.txt` 显示 `hold`，因为投放资格、订单跟踪和试投上限还没确认。可以复制[示例](skills/lslabs-ai-ads-planner/examples/shop.json)并替换成自己的数据。`evidence.json` 包含业务数据，请保存在本地。

## 安装命令行工具

在新的虚拟环境中，从项目根目录执行第一行。安装时可能下载构建工具。后三行可以在同一环境下的任意目录运行。

```sh
python -m pip install .
lslabs-ads-cases --kind signup --format csv
lslabs-ads-plan --example
lslabs-ads-benchmark --trade shop --budget 110 --margin 100 --spent 70 --results 1
```

最后一个例子中已花费 70 美元，一笔已结算订单贡献 100 美元，**扣除广告费后贡献 30 美元**。剩余预算为 40 美元。如果花完全部 110 美元，则需要两笔订单才能回本。[费用、销售线索和止损假设](skills/lslabs-ai-ads-planner/strategy.md)。

只有规划或试算命令加上 `--live` 才会读取 LS-Labs 公开页面。程序不连接广告账户。如果需要文案，可以让 AI 助手参考 [Skill](skills/lslabs-ai-ads-planner/SKILL.md) 起草，程序检查给定的素材和数字。

**已有广告 CSV？** 解压后在本地打开[独立报表工具](tools/adsbench/index.html)，支持英文和繁体中文。[操作示例和可选的 Node 命令](EXAMPLES.md)。

[MIT 代码](LICENSE) · [CC BY 4.0 数据](DATA.md) · [隐私](SECURITY.md) · [如何贡献](CONTRIBUTING.md)
