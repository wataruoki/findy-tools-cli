#!/usr/bin/env python3
"""
findy - Findy Tools CLI
開発ツールレビューサイト findy-tools.io をCLIから操作するツール

使い方:
  findy categories                          カテゴリ一覧
  findy tools <slug/id>                     カテゴリ内ツール一覧
  findy product <slug/id>                   ツール詳細
  findy reviews <slug/id> [--limit N]       レビュー一覧
  findy new-reviews [--days N] [--limit N]  直近N日に公開されたレビュー（全製品横断）
  findy articles [--limit N]               特集記事一覧
  findy architectures [--type TYPE]        アーキテクチャ一覧
  findy search <keyword>                   キーワード検索

出力形式:
  --format table|json|csv|md               (デフォルト: table)
"""

import argparse
import json
import re
import sys
import urllib.request
import urllib.parse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone, timedelta
import csv as _csv
import copy

BASE_URL = "https://findy-tools.io"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    "RSC": "1",
}

# カテゴリのフォールバック（ホームRSC取得失敗時に使用）
# 2026-04-02 時点のサイト実データに基づく正しい slug/id マッピング
CATEGORIES_FALLBACK = [
    {"id": 1,  "slug": "ci-cd",                                   "name": "CI/CD"},
    {"id": 2,  "slug": "rdbms",                                   "name": "RDBMS"},
    {"id": 3,  "slug": "data-warehouse",                          "name": "DWH"},
    {"id": 4,  "slug": "integrated-monitoring-platform",          "name": "統合監視プラットフォーム"},
    {"id": 6,  "slug": "container",                               "name": "コンテナ"},
    {"id": 7,  "slug": "application-vulnerability-countermeasure","name": "アプリケーション脆弱性対策"},
    {"id": 8,  "slug": "web-ui-automated-testing",                "name": "Web/UI自動化テスト"},
    {"id": 14, "slug": "serverless",                              "name": "サーバレス"},
    {"id": 15, "slug": "project-management",                      "name": "プロジェクト管理"},
    {"id": 16, "slug": "saas-identity-control",                   "name": "SaaS/ID制御"},
    {"id": 17, "slug": "infrastructure-as-code",                  "name": "IaC"},
    {"id": 18, "slug": "business-intelligence",                   "name": "BI"},
    {"id": 19, "slug": "workflow-automation",                     "name": "ワークフロー自動化・連携"},
    {"id": 20, "slug": "build",                                   "name": "ビルド"},
    {"id": 21, "slug": "ai-code-generation",                      "name": "AIコード生成"},
    {"id": 22, "slug": "ide-text-editor",                         "name": "IDE・エディタ"},
    {"id": 23, "slug": "code-repository",                         "name": "コードリポジトリ"},
    {"id": 24, "slug": "code-review",                             "name": "コードレビュー"},
    {"id": 25, "slug": "code-quality",                            "name": "コード品質"},
    {"id": 27, "slug": "mobile-testing",                          "name": "モバイルテスト"},
    {"id": 28, "slug": "api-testing",                             "name": "APIテスト"},
    {"id": 29, "slug": "cross-platform-testing",                  "name": "クロスプラットフォームテスト"},
    {"id": 30, "slug": "load-testing",                            "name": "パフォーマンス/負荷テスト"},
    {"id": 31, "slug": "visual-testing",                          "name": "ビジュアルテスト"},
    {"id": 32, "slug": "test-management-reporting",               "name": "テスト管理/レポート"},
    {"id": 33, "slug": "cloud-test-environment",                  "name": "クラウドテスト実行環境"},
    {"id": 35, "slug": "nosql-document-databases",                "name": "NoSQL-Document Databases"},
    {"id": 36, "slug": "nosql-key-value-stores",                  "name": "NoSQL-Key-Value Stores"},
    {"id": 37, "slug": "nosql-column-family-stores",              "name": "NoSQL-Column Family Stores"},
    {"id": 38, "slug": "nosql-graph-databases",                   "name": "NoSQL-Graph Databases"},
    {"id": 39, "slug": "nosql-time-series-databases",             "name": "NoSQL-Time Series Databases"},
    {"id": 40, "slug": "nosql-search-engines",                    "name": "NoSQL-Search Engines"},
    {"id": 41, "slug": "nosql-vector-databases",                  "name": "NoSQL-Vector Databases"},
    {"id": 42, "slug": "nosql-multi-model-databases",             "name": "NoSQL-Multi Model Databases"},
    {"id": 43, "slug": "newsql",                                  "name": "NewSQL"},
    {"id": 45, "slug": "data-lake",                               "name": "データレイク"},
    {"id": 46, "slug": "data-integration",                        "name": "データ連携（ETL/ELT/iPaaS）"},
    {"id": 47, "slug": "data-pipeline",                           "name": "データパイプライン"},
    {"id": 48, "slug": "data-streaming",                          "name": "データストリーミング"},
    {"id": 49, "slug": "metadata-management",                     "name": "メタデータ管理"},
    {"id": 50, "slug": "data-quality-governance",                 "name": "データ品質・ガバナンス"},
    {"id": 51, "slug": "configuration-management",                "name": "構成管理"},
    {"id": 55, "slug": "metrics-monitoring",                      "name": "メトリクス監視"},
    {"id": 56, "slug": "log-monitoring",                          "name": "ログ監視"},
    {"id": 57, "slug": "trace-monitoring",                        "name": "トレース監視"},
    {"id": 58, "slug": "monitoring-dashboard",                    "name": "監視ダッシュボード"},
    {"id": 59, "slug": "infrastructure-network-monitoring",       "name": "インフラ & ネットワーク監視"},
    {"id": 60, "slug": "apm",                                     "name": "APM"},
    {"id": 61, "slug": "log-management",                          "name": "ログ管理"},
    {"id": 62, "slug": "kubernetes-monitoring",                   "name": "Kubernetes監視"},
    {"id": 63, "slug": "rum-synthetic-monitoring",                "name": "RUM & シンセティック監視"},
    {"id": 64, "slug": "error-monitoring",                        "name": "エラー監視"},
    {"id": 65, "slug": "ai-ml-monitoring",                        "name": "AI/ML監視"},
    {"id": 66, "slug": "cloud-monitoring",                        "name": "クラウド監視"},
    {"id": 67, "slug": "network-boundary-defense",                "name": "ネットワーク境界防御"},
    {"id": 68, "slug": "secure-access-communication",             "name": "セキュアアクセス・通信制御"},
    {"id": 69, "slug": "endpoint-protection",                     "name": "エンドポイント保護"},
    {"id": 70, "slug": "mobile-device-management",                "name": "モバイル・端末管理"},
    {"id": 71, "slug": "cloud-environment-protection",            "name": "クラウド環境保護"},
    {"id": 74, "slug": "app-api-defense",                         "name": "アプリ・API防御"},
    {"id": 75, "slug": "security-operations-analysis",            "name": "セキュリティ運用・分析基盤"},
    {"id": 76, "slug": "security-compliance",                     "name": "セキュリティコンプライアンス"},
    {"id": 77, "slug": "data-protection-visibility",              "name": "データ保護・可視化"},
    {"id": 78, "slug": "vulnerability-attack-resistance",         "name": "脆弱性・攻撃耐性評価"},
    {"id": 79, "slug": "cloud-cost-optimization",                 "name": "クラウドコスト最適化"},
    {"id": 80, "slug": "other",                                   "name": "その他"},
    {"id": 82, "slug": "llm-app-framework",                       "name": "LLMアプリ開発フレームワーク"},
    {"id": 83, "slug": "api-management",                          "name": "API管理"},
    {"id": 84, "slug": "local-llm-runtime",                       "name": "ローカルLLM実行環境"},
    {"id": 85, "slug": "inference-optimization",                  "name": "推論最適化"},
    {"id": 86, "slug": "llmops-orchestration",                    "name": "LLMOpsオーケストレーション"},
    {"id": 87, "slug": "experiment-tracking-model-management",    "name": "実験追跡・モデル管理"},
    {"id": 88, "slug": "fine-tuning",                             "name": "ファインチューニング"},
    {"id": 89, "slug": "llm-quality-evaluation",                  "name": "LLM品質評価"},
    {"id": 90, "slug": "prompt-management",                       "name": "プロンプト管理"},
]

