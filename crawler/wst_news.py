"""WST 官网新闻爬虫 —— 走官方 news CMS API（Windows/WSL 均可跑）。

为什么改版：www.wst.tv 是 S3 + CloudFront 上的 Nuxt 2 静态站，
/news 页的 SSR HTML 是「构建期产物」，线上 CDN 缓存长期不刷新
（实测 x-cache: Hit，内容停在 2026-08-02），所以旧版解析 __NUXT__ 抓不到新新闻。

站点前端 hydrate 后其实是从官方 CMS API 取数的，直接用它：
  列表  GET https://news.cms.web.gc.wstservices.co.uk/v2/search
          ?q=""&page.size=50&page.number=N&sort=publishedDateTime:desc
        JSON:API 结构，data[].attributes 含
          postTitle / publishedDateTime / postCategoryName / postSlug /
          postSummary / listingImageData.location / postAuthor
  正文  GET https://news.cms.web.gc.wstservices.co.uk/v1/{id}
        body[].content[].rowData.widgetData.content = HTML 片段

注意：分页 page.number 从 1 开始（传 0 会报 "from parameter cannot be negative"）。

站点 /news 无有效分页，采用「增量累积」：每次把新抓到的条目并入
snooker-data/wst_news.json，旧条目保留（按 url 去重）。

用法：
  python wst_news.py                 # 抓列表 + 新条目正文（默认 4 页 = 200 条）
  python wst_news.py --list          # 只刷新列表，不抓正文
  python wst_news.py --all           # 强制重抓所有条目正文
  python wst_news.py --pages 8       # 翻更多页（首次全量或长期未更新时用）
"""
import argparse
import concurrent.futures as cf
import json
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
DATA = os.path.join(os.path.dirname(ROOT), "snooker-data")
OUT = os.path.join(DATA, "wst_news.json")

BASE = "https://www.wst.tv"
API = "https://news.cms.web.gc.wstservices.co.uk"
LIST_URL = (API + "/v2/search?q=%22%22&page.size=50&page.number={n}"
            "&sort=publishedDateTime:desc")
DETAIL_URL = API + "/v1/{id}"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-GB,en;q=0.9",
    "Origin": "https://www.wst.tv",
    "Referer": "https://www.wst.tv/",
}

# S3 直链会被 403，官网展示统一走 CDN 缩略图
CDN_PREFIX = "https://images.gc.wstservices.co.uk/1200x675/"


def get_json(url, retries=3, timeout=40):
    last = None
    for i in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=timeout)
            if r.status_code == 200:
                return r.json()
            last = f"HTTP {r.status_code}"
        except Exception as e:
            last = f"{type(e).__name__}: {e}"
        time.sleep(1.2 * (i + 1))
    print(f"  ! 失败 {url} -> {last}")
    return None


def cdn_url(location):
    if not location:
        return None
    fn = str(location).split("?")[0].rstrip("/").split("/")[-1]
    return (CDN_PREFIX + fn) if fn else None


def pick_image(attrs):
    for k in ("listingImageData", "imageData"):
        d = attrs.get(k)
        if isinstance(d, dict) and d.get("location"):
            return cdn_url(d["location"])
    return None


def post_url(slug):
    """把 postSlug 归一化成 https://www.wst.tv/news/.../"""
    if not slug:
        return None
    s = str(slug).strip()
    if s.startswith("http"):
        return s
    if not s.startswith("/"):
        s = "/" + s
    return BASE + s


def collect_list(pages=4):
    """翻 N 页返回 [{url,id,title,category,publishTime,image,summary,author}]，按 url 去重。"""
    out, seen = [], set()
    for n in range(1, pages + 1):
        data = get_json(LIST_URL.format(n=n))
        if not data:
            break
        items = data.get("data") or []
        if not items:
            break
        for it in items:
            a = it.get("attributes") or {}
            url = post_url(a.get("postSlug"))
            title = (a.get("postTitle") or "").strip()
            if not url or not title or url in seen:
                continue
            seen.add(url)
            out.append({
                "url": url,
                "id": it.get("id"),
                "title": title,
                "category": (a.get("postCategoryName") or "").strip(),
                "publishTime": a.get("publishedDateTime"),
                "image": pick_image(a),
                "summary": (a.get("postSummary") or "").strip() or None,
                "author": (a.get("postAuthor") or "").strip() or None,
            })
    return out


def clean_text(html_body):
    text = BeautifulSoup(html_body, "html.parser").get_text(" ", strip=True)
    return re.sub(r"\s+", " ", text).strip()


def extract_content(payload):
    """从 /v1/{id} 的 body[].content[].rowData.widgetData.content 抽正文 HTML。"""
    parts, author = [], None
    for blk in (payload.get("body") or []):
        for row in (blk or {}).get("content") or []:
            wd = ((row or {}).get("rowData") or {}).get("widgetData") or {}
            c = wd.get("content")
            if isinstance(c, str) and ("<p" in c or len(c) > 60):
                parts.append(c)
            if not author and wd.get("postAuthor"):
                author = wd.get("postAuthor")
    return "\n".join(parts), author


def fetch_detail(item):
    if not item.get("id"):
        return item
    payload = get_json(DETAIL_URL.format(id=item["id"]))
    if not payload:
        return item
    body, author = extract_content(payload)
    if body:
        item["content"] = body
        item["summary"] = clean_text(body)[:500]
    if author:
        item["author"] = author
    return item


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="只刷列表，不抓正文")
    ap.add_argument("--all", action="store_true", help="重抓全部正文")
    ap.add_argument("--pages", type=int, default=4, help="翻页数（每页 50 条）")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()

    print(f"抓取 WST 官方新闻 API（{args.pages} 页 × 50）…")
    items = collect_list(pages=args.pages)
    print(f"  列表 {len(items)} 条")

    old = []
    if os.path.exists(OUT):
        try:
            old = json.load(open(OUT, encoding="utf-8"))
        except Exception:
            old = []
    by_url = {i["url"]: i for i in old if i.get("url")}

    # 保留旧条目的正文/作者（新列表里没有的字段不要覆盖）
    for i in items:
        prev = by_url.get(i["url"])
        if prev:
            for k in ("content", "summary", "author", "id"):
                if not i.get(k) and prev.get(k):
                    i[k] = prev[k]

    fresh = [i for i in items
             if i.get("id") and (args.all or not i.get("summary"))]
    if fresh and not args.list:
        print(f"  抓取 {len(fresh)} 条正文…")
        t0 = time.time()
        with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
            got = list(ex.map(fetch_detail, fresh))
        gotmap = {g["url"]: g for g in got}
        for i in items:
            g = gotmap.get(i["url"])
            if g:
                i.update({k: v for k, v in g.items() if v})
        print(f"  用时 {time.time()-t0:.1f}s，"
              f"有正文 {sum(1 for i in items if i.get('summary'))}/{len(items)}")

    # 历史数据里的 S3 直链统一换成 CDN
    for i in items:
        if i.get("image") and "s3." in i["image"]:
            i["image"] = cdn_url(i["image"])
        by_url[i["url"]] = i

    merged = sorted(by_url.values(),
                    key=lambda x: x.get("publishTime") or "", reverse=True)
    json.dump(merged, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(f"  写入 {OUT}（累计 {len(merged)} 条）")
    for i in merged[:12]:
        print(f"    {str(i.get('publishTime',''))[:10]} "
              f"[{(i.get('category') or '')[:12]:12s}] {i['title'][:56]}")


if __name__ == "__main__":
    sys.exit(main())
