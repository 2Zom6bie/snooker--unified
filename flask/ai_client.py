"""大模型客户端：胜率预测 + 新闻摘要。
模型优先级：本地 Ollama（推荐，零成本、数据不出本机）> DeepSeek 兼容云接口 > 确定性可解释模型。
"""
import json
import re
import time
import requests
from config import config
from db import get_player_by_name, get_player_by_id, get_h2h, get_current_rank_by_id, get_recent_form


# Ollama 可达性缓存（避免每次预测都踩 2s 超时）
_ollama_cache = {"ok": None, "ts": 0}
_OLLAMA_TTL = 60


def _ollama_reachable():
    now = time.time()
    if _ollama_cache["ts"] and now - _ollama_cache["ts"] < _OLLAMA_TTL:
        return _ollama_cache["ok"]
    try:
        r = requests.get(f"{config.OLLAMA_HOST}/api/tags", timeout=2)
        ok = r.status_code == 200
    except Exception:
        ok = False
    _ollama_cache.update(ok=ok, ts=now)
    return ok


def _extract_json(text):
    """从模型输出里抠出第一个完整 JSON 对象（模型可能夹带解释文字）。"""
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    s = text.find("{")
    e = text.rfind("}")
    if s != -1 and e != -1 and e > s:
        try:
            return json.loads(text[s:e + 1])
        except Exception:
            return None
    return None


def _call_ollama(system_prompt, user_prompt):
    """Ollama 暴露 OpenAI 兼容 /v1/chat/completions。本地模型可能较慢，超时放宽到 90s。"""
    try:
        resp = requests.post(
            f"{config.OLLAMA_HOST}/v1/chat/completions",
            json={
                "model": config.OLLAMA_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.3,
                "stream": False,
            },
            timeout=90,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"[Ollama] 调用失败: {e}")
        return None


def _call_deepseek(system_prompt, user_prompt):
    if not config.LLM_API_KEY:
        return None
    try:
        resp = requests.post(
            f"{config.LLM_BASE_URL}/chat/completions",
            headers={"Authorization": f"Bearer {config.LLM_API_KEY}",
                     "Content-Type": "application/json"},
            json={
                "model": config.LLM_MODEL,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "temperature": 0.3,
                "response_format": {"type": "json_object"},
            },
            timeout=30,
        )
        resp.raise_for_status()
        return resp.json()["choices"][0]["message"]["content"]
    except Exception as e:
        print(f"[DeepSeek] 调用失败，回退: {e}")
        return None


def _call_llm(system_prompt, user_prompt):
    """按优先级尝试本地 Ollama -> 云接口，返回 JSON 字符串或 None。"""
    if _ollama_reachable():
        raw = _call_ollama(system_prompt, user_prompt)
        if raw:
            return raw
    raw = _call_deepseek(system_prompt, user_prompt)
    return raw


def predict(player_a, player_b, event_context="", lang="zh"):
    """多维可解释预测。

    1) predict_engine.analyse 用本地库算出六维度依据与基准胜率（可解释、可复现）
    2) 若本地 Ollama / 云接口可用，让大模型在「基准胜率 ±6 个百分点」的区间内
       微调并撰写点评；大模型不可用时直接用确定性叙述
    """
    import predict_engine as pe

    pa = _resolve_player(player_a)
    pb = _resolve_player(player_b)
    core = pe.analyse(pa, pb, event_context, lang)

    base = core["win_rate_a"]
    core["model"] = "deterministic-v2"
    core["llm"] = None

    llm = _llm_polish(core, pa, pb, player_a, player_b, event_context, lang)
    if llm:
        adj = llm.get("win_rate_a")
        if isinstance(adj, (int, float)):
            adj = max(base - 6, min(base + 6, float(adj)))
            adj = max(3, min(97, adj))
            core["win_rate_a"] = round(adj, 1)
            core["win_rate_b"] = round(100 - adj, 1)
        if llm.get("commentary"):
            core["narrative"]["llm"] = str(llm["commentary"])[:1200]
        core["commentaryKeys"] = llm.get("commentary_keys") or []
        core["model"] = ("ollama/" + config.OLLAMA_MODEL) if _ollama_reachable() else (
            config.LLM_MODEL if config.LLM_API_KEY else "deterministic-v2")
        core["llm"] = {"used": True, "baseWinRateA": base}

    # 兼容旧字段
    core["factors"] = [_factor_text(core, d, lang) for d in core["dimensions"][:5]]
    core["highlights"] = core["narrative"][lang if lang in core["narrative"] else "zh"]
    return core


