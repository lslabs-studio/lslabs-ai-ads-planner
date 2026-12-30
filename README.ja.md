# AI Ads Planner

[English](README.md) · [繁體中文](README.zh-TW.md) · [简体中文](README.zh-CN.md) · **日本語**

**自分の市場で参考になる ChatGPT 広告の事例は何件あるか。** まず[公開データ](skills/lslabs-ai-ads-planner/data/cases.json)で確認できます。手元の費用と確定済みの注文数を使えば、費用を回収するまであと何件必要かも計算できます。

2026-12-25 時点で **173 の URL から 214 件の報告**を収録しています。クリック単価と、クリック数を分母とする注文率がそろうのは **9 件**。7 件は注文率がゼロで、注文のあった 2 件には広告費の記載がありません。9 件のうち 6 件は EC ですが、台湾の EC 事例は 0 件です。この標本から自社の成果は予測できません。[集計方法と出典](DATA.md)。

## オフラインで試す

ZIP を展開し、プロジェクト直下で Python 3.10 以上を使います。標準ライブラリだけで動きます。1 行目で比較できる事例を集計し、2 行目で架空の台湾の店舗を例に新しいフォルダーへ結果を保存します。

```sh
python skills/lslabs-ai-ads-planner/scripts/cases.py --kind order --paired --format summary
python skills/lslabs-ai-ads-planner/scripts/strategy.py --example --out trial
```

**費用の回収に必要な追加注文は 50 件です。** 予算は 30,000 台湾ドル、広告費を引く前の 1 件あたりの限界利益は 600 台湾ドルです。配信資格、注文計測、テスト予算の上限が未確認のため、`trial/plan.txt` の判断は `hold` です。[入力例](skills/lslabs-ai-ads-planner/examples/shop.json)をコピーして手元の数字に置き換えてください。`evidence.json` には業務データが含まれます。

## コマンドとしてインストールする

新しい仮想環境で、先頭の 1 行をプロジェクト直下から実行します。ビルド用のツールをダウンロードする場合があります。残りの 3 行は同じ仮想環境の任意のディレクトリで実行できます。

```sh
python -m pip install .
lslabs-ads-cases --kind signup --format csv
lslabs-ads-plan --example
lslabs-ads-benchmark --trade shop --budget 110 --margin 100 --spent 70 --results 1
```

最後の例では広告費が 70 米ドル、確定した注文 1 件の限界利益が 100 米ドルなので、**広告費を差し引くと 30 米ドルの黒字**です。残りの予算は 40 米ドルです。予算 110 米ドルを全額使うと、回収には 2 件が必要です。[手数料、問い合わせ件数、停止ラインの考え方](skills/lslabs-ai-ads-planner/strategy.md)。

計画や試算のコマンドで `--live` を指定した場合のみ LS-Labs の公開ページにアクセスします。広告アカウントには接続しません。広告文は必要に応じて AI アシスタントが [Skill](skills/lslabs-ai-ads-planner/SKILL.md) を参考に作成し、プログラムが入力項目と数値を確認します。

**広告レポートの CSV をお持ちなら**、展開したフォルダーから[別の集計ツール](tools/adsbench/index.html)を開けます。表示言語は英語と繁体字中国語です。[使用例と Node コマンド](EXAMPLES.md)。

[コードは MIT](LICENSE) · [データは CC BY 4.0](DATA.md) · [プライバシー](SECURITY.md) · [開発への参加](CONTRIBUTING.md)