# キャッシュ（セッション内で categories を再利用）
_categories_cache: list[dict] | None = None


class FetchError(RuntimeError):
    """HTTPフェッチ失敗を示す例外"""


def fetch_rsc(path: str, *, timeout: float = 15.0, retries: int = 1) -> str:
    """RSCエンドポイントからテキストデータを取得（失敗時は FetchError を raise）"""
    url = f"{BASE_URL}{urllib.parse.quote(path, safe='/?=&')}"
    req = urllib.request.Request(url, headers=HEADERS)
    last_err: Exception | None = None
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read().decode("utf-8", errors="replace")
        except Exception as e:
            last_err = e
            if attempt < retries:
                continue
    raise FetchError(f"{url} の取得に失敗しました: {last_err}") from last_err


def _fetch_rsc_safe(path: str) -> str:
    """スレッド内で使用するRSC取得（sys.exit しない、例外を raise）"""
    url = f"{BASE_URL}{urllib.parse.quote(path, safe='/?=&')}"
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def fetch_html(path: str) -> str:
    """HTMLページを取得（エラー時は例外を raise）"""
    url = f"{BASE_URL}{urllib.parse.quote(path, safe='/?=&')}"
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
    })
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="replace")


def _follow_rsc_redirect(data: str) -> str | None:
    """RSCレスポンスに Next.js リダイレクト指示が含まれていればターゲットパスを返す"""
    m = re.search(r'NEXT_REDIRECT[^"]*?(/categories/[^/;]+/\d+)', data)
    return m.group(1) if m else None


