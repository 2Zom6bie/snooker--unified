# -*- coding: utf-8 -*-
"""新闻标题英文 -> 中文批量机翻，写回 news.title_cn（WSL 内运行，需外网）。

管道（复用 snooker-data/_tmp 的成熟方案）：
  1) MyMemory（免费，质量好，单条翻译）
  2) LibreTranslate 公共实例（MyMemory 配额用尽时，Anubis PoW 授权）
结果写 _tmp/news_title_cn.json 增量缓存，可反复运行续跑；每翻 10 条回写一次 DB。

用法：
  python translate_news.py            # 翻译所有 title_cn 为空的新闻
  python translate_news.py --limit 50 # 只翻 50 条（先小批验证）
"""
import argparse, json, os, re, sys, time, urllib.parse, urllib.request
import pymysql
from db_conf import DB

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = os.path.join(os.path.dirname(HERE), "snooker-data", "_tmp")
CACHE = os.path.join(TMP, "news_title_cn.json")
sys.path.insert(0, TMP)

MYMEMORY = "https://api.mymemory.translated.net/get"
BAD = ('MYMEMORY WARNING', 'QUERY LENGTH LIMIT', 'INVALID', 'NO QUERY',
       'SLOWDOWN', 'TOO MANY', 'EXCEEDS TEXT LIMIT')

cache = {}
if os.path.exists(CACHE):
    try:
        cache = json.load(open(CACHE, encoding="utf-8"))
    except Exception:
        cache = {}
mymemory_dead = {"v": False}
sess = None


def _bad(t):
    u = (t or "").upper()
    return (not t) or any(b in u for b in BAD)


def tr_mymemory(text):
    p = urllib.parse.urlencode({'q': text, 'langpair': 'en|zh-CN',
                                'de': 'snooker-unified@local.dev'})
    req = urllib.request.Request(MYMEMORY + '?' + p, headers={'User-Agent': 'Mozilla/5.0'})
    with urllib.request.urlopen(req, timeout=25) as r:
        j = json.loads(r.read().decode('utf-8'))
    t = (j.get('responseData') or {}).get('translatedText') or ''
    if _bad(t):
        raise RuntimeError(t[:80])
    return t


def tr_libre(text):
    global sess
    if sess is None:
        from anubis_client import AnubisSession
        sess = AnubisSession('https://translate.disroot.org')
    j = sess.post_json('/translate', {'q': text, 'source': 'en', 'target': 'zh', 'format': 'text'})
    out = j.get('translatedText') or ''
    if _bad(out):
        raise RuntimeError(str(j)[:120])
    return out.strip()


def translate(text):
    if text in cache and cache[text]:
        return cache[text]
    if not mymemory_dead['v']:
        try:
            r = tr_mymemory(text)
            cache[text] = r
            return r
        except Exception as e:
            if 'AVAILABLE FREE TRANSLATIONS' in str(e).upper():
                mymemory_dead['v'] = True
                print('[mymemory] 配额用尽，改用 LibreTranslate', flush=True)
    for _ in range(2):
        try:
            r = tr_libre(text)
            cache[text] = r
            return r
        except Exception:
            time.sleep(3)
    return None


def save_cache():
    os.makedirs(TMP, exist_ok=True)
    json.dump(cache, open(CACHE, 'w', encoding='utf-8'), ensure_ascii=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--limit', type=int, default=0)
    args = ap.parse_args()
    c = pymysql.connect(**DB); cur = c.cursor()
    sql = "SELECT news_id, title FROM news WHERE title_cn IS NULL OR title_cn='' ORDER BY publish_time DESC"
    if args.limit:
        sql += f" LIMIT {args.limit}"
    cur.execute(sql)
    rows = cur.fetchall()
    print(f'待翻译 {len(rows)} 条', flush=True)
    ok = fail = 0
    for i, (nid, title) in enumerate(rows, 1):
        cn = translate(title)
        if cn:
            cur.execute("UPDATE news SET title_cn=%s WHERE news_id=%s", (cn, nid))
            ok += 1
        else:
            fail += 1
            cache[title] = ''  # 标记失败，避免反复重试
        if i % 10 == 0:
            c.commit(); save_cache()
            print(f'  {i}/{len(rows)} ok={ok} fail={fail}', flush=True)
        time.sleep(0.25)
    c.commit(); save_cache()
    print(f'DONE ok={ok} fail={fail}', flush=True)
    c.close()


if __name__ == '__main__':
    main()
