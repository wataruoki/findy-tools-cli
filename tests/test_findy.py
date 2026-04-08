import csv
import importlib.util
import io
from datetime import datetime, timedelta, timezone
from pathlib import Path

spec = importlib.util.spec_from_file_location("findy", Path(__file__).resolve().parents[1] / "findy.py")
assert spec and spec.loader
findy = importlib.util.module_from_spec(spec)
spec.loader.exec_module(findy)


def test_get_categories_uses_cache(monkeypatch):
    findy._categories_cache = None
    calls = {"count": 0}

    def fake_fetch(path):
        calls["count"] += 1
        return '/categories/ci-cd/1 /categories/rdbms/2 /categories/ci-cd/1'

    monkeypatch.setattr(findy, "_fetch_rsc_safe", fake_fetch)
    first = findy.get_categories()
    second = findy.get_categories()

    assert calls["count"] == 1
    assert first == second
    assert first[0]["slug"] == "ci-cd"
    assert first[1]["slug"] == "rdbms"


def test_get_tools_follows_redirect_and_dedupes(monkeypatch):
    responses = {
        "/categories/ci-cd/1": '...NEXT_REDIRECT;/categories/ci-cd/1"...',
        "/categories/ci-cd/1": '{"id":1,"name":"A","pagePath":"/products/a/1","productVendor":{"name":"V"}}'
                               '{"id":1,"name":"A","pagePath":"/products/a/1","productVendor":{"name":"V"}}',
    }

    # first call should return redirect payload, second should return products payload
    payloads = iter([
        '...NEXT_REDIRECT;/categories/ci-cd/1"...',
        '{"id":1,"name":"A","pagePath":"/products/a/1","productVendor":{"name":"V"}}'
        '{"id":1,"name":"A","pagePath":"/products/a/1","productVendor":{"name":"V"}}',
    ])
    monkeypatch.setattr(findy, "fetch_rsc", lambda _path: next(payloads))

    out = findy.get_tools("ci-cd/1")
    assert len(out) == 1
    assert out[0]["vendor"] == "V"
    assert out[0]["slug"] == "a"


def test_get_new_reviews_filters_by_cutoff_and_limit(monkeypatch):
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(hours=6)).isoformat()
    stale = (now - timedelta(days=10)).isoformat()

    monkeypatch.setattr(
        findy,
        "CATEGORIES_FALLBACK",
        [{"id": 1, "slug": "ci-cd", "name": "CI/CD"}],
    )

    def fake_fetch(path: str) -> str:
        if path == "/categories/ci-cd/1":
            return (
                '"id":100,"name":"ToolA","pagePath":"/products/tool-a/100"'
                '"id":101,"name":"ToolB","pagePath":"/products/tool-b/101"'
            )
        if path == "/products/tool-a/100/reviews":
            return '"id":9001,"pagePath":"/products/tool-a/100/9001"'
        if path == "/products/tool-b/101/reviews":
            return '"id":9000,"pagePath":"/products/tool-b/101/9000"'
        if path == "/products/tool-a/100/9001":
            return f'"publishedAt":"{fresh}","title":"new","company":{{"name":"Acme"}}'
        if path == "/products/tool-b/101/9000":
            return f'"publishedAt":"{stale}","title":"old","company":{{"name":"Beta"}}'
        return ""

    monkeypatch.setattr(findy, "_fetch_rsc_safe", fake_fetch)

    out = findy.get_new_reviews(days=3, limit=10, workers=2)
    assert len(out) == 1
    assert out[0]["title"] == "new"
    assert out[0]["product"] == "ToolA"


def test_print_csv_breaks_when_cell_contains_quote(capsys):
    findy.print_csv([{"title": 'A "quoted" title', "id": 1}], ["id", "title"])
    raw = capsys.readouterr().out

    # Current implementation does not escape embedded quotes and generates invalid CSV.
    with io.StringIO(raw) as buf:
        rows = list(csv.reader(buf))

    assert rows[1][1] == 'A "quoted" title'