# ─── データ取得関数 ────────────────────────────────────────────

def get_categories() -> list[dict]:
    """カテゴリ一覧を取得（ホームRSCから動的取得、失敗時はフォールバック）"""
    global _categories_cache
    if _categories_cache is not None:
        return _categories_cache

    try:
        data = _fetch_rsc_safe("/")
        cats = re.findall(r'/categories/([^/\s"\']+)/(\d+)', data)
        seen: set[str] = set()
        results: list[dict] = []
        for slug, id_ in cats:
            if slug not in seen:
                seen.add(slug)
                results.append({"id": int(id_), "slug": slug, "name": slug})
        if results:
            _categories_cache = sorted(results, key=lambda x: x["id"])
            return copy.deepcopy(_categories_cache)
    except Exception:
        pass

    _categories_cache = copy.deepcopy(CATEGORIES_FALLBACK)
    return copy.deepcopy(_categories_cache)


def get_tools(category: str) -> list[dict]:
    """カテゴリ内のツール一覧を取得（例: ci-cd/1）"""
    path = f"/categories/{category}"
    data = fetch_rsc(path)

    # Next.js RSCリダイレクトを検出してフォロー
    redirect = _follow_rsc_redirect(data)
    if redirect:
        data = fetch_rsc(redirect)
    items = re.findall(
        r'\{"id":(\d+),"name":"([^"]+)","pagePath":"(/products/([^/"]+)/\d+)"[^}]*?"productVendor":\{"name":"([^"]+)"',
        data
    )
    seen = set()
    results = []
    for id_, name, page_path, slug, vendor in items:
        if id_ in seen:
            continue
        seen.add(id_)
        results.append({
            "id": int(id_),
            "name": name,
            "vendor": vendor,
            "slug": slug,
            "url": f"{BASE_URL}{page_path}",
        })
    # フォールバック: 簡易パターン
    if not results:
        items2 = re.findall(
            r'\{"id":(\d+),"name":"([^"]+)","pagePath":"(/products/([^/"]+)/\d+)"',
            data
        )
        seen2 = set()
        for id_, name, page_path, slug in items2:
            if id_ in seen2:
                continue
            seen2.add(id_)
            results.append({
                "id": int(id_),
                "name": name,
                "vendor": "",
                "slug": slug,
                "url": f"{BASE_URL}{page_path}",
            })
    return results


