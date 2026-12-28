# AI Ads Planner

[English](README.md) · **繁體中文** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md)

**第一次投 ChatGPT 廣告，要多賣幾筆才回本？**

告訴 AI 你賣什麼、準備花多少錢、每筆訂單能留下多少。它會寫出兩組廣告，算出回本門檻，再告訴你第一步值得測什麼。

## 用自己的生意試試

用 Claude Code 或 Codex 開啟這個資料夾，準備好 **Python 3.10 以上版本**，直接說出需求。

> 我在台灣賣可以維修的通勤包，廣告預算三萬元。每筆訂單扣掉變動成本剩六百元，沒有其他費用。幫我寫兩組 ChatGPT 廣告，看看值不值得投。

### 你會拿到的答案

**全額花完，得多賣 50 筆才回本。** 先保留三萬元，確認一筆付款能正確追蹤，再訂第一輪試投上限。

| 買家在問什麼 | 可以試的標題 | 商品頁要接著回答 |
|---|---|---|
| 每天通勤，哪款包能用久一點？ | 可以維修的通勤包 | 哪些零件能修、怎麼送修 |
| 拉鍊壞了，該換包嗎？ | 該換通勤包了嗎？ | 款式差異與維修選項 |

**為什麼先等等？** 範例收錄 214 筆公開報告，其中 9 筆同時提供每次點擊成本與訂單轉換率，沒有一筆來自台灣電商。這時最值得做的，是用一筆有上限的測試找出自己的獲客成本。

## 自己跑一次試算

```sh
python -B -X utf8 skills/lslabs-ai-ads-planner/scripts/strategy.py skills/lslabs-ai-ads-planner/examples/shop.json --offline --out trial
```

看 `trial/plan.txt` 讀決策，將 `trial/share.md` 的案例統計交給同事。移除 `--offline` 就會先查最新資料。

## 收到第一批訂單後

告訴 AI 已花金額、費用和結算後的訂單數，請它重算還差幾單，以及何時該停。

[試算方式](skills/lslabs-ai-ads-planner/strategy.md) · [公開資料](DATA.md) · [更多範例](EXAMPLES.md) · [參與開發](CONTRIBUTING.md) · [MIT](LICENSE) · [LS-Labs](https://lslabs.tw/)
