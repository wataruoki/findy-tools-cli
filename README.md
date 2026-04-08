# findy - Findy Tools CLI

[findy-tools.io](https://findy-tools.io/) をコマンドラインから操作する Python CLI ツールです。  
ブラウザ不要で、開発ツールのカテゴリ・製品情報・レビュー・記事・アーキテクチャ事例を取得できます。

## インストール

**必要なもの**: Python 3.10 以上（外部パッケージ不要）

```bash
# リポジトリをクローン
git clone https://github.com/wataruoki/findy-tools-cli.git
cd findy-tools-cli

# ~/.local/bin にシンボリックリンクを作成
mkdir -p ~/.local/bin
ln -sf "$(pwd)/findy.py" ~/.local/bin/findy
chmod +x findy.py

# PATH に追加（~/.zshrc や ~/.bashrc に書いておくと永続化できます）
export PATH="$HOME/.local/bin:$PATH"

# 動作確認
findy categories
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

# 直近N日の新着レビュー（全製品横断）
findy new-reviews --days 3   # 直近3日（デフォルト）
findy new-reviews --days 7   # 直近1週間

# 特集記事一覧
findy articles --limit 20

# アーキテクチャ事例一覧
findy architectures                          # インフラ基盤（デフォルト）
findy architectures --type data              # データ基盤
findy architectures --type machine-learning  # ML基盤

# キーワード検索
findy search datadog
findy search github --limit 5
findy search "New Relic"
```

## 出力形式

```bash
--format table   # テーブル（デフォルト）
--format json    # JSON
--format csv     # CSV
--format md      # Markdownテーブル

# 例
findy articles --format json --limit 5
findy tools ci-cd/1 --format csv
findy reviews datadog/5 --format md
```

## コマンド一覧

| コマンド | 説明 | 必須引数 |
|---------|------|---------|
| `categories` | カテゴリ一覧（id, slug, 日本語名） | なし |
| `tools <slug/id>` | カテゴリ内ツール一覧 | カテゴリ slug/id |
| `product <slug/id>` | ツール詳細情報 | ツール slug/id |
| `reviews <slug/id>` | ツールのレビュー一覧 | ツール slug/id |
| `new-reviews` | 直近N日の新着レビュー（全製品横断） | なし（`--days N` で日数指定） |
| `articles` | 特集記事一覧 | なし |
| `architectures` | アーキテクチャ事例一覧 | なし（`--type` で種別選択） |
| `search <query>` | キーワードでツール検索 | 検索キーワード |

## 技術仕様

- **データ取得方式**: Next.js RSC (React Server Component) フライトデータを直接フェッチ
- **API エンドポイント**: `https://findy-tools.io/` + `RSC: 1` ヘッダー
- **依存関係**: Python 3.10+ 標準ライブラリのみ（外部パッケージ不要）
- **認証**: 不要（公開エンドポイント）