def get_product(tool: str) -> dict:
    """ツール詳細を取得（例: datadog/5）"""
    data = fetch_rsc(f"/products/{tool}")
    # ツール名
    name_m = re.search(r'"name":"([^"]+)","squareLogoUrl"', data)
    name = name_m.group(1) if name_m else tool.split("/")[0]
    # ベンダー（productVendor は id フィールドを含む形式: {"id":N,"name":"..."}）
    vendor_m = re.search(r'"productVendor":\{[^}]*"name":"([^"]+)"', data)
    vendor = vendor_m.group(1) if vendor_m else ""
    # カテゴリ
    cat_m = re.search(r'"technologyCategories":\[.*?"name":"([^"]+)"', data)
    category = cat_m.group(1) if cat_m else ""
    # 利用企業数（フィールド名: useCompanyCount）
    use_count_m = re.search(r'"useCompanyCount":(\d+)', data)
    use_count = use_count_m.group(1) if use_count_m else ""
    # 説明
    desc_m = re.search(r'"description":"([^"]{10,}?)"', data)
    description = desc_m.group(1).replace("\\n", " ").replace("<br>", "").strip()[:200] if desc_m else ""
    # 無料トライアルURL
    trial_m = re.search(r'"freeTrialUrl":"([^"]+)"', data)
    trial_url = trial_m.group(1) if trial_m else ""

    return {
        "name": name,
        "vendor": vendor,
        "category": category,
        "usage_count": use_count,
        "description": description,
        "trial_url": trial_url,
        "url": f"{BASE_URL}/products/{tool}",
    }


def get_reviews(tool: str, limit: int = 20) -> list[dict]:
    """ツールのレビュー一覧を取得（例: datadog/5）"""
    data = fetch_rsc(f"/products/{tool}/reviews")
    # RSC形式: "reviews":[{"id":884,"pagePath":"/products/slug/id/884","title":"タイトル","user":...,"company":{...}
    items = re.findall(
        r'"id":(\d+),"pagePath":"(/products/[^/\"]+/\d+/\d+)","title":"([^"]+)"',
        data
    )
    # companyを取得
    companies = {}
    company_items = re.findall(
        r'"pagePath":"(/products/[^"]+/\d+/\d+)".*?"company":\{[^}]*?"name":"([^"]+)"',
        data
    )
    for path, company in company_items:
        companies[path] = company

    seen = set()
    results = []
    for id_, page_path, title in items:
        if id_ in seen:
            continue
        seen.add(id_)
        results.append({
            "id": int(id_),
            "title": title[:80],
            "company": companies.get(page_path, "")[:40],
            "url": f"{BASE_URL}{page_path}",
        })
        if len(results) >= limit:
            break
    return results


def get_articles(limit: int = 20) -> list[dict]:
    """特集記事一覧を取得"""
    data = fetch_rsc("/articles")
    # RSC形式: {"id":200,"pagePath":"/articles/slug/200","title":"タイトル",...}
    items = re.findall(
        r'"id":(\d+),"pagePath":"(/articles/([^"]+)/\d+)","title":"([^"]+)"',
        data
    )
    seen = set()
    results = []
    for id_, page_path, slug, title in items:
        if id_ in seen:
            continue
        seen.add(id_)
        results.append({
            "id": int(id_),
            "title": title[:80],
            "slug": slug,
            "url": f"{BASE_URL}{page_path}",
        })
        if len(results) >= limit:
            break
    return results


