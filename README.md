# findy - Findy Tools CLI

[findy-tools.io](https://findy-tools.io/) をコマンドラインから操作する Python CLI ツールです。  
ブラウザ不要で、開発ツールのカテゴリ・製品情報・レビュー・記事・アーキテクチャ事例を取得できます。

## セットアップ

```bash
# インストール（シンボリックリンクを~/.local/binに作成）
ln -sf ~/Desktop/Workspase/05_app/findy-tools-cli/findy.py ~/.local/bin/findy

# PATH確認
export PATH="$HOME/.local/bin:$PATH"
```

## 使い方

```bash
# カテゴリ一覧
findy categories

# カテゴリ内のツール一覧（slug/id を指定）
findy tools ci-cd/1
findy tools project-management/15
findy tools integrated-monitoring-platform/4

# ツール詳細（slug/id を指定）
findy product datadog/5
findy product github-actions/366
findy product new-relic/4

# ツールのレビュー一覧
findy reviews datadog/5 --limit 10
findy reviews github-actions/366

# 特集記事一覧
findy articles --limit 20

# アーキテクチャ事例一覧
findy architectures                              # インフラ基盤（デフォルト）
findy architectures --type data                  # データ基盤
findy architectures --type machine-learning      # ML基盤

# キーワード検索
findy search datadog
findy search github --limit 5
findy search "New Relic"
```

## 出力形式

```bash
# table（デフォルト）
findy categories

# JSON
findy articles --format json --limit 5

# CSV
findy tools ci-cd/1 --format csv

# Markdown テーブル
findy reviews datadog/5 --format md
```

## コマンド一覧

| コマンド | 説明 | 必須引数 |
|---------|------|---------|
| `categories` | カテゴリ一覧（id, slug, 日本語名） | なし |
| `tools <slug/id>` | カテゴリ内ツール一覧 | カテゴリ slug/id |
| `product <slug/id>` | ツール詳細情報 | ツール slug/id |
| `reviews <slug/id>` | ツールのレビュー一覧 | ツール slug/id |
| `articles` | 特集記事一覧 | なし |
| `architectures` | アーキテクチャ事例一覧 | なし（--type で種別選択） |
| `search <query>` | キーワードでツール検索 | 検索キーワード |

## OpenCLI-RS アダプター（参考）

`~/.opencli-rs/adapters/findy-tools/` にも YAML アダプターが生成済みですが、  
Findy Tools は Next.js App Router + RSC のため、`evaluate:` ステップ（Chrome 拡張必須）が必要です。  
そのため、直接 RSC エンドポイントを叩く Python CLI の方が実用的です。

Chrome 拡張をインストールすれば `opencli-rs findy-tools categories` のような形式でも使えます：
1. [GitHub Releases](https://github.com/nashsu/opencli-rs/releases/latest) から `opencli-rs-chrome-extension.zip` をダウンロード
2. Chrome の `chrome://extensions` → デベロッパーモード → パッケージ化されていない拡張機能を読み込む
3. `opencli-rs findy-tools categories`

## 技術仕様

- **データ取得方式**: Next.js RSC (React Server Component) フライトデータを直接フェッチ
- **API エンドポイント**: `https://findy-tools.io/` + `RSC: 1` ヘッダー
- **依存関係**: Python 3.10+ 標準ライブラリのみ（外部パッケージ不要）
- **認証**: 不要（公開エンドポイント）
