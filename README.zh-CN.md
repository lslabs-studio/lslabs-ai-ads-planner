# AI Ads Planner

[English](README.md) · [繁體中文](README.zh-TW.md) · **简体中文** · [日本語](README.ja.md)

**第一次投放 ChatGPT 广告，要多卖多少单才能回本？**

告诉 AI 你卖什么、预算有多少、每单能留下多少钱。它会写出两组广告，算出回本门槛，再帮你决定先测什么。

## 用自己的生意试试

用 Claude Code 或 Codex 打开项目，准备好 **Python 3.10 或更高版本**，直接告诉它你的需求。

> 我在台湾卖可以维修的通勤包。广告预算是 3 万新台币，每单扣除变动成本后剩 600 新台币，没有其他费用。帮我写两组 ChatGPT 广告，看看值不值得投。

### 你会得到什么

**用完整笔预算，需要多卖 50 单才能回本。** 先保留预算，确认付款订单能被准确追踪，再设定第一轮测试的支出上限。

| 买家在问什么 | 可以尝试的标题 | 详情页需要回答 |
|---|---|---|
| 每天通勤，哪款包能用久一点？ | 可以维修的通勤包 | 哪些部件能修，怎么送修 |
| 拉链坏了，该换包吗？ | 该换通勤包了吗？ | 款式差异和维修选项 |

**为什么先等等？** 示例收录了 214 份公开报告，其中 9 份同时提供单次点击成本和订单转化率，没有一份来自台湾电商。下一步可以用一笔有上限的小额测试，了解自己的获客成本。

## 运行试算

```sh
python -B -X utf8 skills/lslabs-ai-ads-planner/scripts/strategy.py skills/lslabs-ai-ads-planner/examples/shop.json --offline --out trial
```

在 `trial/plan.txt` 中查看决策，用 `trial/share.md` 向同事分享案例统计。去掉 `--offline` 会先查询最新数据。

## 收到第一批订单后

把已花金额、费用和结算后的订单数交给 AI，重新计算还差多少单，以及什么时候该停。

[计算方法](skills/lslabs-ai-ads-planner/strategy.md) · [公开数据](DATA.md) · [更多示例](EXAMPLES.md) · [参与开发](CONTRIBUTING.md) · [MIT](LICENSE) · [LS-Labs](https://lslabs.tw/)