def get_architectures(arch_type: str = "infrastructure", limit: int = 20) -> list[dict]:
    """アーキテクチャ一覧を取得（ページネーション対応）"""
    seen: set[str] = set()
    results: list[dict] = []

    # HTMLから totalPageCount を取得してページ数を確定
    try:
        html_data = fetch_rsc(f"/architectures/{arch_type}")
        total_m = re.search(r'"totalPageCount":(\d+)', html_data)
        total_pages = int(total_m.group(1)) if total_m else 1
    except Exception:
        total_pages = 1

    for page in range(1, total_pages + 1):
        if len(results) >= limit:
            break
        path = f"/architectures/{arch_type}" + (f"?page={page}" if page > 1 else "")
        try:
            data = fetch_rsc(path)
        except Exception:
            break

        # id, title, pagePath を取得
        page_items = re.findall(
            r'"id":(\d+),"title":"([^"]+)","pagePath":"(/companies/[^"]+)"',
            data
        )
        # company を pagePath ごとに紐づけ（pagePath の直後に来る company を取得）
        company_map: dict[str, str] = {}
        for cm in re.finditer(r'"pagePath":"(/companies/[^"]+)".{0,1500}?"company":\{[^}]*?"name":"([^"]+)"', data):
            if cm.group(1) not in company_map:
                company_map[cm.group(1)] = cm.group(2)

        if not page_items:
            continue

        for id_, title, page_path in page_items:
            if id_ in seen:
                continue
            seen.add(id_)
            results.append({
                "id": int(id_),
                "title": title[:80],
                "company": company_map.get(page_path, "")[:40],
                "url": f"{BASE_URL}{page_path}",
            })
            if len(results) >= limit:
                break

    return results


def _fetch_review_date(review_path: str) -> str | None:
    """個別レビューページから publishedAt を取得（取得失敗時は None）"""
    try:
        data = _fetch_rsc_safe(review_path)
        m = re.search(r'"publishedAt":"([^"]+)"', data)
        return m.group(1) if m else None
    except Exception:
        return None


def _parse_dt(iso: str) -> datetime:
    """ISO 8601文字列をUTC datetimeに変換"""
    iso = re.sub(r'(\+\d{2}:\d{2})$', lambda x: x.group(0).replace(':', ''), iso)
    try:
        return datetime.fromisoformat(iso).astimezone(timezone.utc)
    except Exception:
        return datetime.min.replace(tzinfo=timezone.utc)