def test_company_extraction_non_greedy_avoids_employee_size(monkeypatch):
    """[^}]*? の非貪欲マッチが employeeSize.name ではなく company.name を取得すること"""
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(hours=1)).isoformat()

    # company オブジェクトに employeeSize などのネスト子オブジェクトを含む RSC データ
    rsc_with_nested = (
        f'"review":{{"id":999,"pagePath":"/products/tool-x/1/999",'
        f'"user":{{"id":1}},'
        f'"company":{{"id":5,"pagePath":"/companies/testco/5","name":"正しい会社名","status":"PUBLISH",'
        f'"employeeSize":{{"id":4,"name":"101名〜300名","__typename":"EmployeeSize"}}}},'
        f'"publishedAt":"{fresh}","title":"テストレビュー"}}'
    )

    monkeypatch.setattr(
        findy,
        "CATEGORIES_FALLBACK",
        [{"id": 1, "slug": "test-cat", "name": "Test"}],
    )

    def fake_fetch(path: str) -> str:
        if path == "/categories/test-cat/1":
            return '"id":1,"name":"ToolX","pagePath":"/products/tool-x/1"'
        if path == "/products/tool-x/1/reviews":
            return '"id":999,"pagePath":"/products/tool-x/1/999"'
        if path == "/products/tool-x/1/999":
            return rsc_with_nested
        return ""

    monkeypatch.setattr(findy, "_fetch_rsc_safe", fake_fetch)

    out = findy.get_new_reviews(days=3, limit=10, workers=1)
    assert len(out) == 1
    assert out[0]["company"] == "正しい会社名", (
        f"Expected '正しい会社名' but got '{out[0]['company']}' — "
        "貪欲マッチが employeeSize.name を取得している可能性あり"
    )


def test_company_from_main_review_not_etc_reviews(monkeypatch):
    """etcReviews の company ではなくメインレビュー本体の company を取得すること"""
    now = datetime.now(timezone.utc)
    fresh = (now - timedelta(hours=1)).isoformat()

    # etcReviews が先に来て、メインレビューは後に来る RSC データ
    rsc_with_etc_reviews = (
        # etcReviews セクション（別会社が先に登場）
        '"etcReviews":[{"id":100,"pagePath":"/products/tool-x/1/100",'
        '"user":{"id":99},"company":{"id":99,"name":"別の会社（etcReview）"}},'
        '{"id":101,"pagePath":"/products/tool-x/1/101",'
        '"user":{"id":98},"company":{"id":98,"name":"また別の会社（etcReview）"}}],'
        # メインレビュー本体（後に登場）
        f'"isLoadingReview":false,"review":{{"id":999,"pagePath":"/products/tool-x/1/999",'
        f'"user":{{"id":1}},'
        f'"company":{{"id":5,"name":"正しいメイン会社"}},'
        f'"publishedAt":"{fresh}","title":"メインレビュー"}}'
    )

    monkeypatch.setattr(
        findy,
        "CATEGORIES_FALLBACK",
        [{"id": 1, "slug": "test-cat", "name": "Test"}],
    )

    def fake_fetch(path: str) -> str:
        if path == "/categories/test-cat/1":
            return '"id":1,"name":"ToolX","pagePath":"/products/tool-x/1"'
        if path == "/products/tool-x/1/reviews":
            return '"id":999,"pagePath":"/products/tool-x/1/999"'
        if path == "/products/tool-x/1/999":
            return rsc_with_etc_reviews
        return ""

    monkeypatch.setattr(findy, "_fetch_rsc_safe", fake_fetch)

    out = findy.get_new_reviews(days=3, limit=10, workers=1)
    assert len(out) == 1
    assert out[0]["company"] == "正しいメイン会社", (
        f"Expected '正しいメイン会社' but got '{out[0]['company']}' — "
        "etcReviews の会社名を誤取得している可能性あり"
    )
