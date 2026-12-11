# PromptForge AI 🔨

<!-- mcp-name: io.github.lis022892-dot/promptforge -->

**ローカルファーストの AI 動画ツールキット：絵コンテ（ストーリーボード）生成、キャラクター一貫性シート、Agent Skill 安全性チェッカー、そして MCP サーバー — 任意でマルチプロバイダー LLM 強化（Grok、OpenAI、Claude、Gemini、DeepSeek、OpenRouter、または自前の OpenAI 互換エンドポイント）に対応しました。**
API key がなくても完全オフラインで動作します。いずれかのプロバイダーの API key を追加すると、同じ絵コンテをそのプロバイダーのモデルで強化できます。どちらの場合も純粋な Python 標準ライブラリのみで、依存関係はゼロです。

一言のアイデアを、AI 動画ツールにそのまま投入できる絵コンテ表に変えます。キャラクターの定番デザインを固定してショット間でのブレを防ぎ、ついでに Agent Skill のスコア付き安全性チェックも行えます。

[English](README.md) | [中文版](README.zh.md) | **日本語版**

![CI](https://github.com/lis022892-dot/promptforge-ai/actions/workflows/ci.yml/badge.svg)
[![PyPI](https://img.shields.io/pypi/v/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![Python](https://img.shields.io/pypi/pyversions/promptforge-video)](https://pypi.org/project/promptforge-video/)
[![lis022892-dot/promptforge-ai MCP server](https://glama.ai/mcp/servers/lis022892-dot/promptforge-ai/badges/score.svg)](https://glama.ai/mcp/servers/lis022892-dot/promptforge-ai)

> **Forge シリーズの一部** — 絵コンテの後は、[ClipForge](https://github.com/lis022892-dot/clipforge) で長編動画を切り分けましょう。

## Auto：一行の入力で、制作パッケージが出力されます

**一行を入力するだけ。撮影可能で、機械チェック済みの制作パッケージが出力されます。依存関係はゼロです。**

```bash
pip install promptforge-video
promptforge auto "a boy rides a bicycle carrying a girl along the sea in Japan"
```

`auto` は一文を `./promptforge-package/` 内の完全なパッケージに変換します：

- **絵コンテ** — @C01 アイデンティティロック、開始/終了状態チェーン、50% アクションカットポイント、SNAP スナップショットチェーン付き
- **すべての継ぎ目で崩れないロック（v1.5）** — シグネチャ小道具 @P01 は構造化された状態チェーン（位置/保持者/状態：静止 → 拾う → 戻す。動かない小道具には `--prop-fixed`）を持ち、`asset_refs` はバリデーターがチェックするのと同じルールから導出されるため、ショットが参照していないアセットを名指しすることはもうありません。アクションシグネチャの力の連鎖は選択可能（`--force-sequence ground|wrist|breath|hips|custom`）で、継続（`--from-board`）はキャラクターロック、ライトリスト、小道具チェーン、シグネチャをそのまま継承し、前セグメントの最終フレームを参照画像として名指しします
- **ダンスジャンル（v1.5）** — `--genre dance --dance-style ballet|classical|kpop|latin`：振付は 8 拍の小節で数え、すべてのカットが音楽のアクセントに乗り、腰主導のダンスシグネチャ、衣装の動きのライン、力学ガードレール（完全な手足、5 本の指、逆向きの足なし、浮遊なし）付き
- **ショットごとの生成プロンプト** — 自動 lint→修復ループにより各プロンプトが **18/18** に lint チェック済み。五段階構造に加え、コンポジター用ショットカードのライト/欠陥、表情の規律（穏やかな顔、全画面の笑顔なし）、生気レイヤー（呼吸、キャッチライト、二次モーション、6 フィールドのアクションシグネチャ）、そして感情のピークショットでの**ビューティークローズアップ**
- **方言適応** — Seedance / Kling / Veo / Sora 向け（`--model`）：能力カードへの尺のスナップ、Seedance の参照ロール、Kling の 2500 文字コンパクト形式、モデルが必要とする場合は分離されたネガティブプロンプトファイル
- **データとしての編集契約**（`edit-decisions.json`）：クライマックスの 0.3–0.5s 後のカット、継ぎ目のティア、J/L サウンドブリッジ、−14 LUFS への 2 パスラウドネス、ジャンルのムードで選ばれるグレード（フレッシュ系ジャンルは中立の 6500K のまま — 黄色かぶりなし）
- **オーディオプラン**（セリフショットは若い声でネイティブ同期音声を生成）、4 段階判定付き **QC チェックリスト**、プレビュー + 1200×630 シェアカード、そしてすべてのスコアと既知の制限を記録する **MANIFEST**
- **`--style anime`** はパッケージ全体をアニメの技法に切り替えます：セルシェーディング、クリーンな線画、2 トーンの硬い影、アニメの目のハイライト
- **`promptforge voice-direct`** はセリフ 1 行を演出します（感情の弧、強調語、間、テンポ）。プロンプトに使える音声仕様と Chatterbox パラメーターを出力し、演出されたセリフは平坦に聞こえなくなります。**`promptforge voice-qc`** は生成されたテイクを測定し（半音単位のピッチ移動、間、発話速度、純標準ライブラリの WAV 解析）、複数テイクの選定用にランク付けします
- **ナラティブビートレイヤー（v1.7）**：すべての絵コンテは今や**ストーリースパイン**を持ちます — 語り直せる 1 文の物語、形（spine / story_circle / 雰囲気映画向けの kishotenketsu / single_reversal）、want / need / obstacle（または reframe）/ stakes / turn、冒頭/最終イメージのミラーペア、フック契約 — さらに McKee の価値チャージ（+|-|0）、因果リンク（therefore/but/and_then）、情報ギャップ、セットアップ/ペイオフ参照、マイクロ報酬のタイミングを持つショットごとの**ビートロール**。5 つの決定論的ルール（**N1–N5**：スパインの完全性、40–75% での価値反転を伴う単一のターン、デッドショット + ミラーチェック、フックゲート、因果とペイオフの規律）が 18 項目のプロンプト lint の隣で物語を 0–100 でスコア付けします。Error の指摘は MANIFEST で auto の納品をブロックします。生成は逆算で進み（最終イメージ + ターンが先）、2 セグメント 15 s の映画は Gap で分割され（seg1 が開き、seg2 が閉じます）、SNAP チェーンは value_charge / want_progress / open_loop を継ぎ目越しに運びます。任意のボードを **`promptforge narrative-check`** または MCP **`narrative_check`** でチェックできます
- **音声制作ガード（v1.6.2）**：**`promptforge voice-ref-qc`** はクローン前に音声クローン参照 WAV を採点します（無音、クリッピング、SNR 推定、最良の 3–15 s ウィンドウ）。ready/fixable/unusable の判定付き。演出された各セリフは構造化された**音声デザイン仕様**（年齢帯、ピッチ範囲、アクセント、感情の弧）を持ち、エンジンごとに描画されます（`voice-direct --design`）。**エンジンライセンスレジストリ**（`promptforge voice-engines`）は有償作業で非商用ウェイト（CC-BY-NC、AGPL）をブロックし、クリア済みの代替案を名指しします。MCP **`dub_plan`** は翻訳されたセリフを元のタイミングウィンドウに適合させ、テンポ判定と QC ゲートを付けます
- **制作レイヤー（v1.8）**：撮影自体にガードレールが付きます。**バックエンドレジストリ**（`promptforge backends`）はすべての生成/レンダーバックエンドを能力、方言バインディング、計画コストモデルとともに宣言します（すべての価格は根拠を明記し、プロジェクトが上書き可能）。**予算ガード**（`promptforge budget`）は絵コンテをショットごとに 1.3× のリトライバッファと低–高レンジで価格付けし、プロジェクト上限に対して estimate → reserve → reconcile を単一アクション承認閾値（デフォルト $0.50）と reserve の留保付きで強制します — 閾値超過または上限超過のアクションは読みやすい理由で拒否され、JSON 台帳は公開可能なコストラインで終わります。**パイプラインプリセット**（`promptforge pipeline`）は 5 つの制作フローをデータとして同梱します（AI 短編映画、無料ストックドキュメンタリー、ClipForge 経由の長編動画クリッピング、ポッドキャストクリップ、ローカライズ + 再吹替）。ステージごとのアーティファクト契約、人間ゲート、レビュー焦点、成功基準付きで、`pipeline validate` はお金が動く前に計画をチェックします。**アセットライセンス台帳**（`promptforge assets`）はアセットごとにプロバイダー/ライセンス/元の URL/使用を記録し、来歴が欠けている間は公開をブロックします。**セグメントチェックポイント**（`promptforge checkpoint`）はアーティファクトの SHA-256 とともにセグメントごとの状態を記録するため、失敗したショットだけが再開します — 未完了またはチェックサムが古いセグメントのみ再実行され、各最大 3 回まで。MCP：`estimate_budget`、`list_backends`、`pipeline_info`、`check_assets`、`resume_plan`。手法は OpenMontage の予算ガバナンス/パイプライン/チェックポイントの規律から適応（AGPL-3.0 — 手法を学び、コードはコピーしていません）
- **技法ライブラリ + ドライランゲート（v1.9）**：実際の制作からの 6 つの**ケースブックケース**（`promptforge cases list|show`）は、構造化された技法（カメラ / ライティング / 構図 / モーション / ガードレール / ポスト）と測定された証拠を持ちます。`--reference milk-wave-slow-motion`（または自由文）はケースを `storyboard` / `cinematic` / `shotcard` / `auto` に注入します。**コンパイルドライラン**（`promptforge dry-run`、`auto --dry-run-gate`）はすべてのバリデーター — 方言制限、18 項目 lint、静的語の禁止、連続性契約、N1–N5、必須フィールド、アセット台帳、孤立した字幕 — を 1 つのゲートとして実行します。いかなるエラーもお金が動く前に生成をブロックし、ブロックされた auto パッケージはショットプロンプトを差し控えます。アセットは型付き**レジストリ**になります（`assets register`、`assets check-refs`）：`@ID` の言及はそれに対して解決され、未登録の言及はハードエラーです。`preview --grid 6|9` はパネルごとのレビューバッジ付きで印刷可能なパネルページを描画し、ボード/マニフェスト/台帳は `_meta` トレーサビリティスタンプ（ステージ、監督レビューラウンド ≤2、承認）を持ちます。MCP：`list_cases`、`get_case`、`dry_run_check`。手法は LuoJiangYong/muse-video-skill から適応（MIT — 構造を学び、実装は自前。ケースは自社の制作から執筆）。ガードレール自体は四半期ごとに再判定されます：[mechanism retirement review](docs/mechanism-retirement-review.md) を参照してください
- **`promptforge learn`** は過去のパッケージの修復と弱点を集計してジェネレーター改善の提案にします — ツールが自らの仕事をレビューします

決定論的で完全オフラインです。同じ行は常にバイト単位で同一のファイルを生成します。実際の live + anime パッケージは [examples/auto-example/](examples/auto-example/) を参照してください。

## デモ

**[▶ ブラウザで PromptForge Studio を試す](https://lis022892-dot.github.io/promptforge-studio/)** — PromptForge のプロンプト磨きの半分を無料 Web ツールにしたものです。トラックとターゲットモデル（Seedance / Kling / Veo / Sora）を選び、大まかなアイデアを入力すると、18 項目のビフォー/アフターチェックリスト付きで撮影可能な五段階プロンプトが得られます。ブラウザ内で 100% ローカルに動作し、key もアップロードも不要です。

**[▶ デモ動画を見る（52s、1280×720）](https://github.com/lis022892-dot/promptforge-ai/blob/main/docs/demo/promptforge-demo.mp4)** — 実際の CLI の実実行で、完全オフライン、API key なし、モックなしです。動画内の出力のすべての行は、実際の実行でツールが印刷したものです：

| 時刻 | 何が起きるか |
|---|---|
| 0:04 | `promptforge storyboard "a lone swordsman in the rain at night…"` → ビート、カメラワーク、ショットごとのプロンプト、ナレーション行付きの 5 ショット絵コンテ |
| 0:17 | `promptforge cinematic … --genre epic --camera imax --self-check` → 映画グレードの五段階プロンプト（IMAX + Panavision アンカー、欠陥、呼吸のような手持ち、静かなエンディング）、セルフチェック **10/10** |
| 0:30 | `promptforge lint-prompt` → 素朴なプロンプト `"epic cinematic 4K video of a swordsman"` は **0/10**、生成されたシネマティックプロンプトは **10/10** |
| 0:42 | `promptforge storyboard … --provider auto` → key が設定されていないため、明確な通知とともにローカル生成にフォールバックします。代わりに強化するには、いずれかのプロバイダー key を設定してください（Step 4 に一覧があります） |

動画ファイルはこのリポジトリの [`docs/demo/promptforge-demo.mp4`](docs/demo/promptforge-demo.mp4) にも置かれています。

## PromptForge で作られた作品

PromptForge のプロンプトから制作された実在の映画です — 一文を入力し、絵コンテ + ショットプロンプトを出力し、Forge パイプラインで生成、編集、QC チェックしました。再生可能なクリップとワンクリックの「このプロンプトを試す」リンク付きの完全なギャラリー：**[PromptForge Studio ショーケース](https://lis022892-dot.github.io/promptforge-studio/#showcase)**。

| 映画 | 一行のアイデア | 測定された証拠 |
|---|---|---|
| ゴールデンアワーの海辺（20s） | 少年が自転車に少女を乗せてゴールデンアワーの海沿いを走る。カフェのテーブルで二人の手が触れそうになる | 50% アクションカットポイントで結合された 2 セグメント、継ぎ目の偏差 **0 フレーム**、−14.24 LUFS / TP −1.48 |
| チベットの少女ドキュメンタリー（15s、縦型） | 観察ドキュメンタリー：チベットのフィールドレコーディスト、@C01 アイデンティティロック | 頭の向き変更、うつむき、手が顔の前を横切る場面でもアイデンティティを維持。継ぎ目の偏差 **0 フレーム**、−13.92 LUFS |
| 海辺の自転車、アニメ（17.9s） | アニメの少年が自転車に少女を乗せて日本の夏の海沿いを走る | フレームチェックで正しい自転車の力学、ビューティークローズアップのフィナーレ、1920×1080 |

すべてのケースはそのプロンプト、編集決定表、QC 数値を同梱します — `promptforge auto` があなたのアイデアのために書くのと同じアーティファクトです。

## Grok との連携

PromptForge は **Grok と連携**するよう構築されています。ローカルジェネレーターが決定論的な絵コンテの骨格（ビート、カメラワーク、タイムスタンプ、プラットフォームプリセット）を生成し、任意の **Grok プロバイダー**がその骨格を [xAI API](https://docs.x.ai) 上の Grok モデルに送り、すべてのショットのビジュアルプロンプトと英語ナレーション行を書き直します — より豊かで具体的なプロンプト、同じ構造です。

- **API**：xAI の OpenAI 互換 API、ベース URL `https://api.x.ai/v1`、エンドポイント `/chat/completions`。標準ライブラリの `urllib` のみで呼び出します。
- **モデル**：デフォルトは `grok-4.7`（xAI 公式ドキュメントのフラッグシップ Grok モデル）。`--model` または `PROMPTFORGE_GROK_MODEL` 環境変数で上書きできます。
- **Key の取り扱い**：key は `XAI_API_KEY` 環境変数からのみ読み取られます。ハードコードされることも、ファイルに書かれることも、印刷されることも決してありません。
- **オフラインフォールバック**：key がない、または API エラーが発生した場合は、ローカルのオフライン絵コンテと stderr への明確な通知が得られます。何も壊れません。

```bash
# 1) https://console.x.ai で key を取得し、export します（決してコミットしないでください）
export XAI_API_KEY="xai-..."        # PowerShell: $env:XAI_API_KEY = "xai-..."

# 2) Grok で絵コンテを強化します
promptforge storyboard "a funny cat chef" --provider grok
promptforge storyboard "一只小羊在海边看日落的治愈日常" --provider grok --model grok-4.7 --format json

# 3) key が未設定でも動作します — フォールバック通知付きのローカル生成です
promptforge storyboard "a funny cat chef" --provider grok
```

MCP ツールも同じオプションを受け付けます：MCP サーバーの環境に `XAI_API_KEY` を設定した状態で、`make_storyboard` または `storyboard_srt` に `"provider": "grok"`（任意で `"model"`）を渡してください。

## マルチプロバイダー対応

Grok が看板プロバイダーですが（上記参照）、同じ強化レイヤーはさらに 6 つのプロバイダーと通信します — それぞれそのベンダーの公式ドキュメントに基づいて実装され、依然として `urllib` のみを使用します：

| プロバイダー（`--provider`） | API key 環境変数 | デフォルトモデル | ワイヤ形式 | Key の取得 |
|---|---|---|---|---|
| `grok` | `XAI_API_KEY` | `grok-4.7` | xAI、OpenAI 互換（`https://api.x.ai/v1`） | [console.x.ai](https://console.x.ai) |
| `openai` | `OPENAI_API_KEY` | `gpt-6.2-astra` | OpenAI Chat Completions | [platform.openai.com/api-keys](https://platform.openai.com/api-keys) |
| `claude` | `ANTHROPIC_API_KEY` | `claude-opus-5-5` | Anthropic Messages API（ネイティブ形式） | [console.anthropic.com](https://console.anthropic.com/settings/keys) |
| `gemini` | `GEMINI_API_KEY`（または `GOOGLE_API_KEY`） | `gemini-4-carbon` | Gemini `generateContent`（ネイティブ形式） | [aistudio.google.com/apikey](https://aistudio.google.com/apikey) |
| `deepseek` | `DEEPSEEK_API_KEY` | `deepseek-chat` | OpenAI 互換 | [platform.deepseek.com](https://platform.deepseek.com/api_keys) |
| `openrouter` | `OPENROUTER_API_KEY` | `openai/gpt-4o` | OpenAI 互換（多くのモデル、1 つの key） | [openrouter.ai/keys](https://openrouter.ai/keys) |
| `custom` | `PROMPTFORGE_CUSTOM_API_KEY` | —（設定が必要です。下記参照） | 任意の OpenAI 互換エンドポイント | 自前のエンドポイント |

```bash
# 持っている key を使ってください
export ANTHROPIC_API_KEY="sk-ant-..."
promptforge storyboard "a funny cat chef" --provider claude

# または PromptForge に選ばせてください：最初に見つかった key が勝ちます。この固定優先順位です：
#   grok → openai → claude → gemini → deepseek → openrouter → custom
promptforge storyboard "a funny cat chef" --provider auto

# 任意の OpenAI 互換エンドポイント（ローカルサーバー、ゲートウェイ、別のベンダー）：
export PROMPTFORGE_CUSTOM_BASE_URL="https://llm.example.com/v1"
export PROMPTFORGE_CUSTOM_API_KEY="..."          # エンドポイントが不要なら任意です
export PROMPTFORGE_CUSTOM_MODEL="my-model"       # または --model を渡してください
promptforge storyboard "a funny cat chef" --provider custom
```

**すべての**プロバイダーに適用されるルール：

- **モデルの選択**：`--model` が優先され、次に `PROMPTFORGE_<PROVIDER>_MODEL`（例：`PROMPTFORGE_OPENAI_MODEL`）、次に表のデフォルトです。
- **Key は環境変数のみ**：ハードコードされることも、ファイルに書かれることも、印刷されることもありません — エラーメッセージはあなたに届く前に key が除去されます。
- **フォールバック**：key がない、HTTP/ネットワークエラー、または使用できない返信の場合は、ローカルのオフライン絵コンテと stderr への明確な通知が得られます。ローカルの骨格（ビート、カメラ、タイムスタンプ）はプロバイダーによって変更されることは決してありません。モデルはプロンプト、ナレーション行、音楽の方向性のみを書き直します。
- **MCP**：同じ `provider` / `model` 引数が `make_storyboard` と `storyboard_srt` で動作します（`"auto"` を含む）。

> 正直な注記：プロバイダークライアントはモックネットワークの単体テストでカバーされています（リクエスト構築、Claude/Gemini のネイティブ形式解析、フォールバック、key 漏洩アサーション）。テストスイートは有料のライブ API 呼び出しを行いません。

## なぜ今なのか（2026 年 12 月）

2026 年 12 月の GitHub Trending は 3 つのものに支配されています：

1. **Agent Skills** — 再利用可能な `SKILL.md` パックがコーディングエージェントの新しい拡張形式です。
2. **MCP サーバー** — Claude Code、Cursor、Gemini CLI、Copilot がすべて同じツールを呼び出せる 1 つのプロトコルです。
3. **AI ショート動画ツール** — ローカルファーストの動画制作ツールがブレイクアウトヒットになっています。

PromptForge はまさにその交点に位置しています — そしてその多くとは異なり、**依存関係ゼロで完全オフライン**で動作するため、信頼する前にすべての行を読むことができます。

## 機能

- 🎬 **絵コンテジェネレーター** — 一行のアイデア → ビジュアルプロンプト、ネガティブプロンプト、カメラワーク、タイムスタンプ、音楽の方向性、ショットごとの英語ナレーション行付きのショットリスト。
  - **32 ジャンル**、バイリンガル検出（EN / 中文）：healing 治癒 · comedy コメディ · epic 史詩 · romance ロマンス · product 製品広告 · education チュートリアル・科普 · travel 旅行 · horror ホラー · kids キッズ · tech テクノロジー · noir ノワール · cyberpunk サイバーパンク · documentary ドキュメンタリー · food グルメ · sports スポーツ · dance ダンス · history 歴史科普 · drama ドラマ短編 · pets ペット · asmr リラクゼーション · beauty 美容・ファッション · wuxia 武侠・時代劇 · fitness フィットネス · knowledge 知識トーク · mystery ミステリー・推理 · scifi SF · home インテリア・リフォーム · cars 自動車 · music 音楽 MV · nature 自然風景 · workplace 職場 · gaming ゲーム（v1.8 で最後の 16 個を追加。クリエイター需要の証拠に基づいて選択され、検出はキー ヒットをスコア付けするため、具体的なパックが汎用的なものより優先されます）
  - **プラットフォームプリセット**：`short` / `douyin` / `tiktok`（9:16）、`youtube` / `bilibili`（16:9）、`square`（1:1）。それぞれ制作ノート付き
  - **10 のストーリービート**：Hook → Setup → Build → Turn → Escalation → Detail → Reaction → Payoff → Callback → Button
  - **アセット番号付け（v1.1）**：すべてのボードはアセットを一度だけ番号付けします — `C01` キャラクター、`S01` シーン、`P01` 小道具 — そして各ショットは使用する id を参照します
  - **モーション連続性（v1.1）**：すべてのショットは**アクションカットポイント**（アクション、50% の進行、次の視点、再開ポイント）と**開始/終了状態チェーン**を持ちます — ショット *n+1* の `start_state` はショット *n* の `end_state` そのままです（姿勢、動きの方向/速度、視線、呼吸と布）。そのため 30 秒の作品はクリップごとに像からリセットするのではなく、29 秒目の動きを継続します。`batch` は両方をセグメント越しに自動でチェーンします
  - **スナップショットチェーン（v1.3）**：すべてのショット境界は名前付きスナップショットです — ショット *n* は `SNAP-{n:02d}` で終わり、ショット *n+1* はそこで始まり、テールフレームは最終のものを名指しし、`batch` は名前をセグメント越しに運びます（`<slug>/SNAP-NN`）。連続性は雰囲気であることをやめ、フレームごとにチェック可能な契約になります（下記のフレーム QC を参照）
  - **エクスポート**：Markdown、JSON、**SRT 字幕**、**CSV ショットリスト**
- 🧍 **キャラクター一貫性シート** — AI 動画の悩み第 1 位はショット間でのキャラクターのブレです。ロックプロンプトを一度生成し、6 つのターンアラウンドと 6 つの表情プロンプトを加え、すべてのショットに貼り付けてください。**v1.1**：ロックは 3 部構成の**アイデンティティロック**（@C01 トークン + 項目化された継承リスト + 継承しないリスト + ショット横断条項）であり、**アクションシグネチャ**を持ちます — キャラクター独自の動き方（重心、力の連鎖、速度曲線、優位側、呼吸パターン、静止の癖）— そのためショットは顔だけでなく動きも共有します。
- 🛡️ **Agent Skill チェッカー** — `SKILL.md` のフロントマターを解析し、ハードコードされた key（OpenAI / GitHub / AWS / Google / Slack / JWT / 秘密鍵）、破壊的コマンド、パイプ・トゥ・シェルインストール、動的コード実行、プロンプトインジェクションのフレーズをスキャンします。v0.3（v1.7.1、OpenClaw の skill モデルから学習）は名前/フォルダの一貫性、宣言と実際の要件（バイナリ、環境変数）、ネットワーク送信先のインベントリ、バイナリ/シンボリックリンクペイロードの検出、隠れた Unicode の検出、ピン留めされていないダウンロード実行のチェックを追加します。**0–100 の安全性スコアと A–F グレード**、さらに GitHub コードスキャン用の **SARIF** 出力を返します。**読み取り専用：skill を実行することは決してありません。** `--full`（v1.1）はスコア + 問題 + 問題ごとの具体的な修正を 1 つの 3-in-1 出力に統合します。
- 🎥 **シネマティック五段階プロンプトビルダー** — `promptforge cinematic "idea"` はトップ AI 短編映画クリエイターが使う五段階構造で、モデルに投入可能な動画プロンプト（Sora / Veo / Kling / Seedance / Runway）を書きます：コアテーマタグ → 意図的な欠陥付きのキャラクター＆シーン → 実際のカメラ/レンズアンカリング（IMAX + Panavision C-series、ARRI Alexa 65、アナモルフィック、16mm）→ 呼吸のような手持ちカメラルール → 静かなエンディング、制作オーディオのみのルール、読み取り可能なテキスト禁止のガードレール付きの秒単位の絵コンテビート。32 のジャンルパックと 4 つのカメラアンカーカード、すべてデータファイルです（`src/promptforge/data/genres/`、`src/promptforge/data/cameras/`。v0.9 で noir、cyberpunk、documentary、food、sports を追加）。**v1.1**：`--format json` は同じプロンプトを構造化キーとして出力します（shot / subject / scene / cinematography、オーディオは ambient/tempo/vocal_style に分割、`dialogue.subtitles: false` は明示的な boolean）。Veo スタイルの JSON ワークフロー向けです。`--shot N` は完全なステージ文脈付きで単一ショットを出力し、ジャンルパックは**スタイル除外リスト**を持ち、最終でないビートはチェーンされた開始状態とともに **50% アクションカットポイント**で終わります。**v1.3**：ビートはその**スナップショット**を名指しし（SNAP-00…SNAP-03、JSON にも）、`--variant pov|talking-head` は厳密な一人称とレンズに面したリップシンク形式をカバーし、`--dialogue` は発話セリフを台本化し、`--character` は**参照スコープ宣言**（参照画像が貢献してよいものとよくないもの）を追加します。**`promptforge lint-prompt`** は任意のプロンプト（テキストまたは JSON）を 18 項目チェックリストに対してスコア付けします — 素朴なプロンプトは 2/18、生成されたものは 18/18 でセルフチェックします。
- 🔧 **プロンプト自動修正** — `promptforge fix-prompt "epic cinematic 4K video of a swordsman…"` は同じ五段階の仕組みで素朴なプロンプトを再構築し、両側の実際の lint スコアを報告します（同梱の例：**2/18 → 18/18**）。ジャンルは自動検出され、縦型プロンプトは縦型のままです。
- 🌐 **HTML 絵コンテプレビュー** — `promptforge preview "idea" -o plan.html` は絵コンテを**自己完結型の HTML ページ 1 枚**として描画します：タイムスタンプ、カメラ、完全なプロンプト、ナレーション付きのショットカード、インライン CSS のみ、外部リソースなし — オフラインで開き、単一ファイルとして共有できます。既存の絵コンテ JSON も描画します（`--from-json`）。固定の **1200×630 ポスター版**には `--share-card` を追加してください（タイトル、統計、ショットタイムライン、最長ショットのスポットライト）— スクリーンショットして投稿しましょう。印刷可能な**パネルページ**には `--grid 6` または `--grid 9` を追加してください（3×2 / 3×3。各パネル：説明、カメラ、ライティング、アートディレクション、プロンプト、レビューバッジ — `--review review.json` でバッジを与えます）
- 🎬 **ショットカード（v1.3）** — `promptforge shotcard "idea" --genre noir` は AI 画像が偽物に見えなくなる順序でコンポジターのショットカードプロンプトを構築します：キャラクターロック → **ライトリスト**（設定、キーライト、名前のないフィルなしですべての点光源を名指し）→ **欠陥リスト**（5 つの欠陥ファミリーのうち 2–3 個：光、レンズ、媒体、フォーカス、空気）→ ブロッキング。さらにスタイルアンカー行と、クリーンに撮影してポストでグレインを加えるノート。32 のジャンルライティングリグ。`--defects`、`--key-light`、`--point`、`--character-json` の上書き。`--quickref` はエフェクト（ハレーション、フレア、ボケ…）を最初に置くべきライトと書くべき文に対応付けます。ほぼすべての欠陥は光によって引き起こされるため、ライトは欠陥より先に来ます。参照プロンプトの狩場は [docs/PROMPT-SOURCES.md](docs/PROMPT-SOURCES.md) にマップされています。
- ✅ **生成後フレーム QC（v1.3）** — `promptforge qc board.json` は絵コンテを計画自体から生成されたショットごとのチェックリストに変換します：最初のフレーム vs 開始スナップショット、最後のフレーム vs 終了スナップショット + 50% カットポイント、アイデンティティアセット、スナップショット連続性、ガードレール、ナレーション。`pass`/`fail`/`na` の観察を記入し（目視またはビジョンエージェントで）、`--observations` がそれらを 4 段階判定（**ready / post_fix / regenerate_segment / reject**）にスコア付けします。正確な再生成リストとポスト修正リスト付きです。観察にはノートを付けられ、すべてのレポートはフレーム QC が検証できないもの（オーディオ、リップシンク、動きの滑らかさ）を列挙します。未記入のチェックが黙って合格することは決してなく、壊れた計画はフレームが判定される前に報告されます。シネマティックビートと JSON は同じ `SNAP-NN` id を持ちます。
- 💬 **単語タイミング字幕（v1.3）** — `promptforge subtitles transcript.json` は **WhisperX 出力契約**を消費します（強制アライメントによる単語レベルのタイムスタンプ、単語ごとの信頼度スコア、`SPEAKER_00` 話者分離ラベル — WhisperX 自体は外部の任意の上流のままです。何もインポートされません）。そして単語を制作キュウに再グループ化します：話者の変更、文の終わり、無音でのハードブレイク。文字数、尺、読み速度のソフト制限、カンマで最初に区切ります。アライメントできない単語は補間されてフラグが立てられ、低信頼度のキュウはマークされ、`--format json` はカラオケハイライトと単語にスナップするクリップ境界のために完全な単語契約を保持します。プレーンな Whisper セグメント JSON は優雅に劣化します。
- 🎞️ **モーションカタログ（v2.0）** — `promptforge motion match board.json` はすべてのショットにパッケージングプランを与えます：6 カテゴリーの 24 のオリジナルテンプレート（フックタイトル、データチャート、チャプターカード、製品 UI、ステップ/証拠、エンド CTA）がビート適合、バイリンガルキーワードヒット、ジャンル親和性、尺ウィンドウ、最初/最後の位置ルールでマッチされ、すべて**映画全体で 1 つのルック**の下にあります（13 プリセット：ember-dark、clean-light、neon-grid、paper-ink、cinema-warm、mono-minimal、sunset-pop、さらに v2.3 の line-boil、isometric-2-5d、hud-cyber、collage、grid-bauhaus、variety-caption（各 4 セグメントのスタイルカード付き）— パレット + タイプの声 + モーションの感触。ボードのジャンルから選択されるか `--look` で固定されます）。マッチテーブルは shot → template → look → reason → 記入すべきフィールドを示します。証拠のフロアをクリアするテンプレートがないショットはカテゴリーフォールバックを受け、`fallback: true` とフラグが立てられ、黙った発明は決してありません。`dry-run --motion table.json` はテーブルを再検証し（テンプレートが存在する、ルックが映画の途中で決してドリフトしない、すべてのショットがカバーされている）、いかなるエラーでもブロックします。カタログマッチングの構造は Yihui の Motion Skill の記事から学びました。テンプレートとスコアリングはオリジナルです。`motion list` / `motion looks` で閲覧してください。
- 🪞 **リアリズム層（v2.4）** — アクションに実世界のプロセスが伴わない生成クリップは偽物らしく見えます。8 つの**プロセスパック**（メイク、料理、ドリンク、工芸・修理、楽器、スポーツ、ガーデニング、絵画）が、実際の活動の準備、ツールの装填、接触パターン、段階的な蓄積、確認と修正、素材の振る舞いをプロンプト用ステージング文として符号化します（メイクパックは、プレストパウダーのパフがマットであることを知っています：押しても粉の雲は決して出ず、色は軽いパッティングで段階的に付き、両頬を揃えます）。すべての Auto ショットプロンプトがステージングブロックを持ち、**フェイクテル・スクリーン**（`realism_score`、0–100）が分割パネル、カタログ完璧なセット、瞬間変身、貼り付け色パッチを減点し、修復ループが 80 点を超えるまで書き直します。フレーム QC には **Gate R** と `process_contact` / `fake_tells` チェックが追加されました。`promptforge realism "アイデア" [--prompt ファイル]`。MCP `realism_check`（32 ツール）。
- 🎥 **パラメータ層（v2.5）** — スペックは形容詞ではなく数値を持ちます。**パラメトリック・カメラ**：焦点距離↔垂直 FOV バンド（24/35/50/85mm、filmGauge=35）、orbit/tilt、dolly（カメラが動く、透視が変わる）と zoom（焦点が変わる、透視は不変）の分離宣言、慣性ダンピング 0.05。5 段式の Camera rules 行はレンズアンカーからパラメータ化され、`lint_camera` が未宣言のプッシュインと ±90° 付近の tilt 反転リスクを検出します。**フレームタイムライン**：ショットのフレームウィンドウ、ビートのサブウィンドウ（重なり/溢れ/隙間チェック）、interpolate スペック（clamp/extend/wrap/identity）、バネ収束フレーム数の解析推定と超過 lint、チャンネルキーのタイムライン（yaw/pitch/roll/対数 zoom/apart、t=0 完全性、whip 区間はリタイミング時に長さを保持）。**モーション語彙**：duration+bounce バネ（負の bounce は過減衰、到達時刻は不変）、restDelta/restSpeed の収束基準、anticipate/backOut/lift イージング、GSAP 名の整合（power1–4、back overshoot 1.70158、elastic(amplitude,period)）、inertia カード、距離順 lint 付き stagger スペック、離散/連続の二重クロック、intensity 三つ組。**物理語彙**：gravityScale（1/0.16/0）、restitution/friction バンド、damping の感触表、そして状態チェーン全体で検証される dynamic/fixed/kinematic の小道具ボディタイプ（離した後も kinematic のままでは浮遊します — lint が指摘。fixed の小道具が動くのはエラー）。**テクニックカード**：product-reveal ビート（タンブル→0.24s whip→マクロ→hold→分解→hero）とリズム lint、爆発分解の解体順、等角断面 look（45°/30°、4 シェード）、コンセプトマッピング、共有要素マッチモーフ — Studio カタログが取り込めるケース/look/テンプレートとして登録済み。**Lottie エクスポート**：モーションスペックから Lottie JSON へ（null/shape レイヤー、ks キーフレーム、ベジェハンドル、バネは 2–3 フレームごとにサンプリング）、構造検証付き。QC サンプリングにカット±1f の反転フレーム、≥60% のスペックカバレッジ反プレースホルダチェック、読み値の単一ソース lint を追加 — QC の 18 種別は不変です。`promptforge camera table|spec|lint`、`promptforge lottie`。MCP `camera_spec`、`lottie_export`（32 ツール）。パラメータモデルは three.js / Motion / hairline / anatomy / anatomy-reveal（MIT）に基づき、rapier / GSAP / Remotion は語彙のみでコードはゼロです。
- ⏱️ **モーションデザイン（v2.1）** — 物事がどう動くかの定量化されたタイミング：4 つのパーソナリティ（playful 150–300 ms / ease-out-back / 10–20% オーバーシュート。premium 350–600 ms / 0%。corporate 200–400 ms / 0–3%。energetic 100–250 ms / 15–30%）、イージングとスプリングの表、感情からモーションへのマップ、そして Disney 定量化 lint（線形空間の禁止、スタッガー ≤500 ms、オーバーシュート予算、50–100 ms での 30–50% の二次モーション、アンティシペーション、フォロースルー、1/3 ルール、入場の 65–75% での退場。v2.3 ではディレクター警告を追加：内部ビートなしで 2.2 秒を超えるビートギャップ、デッドストップのホールド、キャリアを名指ししないトランジション）。すべての絵コンテはそのジャンルのパーソナリティを持ちます：各ショットは `motion_design` 仕様とプロンプト内の定量化されたモーション文を受け、継続はパーソナリティをそのまま継承し、`lint-prompt` は線形の動きとタイミングのないモーションテキストに警告し、生気スクリーンは定量化されたタイミング言語に報酬を与えます。`promptforge motion design|apply|lint`。MCP `motion_spec`。パラメーターシステムは LottieFiles の motion-design skill（MIT）に、デュアルクロックルールは hairline（MIT）に由来します。
- 🔌 **MCP サーバー** — 32 ツール（`make_storyboard`、`storyboard_srt`、`make_character_sheet`、`check_skill`、`preview_storyboard`、`fix_prompt`、`qc_storyboard`、`make_subtitles`、`make_shot_card`、`share_card`、`auto_package`、`continue_storyboard`、`direct_voice`、`reference_qc`、`dub_plan`、`narrative_check`、`estimate_budget`、`list_backends`、`pipeline_info`、`check_assets`、`resume_plan`、さらに v1.9 の `list_cases`、`get_case`、`dry_run_check`、v2.0 の `portrait_lock`、`build_ugc_matrix`、`route_genre`、`camera_moves`、v2.1 の `motion_spec`、v2.5 の `camera_spec`、`lottie_export`）。stdio JSON-RPC 経由で、任意の MCP クライアントに対応します。リポジトリは Registry 対応の [`server.json`](server.json)（公式 MCP Registry スキーマ）と [docs/MCP.md](docs/MCP.md) のホスト別インストールガイドを同梱します。
- 🎯 **モデル方言検証** — `storyboard` / `cinematic` での `--model-target seedance|kling|veo|sora|muse` は、ターゲットモデルの*文書化された*制限に対して出力を検証します（Seedance：4–15 s の生成、`@Image 1` 参照ロール、参照ファイル ≤9/≤3/≤3。Kling：16:9/9:16/1:1 のみ、2,500 文字のプロンプト上限、ネガティブは分離された `negative_prompt` フィールド。Veo 3.1：離散的な 4/6/8 s の長さ、16:9/9:16 のみ、ネガティブは `negativePrompt` パラメーター。Sora 2：離散的な 4/8/12/16/20 s の `seconds` パラメーター、ネガティブフィールドなし — ポジティブに誘導します）。違反は正確な警告を印刷します。出力が黙って書き直されることは決してありません。方言シートは `src/promptforge/data/dialects/` にあります。
- 🏫 **6 スクール Muse 天井レイヤー**（v2.0）— 205 プロンプトの実証研究から：`lint-prompt` は Muse が無視する偽の仕様（720p/24fps/~10s の天井）、隠れた参照画像依存（+ ASCII ファイル名プリフライト）、10s あたり 3 つを超える強いアクション、感覚的プロンプトにおけるサウンドレイヤーの欠落、ジャンルスクールの測定バンドから大きく外れたプロンプト長に警告します。`promptforge route 带货` はゴールをスクール/ジャンルにルーティングし、`acts` はボードをそのままの被写体 + 視覚シンボル付きで ≤10s の幕に分割し、`verify-specs` は実際のファイルで主張と実際の仕様を ffprobe チェックします。
- 🔒 **ポートレートロック + UGC マトリックス**（v2.0）— `character --portrait-lock` は徹底的にロックされたポートレート JSON プロンプトを出力します（ランダム化可能なすべての変数が具体的な値に固定され、不在は "none" としてロックされ、guidance 4 / steps 28 が固定）。デスラップ監査付きです。`pipeline ugc` はフック×デモの広告マトリックスを構築します（1 つの共有デモ、帰属をクリーンに保つためにフックごとに 1 つのロックされた顔、予算ガード経由の動画ごとのコスト）。アクション説明内の引用語は今や lint 警告を上げます（画面上のリテラルテキストとして描画される可能性があるため）。`voice-qc --expect-gender` は F0 性別サニティゲートを追加します — 文字起こしでは男性と女性の声を区別できないため、すべての QC レポートは試聴必須のノートで終わります。
- 🧪 **回帰 eval** — `promptforge eval` は宣言的ケーススイートを実行します（storyboard / cinematic / lint / fix / dialects / batch / qc / subtitles / shotcard / narrative / dryrun / case_ref / motion / motion_design にわたる 119 ケース：スコア範囲、必須フレーズ、警告トリガー、QC 判定、キュウの再グループ化、ショットカードのセクション順序、ナラティブビート判定、ドライランリリース判定、ケース技法の注入、モーションマッチのアークとフォールバック、モーションパーソナリティの適用と定量化 lint 判定）。そして合格率を報告します。ケースはパッケージ内に同梱されるため、`pip install` の直後から任意のディレクトリで動作します（リポジトリチェックアウトの [`evals/cases.json`](evals/cases.json) が優先され、同期テストが 2 つのコピーを同一に保ちます）。失敗したケースは非ゼロで終了し、CI はすべてのプッシュでスイートを実行するため、ジェネレーターの変更がプロンプト品質を黙って劣化させることはありません。
- 🗂️ **バッチ / プロジェクトモード** — `promptforge batch project.json -o out/ --cinematic` はマニフェスト（JSON または Markdown リスト、`|` サフィックスの後の項目ごとの上書き）を絵コンテのフォルダーに変換します：項目ごとの Markdown + JSON、任意のシネマティックプロンプト、`index.html` 閲覧ページ、`index.json` サマリー。悪い項目が 1 つあっても記録されてスキップされます。形式の悪いファイルは実行を停止します。**v1.1**：セグメントはチェーンします — 各セグメントの冒頭は前セグメントのカットポイントと最終終了状態から生成され、壊れた状態リンクは自動修復されて記録されます。
- ⚖️ **比較** — `promptforge compare "idea"` はローカルの絵コンテとシネマティックプロンプトを並べて表示します（サイズ、lint スコア、それぞれが持つもの、どちらをいつ使うか）。完全オフラインです。
- 🧩 **Agent Skill でもあります** — [`skills/promptforge/SKILL.md`](skills/promptforge/SKILL.md) と `.claude-plugin/` マニフェストは PromptForge を Claude Code / エージェントホスト向けにパッケージします。この skill は PromptForge 自身のチェッカーで **100/100（grade A）** に合格します。
- 🤖 **マルチプロバイダー LLM 強化（任意）** — `--provider grok|openai|claude|gemini|deepseek|openrouter|custom|auto` は選択したモデルで絵コンテを強化します（[Building with Grok](#building-with-grok) と [Multi-provider support](#multi-provider-support) を参照）。デフォルトはオフで、key がない場合は自動でローカルフォールバックします。
- 📦 **依存関係ゼロ** — Python 3.10+ 標準ライブラリのみです。すべてのプロバイダー API クライアント（`urllib`）を含みます。

## クイックスタート

```bash
pip install promptforge-video

# （ソースチェックアウトからは代わりに：pip install -e .）

# 1) 絵コンテ（必要に応じて --platform youtube、--format srt|csv|json を追加してください）
promptforge storyboard "一只小羊在海边看日落的治愈日常" --seconds 25 --shots 5

# 2) キャラクター一貫性シート
promptforge character "Mooncurl" "cream-yellow lamb, two moon curls on head" "mint moon pajamas, orange scarf"

# 3) インストール前に Agent Skill をチェックします
promptforge check-skill examples/demo-skill
promptforge check-skill ~/.claude/skills/some-skill-you-downloaded --format text

# 4) MCP サーバーとして実行します
promptforge mcp

# 5) 任意：LLM プロバイダーで強化します（そのプロバイダーの key が必要です。上記参照）
promptforge storyboard "a funny cat chef" --provider grok     # または openai / claude / gemini / …
promptforge storyboard "a funny cat chef" --provider auto     # 最初に見つかった key が勝ちます

# 6) 計画を自己完結型 HTML ページ 1 枚として共有します（または 1200x630 ポスター）
promptforge preview "a funny cat chef" -o plan.html
promptforge preview "a funny cat chef" --share-card -o card.html

# 7) 素朴なプロンプトを救出します（ビフォー/アフターの lint スコア + 修正済みプロンプトを印刷します）
promptforge fix-prompt "epic cinematic 4K video of a cat chef, stunning"

# 8) 2 つのアーティファクトを比較し、モデルの実際の制限に対してプロンプトをチェックします
promptforge compare "a funny cat chef"
promptforge cinematic "a swordsman in the rain" --duration 25 --model-target seedance   # 警告：25s > 生成あたり 15s
promptforge cinematic "a lighthouse at dusk" --duration 5 --model-target veo            # 警告：5s は Veo の長さではありません（4/6/8）

# 9) 回帰 eval スイートを実行します（CI でも実行されます）
promptforge eval

# 10) バッチモード：1 つのマニフェストからシリーズ全体
promptforge batch project.json -o out/ --cinematic

# 11) 生成されたクリップを計画に対してフレームチェックします（スナップショット SNAP-00..SNAP-NN）
promptforge storyboard "a funny cat chef" --format json > board.json
promptforge qc board.json                                  # チェックリスト
promptforge qc board.json --observations obs.json          # -> ready / post_fix / regenerate_segment / reject

# 12) WhisperX の文字起こしから字幕キュウ（単語タイミング + 話者）
promptforge subtitles transcript.json --speaker-labels

# 13) コンポジターのショットカード：まずライト、次に欠陥
promptforge shotcard "a swordsman in the rain" --genre noir
promptforge shotcard --quickref   # エフェクト -> 置くライト -> 書く文

# 14) ケース技法ライブラリ + コンパイルドライラン（v1.9）
promptforge cases list
promptforge storyboard "a slow-motion milk wave product shot" --reference milk-wave-slow-motion --format json > board.json
promptforge dry-run board.json                       # ボードのみ：lint は助言、エラーはブロック
promptforge auto "a slow-motion milk wave product shot" --reference milk-wave-slow-motion --dry-run-gate
promptforge dry-run promptforge-package/storyboard.json --prompts promptforge-package   # コンパイル済みプロンプトに対して厳密
promptforge preview --from-json board.json --grid 9 -o grid.html   # 印刷可能なパネル + レビューバッジ
promptforge assets register --registry registry.json --type product --label "ivory milk wave hero" --reference-path refs/milk.png
promptforge assets check-refs board.json             # 未登録の @ID 言及は exit 1
```

完全なガイド：[docs/USAGE.md](docs/USAGE.md) · **レシピ：[docs/COOKBOOK.md](docs/COOKBOOK.md)** · MCP の詳細：[docs/MCP.md](docs/MCP.md) · 次の予定：[docs/ROADMAP.md](docs/ROADMAP.md) · ガードレールガバナンス：[docs/mechanism-retirement-review.md](docs/mechanism-retirement-review.md)

MCP クライアント設定：

```json
{
  "mcpServers": {
    "promptforge": { "command": "promptforge", "args": ["mcp"] }
  }
}
```

## 出力例（抜粋）

```text
# 絵コンテ：a funny cat chef
- ジャンル：comedy | プラットフォーム：short (9:16) | 合計：25s
| 1 | Hook | 0.0–5.0s | すばやいズームイン |
## ショット 1 — Hook (5.0s)
- プロンプト：`a funny cat chef, beat: hook, bright daylight, exaggerated expressions, quick cuts, ...`
- ネガティブ：`extra fingers, deformed hands, face changing between shots, flicker, watermark, ...`

Skill チェック：スコア：100/100（grade A）— OK
```

## 例

モックアップではなく実際の実行です — [examples/](examples/README.md) のすべてのファイルは実際の CLI 出力であり、それを生成した正確なコマンド付きです：

- [storyboard-example.md](examples/storyboard-example.md) — 完全な 5 ショット絵コンテ（雨に濡れた剣士）。今や input → output → breakdown 形式で、[examples/index.json](examples/index.json) にインデックスされています
- [cinematic-example.txt](examples/cinematic-example.txt) — 完全な五段階シネマティックプロンプト、セルフチェック 18/18
- [preview-example.html](examples/preview-example.html) — 自己完結型 HTML ページとしての同じ絵コンテ（ブラウザで開いてください）
- [fix-prompt-example.md](examples/fix-prompt-example.md) — `fix-prompt` によって再構築された素朴なプロンプト：lint 2/18 → 18/18

これらのコマンドから構築された 10 のエンドツーエンドワークフローは [Cookbook](docs/COOKBOOK.md) にあります — ハーフアクションカット（レシピ 9）と、「リセット」感なしで長編動画を継ぎ合わせるためのアクションシグネチャ + 状態チェーンのレシピ（レシピ 10）を含みます。実際の失敗モード — 悪いプロンプト、正確な lint/方言の指摘、その修復されたスコア — は [failure → fix ケースライブラリ](docs/failure-cases.md) に集められています。

## 安全性と合法性

- **防御的で創造的なツールのみ**：プロンプトを生成し、リスクのあるパターンを*検出*します。スクレイピングなし、アカウント自動化なし、エンゲージメント操作なし、音声/顔クローンなし、いかなるプラットフォームルールの回避もなし。[SECURITY.md](SECURITY.md) を参照してください。
- すべてのサンプルコンテンツはオリジナルです。MIT ライセンス — 使って、フォークして、出荷してください。

## ロードマップ

- [x] ジャンルパック：product、education、travel、horror、kids、tech
- [x] キャラクター一貫性シート
- [x] SRT / CSV エクスポート、SARIF 出力、安全性スコアリング
- [x] Grok / xAI API 統合：より豊かな Grok 強化絵コンテのための OpenAI 互換エンドポイント（`https://api.x.ai/v1`）（自前の `XAI_API_KEY` を持ち込み、デフォルトはオフ、ローカルフォールバック）
- [x] マルチプロバイダー対応：OpenAI、Claude（Messages API）、Gemini（generateContent）、DeepSeek、OpenRouter、カスタム OpenAI 互換エンドポイント。さらに最初に設定された key を選ぶ `auto` モード
- [x] HTML 絵コンテプレビューページ（`promptforge preview`）、プロンプト自動修正（`promptforge fix-prompt`）、例ライブラリとクックブック
- [x] モデル方言レイヤー v1（Seedance + Kling 検証）、`promptforge compare`、MCP `server.json` + ホスト別インストールガイド、Agent Skill パッケージング（`skills/promptforge/` + `.claude-plugin/`）
- [x] PyPI リリースパイプライン：完全なパッケージングメタデータ、GitHub Release で公開する Trusted Publishing（OIDC、トークンレス）ワークフロー、ビルド/ホイールのスモークチェック — [docs/RELEASING.md](docs/RELEASING.md) を参照してください。*v0.9.1 から公開中：[pypi.org/project/promptforge-video](https://pypi.org/project/promptforge-video/) — `pip install promptforge-video`。*
- [x] 回帰 eval スイート（`promptforge eval`、22 の宣言的ケース、CI に配線）、方言レイヤー v2（Veo + Sora）、データファイルとしてのジャンルパック（`src/promptforge/data/genres/` + `index.json`）
- [x] バッチ / プロジェクトファイルモード（`promptforge batch`）、さらに 5 つのジャンルパック（noir、cyberpunk、documentary、food、sports — 合計 15）、ツールで検証されたスコア付きの [failure → fix ケースライブラリ](docs/failure-cases.md)、バッチ種別を含む 31 ケースに成長した eval スイート

今後のバックログ — v1.0 リリース基準（PyPI 掲載、MCP Registry 提出、ショットレシピカード、check-skill 仕様チェック）と長期 — は [docs/ROADMAP.md](docs/ROADMAP.md) にあります。

## Agent Skill として使う

```bash
/plugin marketplace add lis022892-dot/promptforge-ai   # Claude Code 内で
/plugin install promptforge@promptforge-ai
```

…または `skills/promptforge/` をホストの skills ディレクトリにコピーしてください。この
skill は上記のすべてのコマンドをエージェントに教えます（そして key 安全性ルールも：
key は環境からのみ、決してチャット経由ではありません）。

## コントリビューション

[CONTRIBUTING.md](CONTRIBUTING.md) を参照してください。プッシュする前にテストを実行してください（v1.9 時点で 602 テスト + 98 eval ケース）：

```bash
python -m pytest tests/ -q
promptforge eval
```

## 変更履歴

[CHANGELOG.md](CHANGELOG.md) を参照してください。現在のバージョン：**1.9.0**。

## ライセンス

MIT © 2026 PromptForge Contributors