def _resolve_player(ref):
    """统一入口：整数/数字串按 player_id 查，其余按名字查。"""
    if isinstance(ref, bool):
        return None
    if isinstance(ref, int):
        return get_player_by_id(ref)
    if isinstance(ref, str) and ref.isdigit():
        return get_player_by_id(ref)
    return get_player_by_name(ref)


def _factor_text(core, d, lang):
    lbl = {"career": ("生涯荣誉", "Career honours"),
           "season": ("当赛季表现", "Current-season form"),
           "scoring": ("得分能力", "Scoring power"),
           "dominance": ("压制对手能力", "Frame dominance"),
           "h2h": ("交手记录", "Head-to-head"),
           "form": ("近期状态", "Recent form"),
           "longMatch": ("长局制战绩", "Long-format record")}.get(d["key"], (d["key"], d["key"]))
    m = {x["k"]: x for x in d["metrics"]}
    bits = []
    for k, mv in list(m.items())[:3]:
        if mv.get("a") is None and mv.get("b") is None:
            continue
        bits.append("%s / %s" % (mv.get("a"), mv.get("b")))
    name = lbl[0] if lang == "zh" else lbl[1]
    return "%s：%s" % (name, " · ".join(bits)) if bits else name


def _llm_polish(core, pa, pb, name_a, name_b, event_context, lang):
    """把结构化事实交给大模型，让它在小范围内微调胜率并写出点评。"""
    if not (_ollama_reachable() or config.LLM_API_KEY):
        return None
    facts = []
    for d in core["dimensions"][:6]:
        facts.append("%s (weight %.2f, rel %.2f): %s" % (
            d["key"], d["weight"], d["rel"],
            "; ".join("%s=%s/%s" % (m["k"], m["a"], m["b"]) for m in d["metrics"])))
    ev = core["event"]
    evtxt = "event not matched in local DB" if not ev.get("matched") else (
        "%s | H2H in event %d-%d | A record %s-%s | B record %s-%s | bestOf %s" % (
            ev.get("name"), ev["headToHead"]["winsA"], ev["headToHead"]["winsB"],
            ev["aRecord"]["win"], ev["aRecord"]["loss"],
            ev["bRecord"]["win"], ev["bRecord"]["loss"],
            (ev.get("format") or {}).get("bestOf")))
    system = ("你是斯诺克数据分析师。只可引用给出的数据，严禁编造。输出 JSON："
              "{\"win_rate_a\": 数字, \"commentary\": \"两到三句中文点评\"}")
    user = ("对阵：%s VS %s\n赛事背景：%s\n局制：%s\n本地模型基准胜率 A=%.1f%%\n"
            "事实依据：\n%s\n赛事专项：%s\n"
            "请在基准值 ±6 个百分点内给出最终 win_rate_a，并写 2-3 句点评（必须点出关键依据）。"
            % (name_a, name_b, event_context or "无",
               (core.get("format") or {}).get("bestOf"), core["win_rate_a"],
               "\n".join(facts), evtxt))
    raw = _call_llm(system, user)
    return _extract_json(raw) if raw else None


def _legacy_predict(player_a, player_b, event_context=""):
    """保留旧实现以便回归对比。"""
    pa = get_player_by_name(player_a)
    pb = get_player_by_name(player_b)

    # 构造结构化 Prompt（依据当赛季数据）
    ctx = _build_context(pa, pb, event_context)
    system = ("你是斯诺克赛事分析专家。基于给定数据，输出 JSON："
              "{\"win_rate_a\": 数字(0-100), \"factors\": [字符串数组, 关键胜负因子], "
              "\"highlights\": \"看点文案\"}。必须可解释、严格依据数据，不要编造。")
    user = (f"对阵：{player_a} VS {player_b}\n赛事背景：{event_context or '无'}\n"
            f"数据上下文：\n{ctx}\n请输出胜率与因子。")
    raw = _call_llm(system, user)
    parsed = _extract_json(raw) if raw else None
    if parsed and isinstance(parsed, dict) and parsed.get("win_rate_a") is not None:
        try:
            wa = float(parsed.get("win_rate_a", 50))
            wa = max(5, min(95, wa))
            return {
                "win_rate_a": round(wa, 1),
                "win_rate_b": round(100 - wa, 1),
                "factors": parsed.get("factors", []) or [],
                "highlights": parsed.get("highlights", "") or "",
                "model": "ollama/" + config.OLLAMA_MODEL if _ollama_reachable() else (config.LLM_MODEL if config.LLM_API_KEY else "deterministic-v1"),
            }
        except Exception:
            pass
    return _fallback(pa, pb, player_a, player_b, event_context)