def get_new_reviews(days: int = 3, limit: int = 30, workers: int = 20) -> list[dict]:
    """
    全製品横断で直近 days 日以内に公開されたレビューを取得する。

    戦略:
    1. 全カテゴリから全製品リストを並列取得
    2. 各製品のレビューページから最新レビューIDを取得（並列）
    3. レビューIDが高い（≒ 最新）ものの個別ページから publishedAt を取得（並列）
    4. 日付フィルタ後に降順ソートして返す
    """
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    print(f"🔍 直近 {days} 日のレビューを検索中... ({cutoff.strftime('%Y-%m-%d')} 以降)", file=sys.stderr)

    # ── Step 1: 全製品を収集 ──────────────────────────────
    def fetch_products_in_cat(cat: dict) -> list[dict]:
        try:
            path = f"/categories/{cat['slug']}/{cat['id']}"
            data = _fetch_rsc_safe(path)
            # Next.js RSCリダイレクトを検出してフォロー
            redirect = _follow_rsc_redirect(data)
            if redirect:
                data = _fetch_rsc_safe(redirect)
            items = re.findall(
                r'"id":(\d+),"name":"([^"]+)","pagePath":"(/products/([^/"]+)/\d+)"',
                data
            )
            seen: set[str] = set()
            out: list[dict] = []
            for id_, name, path, slug in items:
                if id_ not in seen:
                    seen.add(id_)
                    out.append({"id": int(id_), "name": name, "slug": slug, "path": path})
            return out
        except Exception:
            return []

    all_products: dict[int, dict] = {}
    print(f"  → {len(CATEGORIES_FALLBACK)} カテゴリから製品リストを取得中...", file=sys.stderr)
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fetch_products_in_cat, cat): cat for cat in CATEGORIES_FALLBACK}
        for fut in as_completed(futs):
            for p in fut.result():
                all_products.setdefault(p["id"], p)

    products_list = list(all_products.values())
    print(f"  → {len(products_list)} 製品を発見", file=sys.stderr)

    # ── Step 2: 各製品のレビュー一覧 (先頭3件のみ) を並列取得 ──
    def fetch_top_review_ids(product: dict) -> list[dict]:
        """製品のレビューページから先頭3件の (review_path, review_id) を返す"""
        try:
            data = _fetch_rsc_safe(f"{product['path']}/reviews")
            items = re.findall(
                r'"id":(\d+),"pagePath":"(/products/[^/\"]+/\d+/(\d+))"',
                data
            )
            seen: set[str] = set()
            out: list[dict] = []
            for _, page_path, rid in items:
                if rid not in seen:
                    seen.add(rid)
                    out.append({
                        "review_path": page_path,
                        "review_id": int(rid),
                        "product_name": product["name"],
                        "product_slug": product["slug"],
                    })
                if len(out) >= 3:
                    break
            return out
        except Exception:
            return []

    print(f"  → 各製品の最新レビューIDを取得中...", file=sys.stderr)
    review_candidates: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(fetch_top_review_ids, p) for p in products_list]
        for fut in as_completed(futs):
            review_candidates.extend(fut.result())

    # ID が高いほど最新なので、上位を優先（全体の上位 N% を日付確認対象にする）
    review_candidates.sort(key=lambda x: x["review_id"], reverse=True)
    # 日付チェック対象を絞る（上位 200 件を最大とする）
    to_check = review_candidates[:200]
    print(f"  → {len(to_check)} 件の候補を日付確認中...", file=sys.stderr)

    # ── Step 3: 個別レビューページから publishedAt を並列取得 ──
    def fetch_review_with_date(candidate: dict) -> dict | None:
        try:
            data = _fetch_rsc_safe(candidate["review_path"])
        except Exception:
            return None
        pub_m = re.search(r'"publishedAt":"([^"]+)"', data)
        if not pub_m:
            return None
        dt = _parse_dt(pub_m.group(1))
        if dt < cutoff:
            return None
        # RSCデータは etcReviews（関連レビュー）→ メインレビュー の順番で返る。
        # 先頭から re.search すると etcReviews の会社名を誤取得するため、
        # メインレビュー本体 "review":{"id":... のブロックだけを検索範囲にする。
        review_start = data.find('"review":{"id":')
        search_data = data[review_start:review_start + 3000] if review_start > -1 else data
        title_m = re.search(r'"title":"([^"]+)"', search_data)
        company_m = re.search(r'"company":\{[^}]*?"name":"([^"]+)"', search_data)
        return {
            "published_at_dt": dt,
            "published_at": dt.astimezone(timezone(timedelta(hours=9))).strftime("%Y-%m-%d"),
            "title": (title_m.group(1) if title_m else "")[:80],
            "product": candidate["product_name"],
            "company": (company_m.group(1) if company_m else "")[:40],
            "url": f"{BASE_URL}{candidate['review_path']}",
        }

    results: list[dict] = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = [ex.submit(fetch_review_with_date, c) for c in to_check]
        for fut in as_completed(futs):
            r = fut.result()
            if r:
                results.append(r)

    results.sort(key=lambda x: x["published_at_dt"], reverse=True)
    for r in results:
        del r["published_at_dt"]
    return results[:limit]


