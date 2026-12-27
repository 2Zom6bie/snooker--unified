# -*- coding: utf-8 -*-
"""C4：当前赛季破百数入库。

从 WST rankings API 的 Centuries Count 榜单，把每个球员的当前赛季破百数
写入 player.season_centuries。榜单球员通过 playerID(wst_uuid) 关联本地 player。

运行（WSL 内）：
  python import_season_centuries.py
"""
import json, os, ssl, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_conf import DB
import pymysql

RANKINGS_BASE = "https://rankings.snooker.web.gc.wstservices.co.uk/v2/"
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE


def fetch_json(url, timeout=45):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def main():
    # 找到 Centuries Count 榜单 id
    lst = fetch_json(RANKINGS_BASE)["data"]
    cid = None
    for x in lst:
        nm = (x["attributes"].get("name") or "").lower()
        if "centur" in nm:
            cid = x["id"]
            break
    if not cid:
        print("! 未找到 Centuries Count 榜单")
        return
    print(f"Centuries Count 榜单 id={cid}")

    d = fetch_json(RANKINGS_BASE + cid)
    data = d["data"]
    inc = d.get("included", [])
    # participant id -> playerID(uuid) / name
    part_by_id = {}
    for it in inc:
        if it.get("type") == "participant":
            a = it["attributes"]
            part_by_id[it["id"]] = {
                "uuid": (a.get("media") or {}).get("playerID") or it["id"],
                "name": f"{a.get('firstName','')} {a.get('surname','')}".strip(),
            }

    conn = pymysql.connect(**DB)
    cur = conn.cursor()
    # 先清空旧值（赛季破百是当前快照）
    cur.execute("UPDATE player SET season_centuries = 0")
    n = 0
    for x in data:
        a = x["attributes"]
        cc = a.get("centuriesCount")
        if cc is None:
            continue
        rel = x.get("relationships", {}).get("participant", {}).get("data", {})
        pid_uuid = None
        name = None
        if isinstance(rel, dict):
            info = part_by_id.get(rel.get("id"))
            if info:
                pid_uuid = info["uuid"]
                name = info["name"]
        # 通过 wst_uuid 关联本地 player
        if pid_uuid:
            cur.execute("UPDATE player SET season_centuries=%s WHERE wst_uuid=%s", (cc, pid_uuid))
            if cur.rowcount:
                n += 1
        elif name:
            cur.execute("UPDATE player SET season_centuries=%s WHERE name_en=%s", (cc, name))
            if cur.rowcount:
                n += 1
    conn.commit()

    cur.execute("SELECT COUNT(*) FROM player WHERE season_centuries > 0")
    print(f"已更新 {n} 名球员当前赛季破百（共 {cur.fetchone()[0]} 人 >0）")

    cur.execute("""
        SELECT name_en, name_cn, season_centuries FROM player
        WHERE season_centuries > 0 ORDER BY season_centuries DESC LIMIT 15
    """)
    print("\n当前赛季破百榜 top15:")
    for r in cur.fetchall():
        print(f"  {r[0]} ({r[1]}): {r[2]} 杆")
    conn.close()


if __name__ == "__main__":
    main()