def _fallback(pa, pb, name_a, name_b, event_context):
    cbA = (pa or {}).get("century_breaks") or 0
    cbB = (pb or {}).get("century_breaks") or 0
    rtA = (pa or {}).get("ranking_titles") or 0
    rtB = (pb or {}).get("ranking_titles") or 0
    tcA = (pa or {}).get("triple_crown_titles") or 0
    tcB = (pb or {}).get("triple_crown_titles") or 0
    sA = cbA * 1.0 + rtA * 12 + tcA * 25
    sB = cbB * 1.0 + rtB * 12 + tcB * 25

    factors = [f"生涯单杆破百：A {cbA} 杆 / B {cbB} 杆",
               f"排名赛冠军：A {rtA} 座 / B {rtB} 座",
               f"三大赛冠军：A {tcA} 座 / B {tcB} 座"]

    if pa and pb:
        h = get_h2h(pa["player_id"], pb["player_id"])
        if h and (h["wins_a"] + h["wins_b"]) > 0:
            a_is_first = pa["player_id"] < pb["player_id"]
            aw = h["wins_a"] if a_is_first else h["wins_b"]
            bw = h["wins_b"] if a_is_first else h["wins_a"]
            total = aw + bw
            ratio = aw / total
            sA += ratio * 60
            sB += (1 - ratio) * 60
            factors.append(f"历史交手 {aw}-{bw}（A 胜率 {ratio*100:.0f}%）")

    if event_context:
        factors.append(f"赛事背景：{event_context}")

    total = sA + sB or 1
    rateA = max(5, min(95, sA / total * 100))
    winner = name_a if rateA >= 50 else name_b
    highlights = (f"综合破百、冠军荣誉与历史交手，{winner} 稍占上风（胜率 {max(rateA, 100-rateA):.1f}%）。"
                  f"建议关注关键球的心理与防守韧性。")
    return {
        "win_rate_a": round(rateA, 1),
        "win_rate_b": round(100 - rateA, 1),
        "factors": factors,
        "highlights": highlights,
        "model": "deterministic-v1",
    }


def _build_context(pa, pb, event_context):
    def fmt(p, name):
        if not p:
            return f"{name}: 无历史数据"
        lines = [f"{name}:"]
        lines.append(f"  生涯破百 {(p.get('century_breaks') or 0)} 杆")
        lines.append(f"  排名赛冠军 {(p.get('ranking_titles') or 0)} 座")
        lines.append(f"  三大赛冠军 {(p.get('triple_crown_titles') or 0)} 座")
        pid = p.get("player_id")
        rk = get_current_rank_by_id(pid)
        if rk:
            lines.append(f"  当赛季世界排名 第{rk.get('position')} 位（奖金 £{(rk.get('prize_money') or 0)}）")
        fm = get_recent_form(pid) if pid else None
        if fm and fm.get("sample"):
            lines.append(f"  近 {fm['sample']} 场战绩 {fm['wins']} 胜 {fm['losses']} 负")
        return "\n".join(lines)
    return fmt(pa, "A") + "\n" + fmt(pb, "B")


def summarize(title, content):
    """新闻智能摘要。优先大模型，否则抽取式首两句。"""
    if content and len(content) < 30:
        return content, ""
    system = ("你是体育新闻编辑。输出 JSON：{\"summary\": \"一句话摘要\", "
              "\"tags\": \"逗号分隔标签\"}。")
    user = f"标题：{title}\n正文：{content[:2000]}"
    raw = _call_llm(system, user)
    if raw:
        try:
            data = json.loads(raw)
            return data.get("summary", ""), data.get("tags", "")
        except Exception:
            pass
    # 规则兜底：取前两句
    sentences = re.split(r"[。！？!?\n]", content or "")
    sentences = [s.strip() for s in sentences if s.strip()]
    summary = "。".join(sentences[:2]) + ("。" if sentences else "")
    return summary, ""