def search_tools(query: str, limit: int = 10) -> list[dict]:
    """ツールをキーワードで検索 - ホームページの製品リストから名前マッチ"""
    # カテゴリを複数見てマッチするツールを探す
    lq = query.lower()
    results = []
    seen = set()

    # まず全カテゴリから名前マッチを試みる（最大30カテゴリ）
    for cat in CATEGORIES_FALLBACK[:30]:
        if len(results) >= limit:
            break
        try:
            data = fetch_rsc(f"/categories/{cat['slug']}/{cat['id']}")
            items = re.findall(
                r'"id":(\d+),"name":"([^"]+)","pagePath":"(/products/([^/"]+)/\d+)"',
                data
            )
            for id_, name, page_path, slug in items:
                key = f"{slug}/{id_}"
                if key in seen:
                    continue
                if lq in name.lower() or lq in slug.lower():
                    seen.add(key)
                    results.append({
                        "id": int(id_),
                        "name": name,
                        "slug": slug,
                        "category": cat["name"],
                        "url": f"{BASE_URL}{page_path}",
                    })
                    if len(results) >= limit:
                        break
        except Exception:
            continue

    # 直接製品URLを試みる（slug推測）
    if not results:
        guessed_slug = lq.replace(" ", "-").replace("/", "-")
        for suffix in ["", "-1", "-2"]:
            try:
                html = fetch_html(f"/products/{guessed_slug}{suffix}")
                if "<h1" in html and "404" not in html[5000:6000]:
                    m = re.search(r'<h1[^>]*>(.*?)</h1>', html)
                    name = re.sub(r"<[^>]+>", "", m.group(1)).strip() if m else query
                    m2 = re.search(r'href="/products/([^/]+)/(\d+)"', html)
                    if m2:
                        results.append({
                            "id": int(m2.group(2)),
                            "name": name,
                            "slug": m2.group(1),
                            "category": "",
                            "url": f"{BASE_URL}/products/{m2.group(1)}/{m2.group(2)}",
                        })
                    break
            except Exception:
                pass

    if not results:
        print(f"「{query}」に一致するツールが見つかりませんでした。カテゴリ一覧から tools コマンドで検索してください。", file=sys.stderr)
    return results[:limit]


# ─── 出力関数 ────────────────────────────────────────────────────

def print_table(data: list[dict], columns: list[str] | None = None) -> None:
    if not data:
        print("データが見つかりませんでした")
        return
    cols = columns or list(data[0].keys())
    cols = [c for c in cols if c in data[0]]
    widths = {c: max(len(c), max(len(str(row.get(c, ""))) for row in data)) for c in cols}
    sep = "+" + "+".join("-" * (widths[c] + 2) for c in cols) + "+"
    header = "|" + "|".join(f" {c:<{widths[c]}} " for c in cols) + "|"
    print(sep)
    print(header)
    print(sep)
    for row in data:
        line = "|" + "|".join(f" {str(row.get(c, '')):<{widths[c]}} " for c in cols) + "|"
        print(line)
    print(sep)
    print(f"  {len(data)} 件")


def print_json(data: list[dict] | dict) -> None:
    print(json.dumps(data, ensure_ascii=False, indent=2))


def print_csv(data: list[dict], columns: list[str] | None = None) -> None:
    if not data:
        return
    cols = columns or list(data[0].keys())
    cols = [c for c in cols if c in data[0]]
    writer = _csv.writer(sys.stdout, quoting=_csv.QUOTE_MINIMAL)
    writer.writerow(cols)
    for row in data:
        writer.writerow([row.get(c, "") for c in cols])


def print_md(data: list[dict], columns: list[str] | None = None) -> None:
    if not data:
        return
    cols = columns or list(data[0].keys())
    cols = [c for c in cols if c in data[0]]
    print("| " + " | ".join(cols) + " |")
    print("| " + " | ".join("---" for _ in cols) + " |")
    for row in data:
        print("| " + " | ".join(str(row.get(c, "")) for c in cols) + " |")


def output(data: list[dict] | dict, fmt: str, columns: list[str] | None = None) -> None:
    if isinstance(data, dict):
        data = [data]
    if fmt == "json":
        print_json(data)
    elif fmt == "csv":
        print_csv(data, columns)
    elif fmt == "md":
        print_md(data, columns)
    else:
        print_table(data, columns)


# ─── メインCLI ───────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="findy - Findy Tools (findy-tools.io) CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("--format", "-f", choices=["table", "json", "csv", "md"], default="table")
    parser.add_argument("--version", action="version", version="findy 1.0.0")
    sub = parser.add_subparsers(dest="cmd", required=True)

    # categories
    p_cats = sub.add_parser("categories", help="カテゴリ一覧を取得")
    p_cats.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # tools
    p_tools = sub.add_parser("tools", help="カテゴリ内のツール一覧（例: ci-cd/1）")
    p_tools.add_argument("category", help="カテゴリ slug/id（例: ci-cd/1, project-management/15）")
    p_tools.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # product
    p_product = sub.add_parser("product", help="ツール詳細（例: datadog/5）")
    p_product.add_argument("tool", help="ツール slug/id（例: datadog/5, github-actions/366）")
    p_product.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # reviews
    p_reviews = sub.add_parser("reviews", help="ツールのレビュー一覧（例: datadog/5）")
    p_reviews.add_argument("tool", help="ツール slug/id")
    p_reviews.add_argument("--limit", type=int, default=20, help="取得件数（デフォルト: 20）")
    p_reviews.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # new-reviews
    p_new_reviews = sub.add_parser("new-reviews", help="直近N日に公開されたレビュー（全製品横断）")
    p_new_reviews.add_argument("--days", type=int, default=3, help="何日以内を対象にするか（デフォルト: 3）")
    p_new_reviews.add_argument("--limit", type=int, default=30, help="最大取得件数（デフォルト: 30）")
    p_new_reviews.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # articles
    p_articles = sub.add_parser("articles", help="特集記事一覧")
    p_articles.add_argument("--limit", type=int, default=20, help="取得件数（デフォルト: 20）")
    p_articles.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # architectures
    p_arch = sub.add_parser("architectures", help="アーキテクチャ事例一覧")
    p_arch.add_argument("--type", default="infrastructure",
                        choices=["infrastructure", "data", "machine-learning"],
                        help="種別（デフォルト: infrastructure）")
    p_arch.add_argument("--limit", type=int, default=100, help="取得件数（デフォルト: 100、全件取得は999など大きな値を指定）")
    p_arch.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    # search
    p_search = sub.add_parser("search", help="キーワードでツールを検索")
    p_search.add_argument("query", help="検索キーワード（例: datadog, github）")
    p_search.add_argument("--limit", type=int, default=10, help="取得件数（デフォルト: 10）")
    p_search.add_argument("--format", "-f", choices=["table", "json", "csv", "md"])

    args = parser.parse_args()
    fmt = getattr(args, "format", None) or parser.parse_known_args()[0].format or "table"

    if args.cmd == "categories":
        data = get_categories()
        output(data, fmt, ["id", "slug", "name"])

    elif args.cmd == "tools":
        data = get_tools(args.category)
        output(data, fmt, ["id", "name", "vendor", "slug"])

    elif args.cmd == "product":
        data = get_product(args.tool)
        output(data, fmt)

    elif args.cmd == "reviews":
        data = get_reviews(args.tool, args.limit)
        output(data, fmt, ["id", "title", "company"])

    elif args.cmd == "new-reviews":
        data = get_new_reviews(args.days, args.limit)
        output(data, fmt, ["published_at", "title", "product", "company"])

    elif args.cmd == "articles":
        data = get_articles(args.limit)
        output(data, fmt, ["id", "title", "slug"])

    elif args.cmd == "architectures":
        data = get_architectures(args.type, args.limit)
        output(data, fmt, ["id", "title", "company"])

    elif args.cmd == "search":
        data = search_tools(args.query, args.limit)
        output(data, fmt, ["id", "name", "slug", "category"])


if __name__ == "__main__":
    try:
        main()
    except FetchError as e:
        print(f"エラー: {e}", file=sys.stderr)
        sys.exit(1)
