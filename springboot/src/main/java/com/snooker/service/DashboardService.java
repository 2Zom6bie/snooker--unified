package com.snooker.service;

import com.snooker.entity.Event;
import com.snooker.entity.Player;
import com.snooker.repository.EventRepository;
import com.snooker.repository.PlayerRepository;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.*;

/**
 * 可视化大屏聚合数据：
 * 1) 世界第一变迁时间轴（rank_pos=1 的赛季轨迹）
 * 2) 三大赛冠军分布（按球员统计）
 * 3) 球员地域热力图（按国籍聚合破百数）
 * 4) 奖金趋势（按赛事年份的 prize_fund_gbp）
 */
@Service
@RequiredArgsConstructor
public class DashboardService {

    private final PlayerRepository playerRepository;
    private final EventRepository eventRepository;

    @PersistenceContext
    private EntityManager em;

    /** 世界第一变迁：返回 [{season, playerId, playerName}] */
    public List<Map<String, Object>> worldNo1Timeline() {
        List<?> rows = em.createNativeQuery(
                "SELECT rr.season, rr.player_id, p.name_cn, p.name_en " +
                "FROM ranking_record rr JOIN player p ON p.player_id = rr.player_id " +
                "WHERE rr.rank_pos = 1 ORDER BY rr.season ASC")
                .getResultList();
        List<Map<String, Object>> res = new ArrayList<>();
        for (Object o : rows) {
            Object[] r = (Object[]) o;
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("season", r[0]);
            m.put("playerId", r[1]);
            m.put("playerName", r[2] != null ? r[2] : r[3]);
            res.add(m);
        }
        return res;
    }

    /** 三大赛冠军分布 Top */
    public List<Map<String, Object>> tripleCrownDistribution() {
        return playerRepository.findTopByTripleCrown().stream()
                .filter(p -> p.getTripleCrownTitles() != null && p.getTripleCrownTitles() > 0)
                .map(p -> {
                    Map<String, Object> m = new LinkedHashMap<>();
                    m.put("playerId", p.getPlayerId());
                    m.put("name", p.getNameCn() != null ? p.getNameCn() : p.getNameEn());
                    m.put("tripleCrown", p.getTripleCrownTitles());
                    return m;
                }).toList();
    }

    /** 轻量统计：球员总数 + 排名赛冠军总数（大屏顶部数字，避免前端拉全量球员列表） */
    public Map<String, Object> playerStats() {
        Map<String, Object> m = new LinkedHashMap<>();
        List<?> rows = em.createNativeQuery(
                "SELECT COUNT(*), COALESCE(SUM(ranking_titles),0) FROM player").getResultList();
        Object[] r = (Object[]) rows.get(0);
        m.put("playerCount", ((Number) r[0]).longValue());
        m.put("rankTotal", ((Number) r[1]).longValue());
        return m;
    }

    /** 地域热力图：按国籍聚合破百数 */
    public List<Map<String, Object>> nationalityHeatmap() {
        List<Player> players = playerRepository.findAll();
        Map<String, Integer> agg = new LinkedHashMap<>();
        for (Player p : players) {
            String nat = p.getNationality() == null ? "未知" : p.getNationality();
            agg.put(nat, agg.getOrDefault(nat, 0) + (p.getCenturyBreaks() == null ? 0 : p.getCenturyBreaks()));
        }
        List<Map<String, Object>> res = new ArrayList<>();
        agg.forEach((k, v) -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("nationality", k);
            m.put("centuryBreaks", v);
            res.add(m);
        });
        res.sort((x, y) -> Integer.compare((Integer) y.get("centuryBreaks"), (Integer) x.get("centuryBreaks")));
        return res;
    }

    /** 奖金趋势：按赛事分组的逐年 prize_fund_gbp */
    public List<Map<String, Object>> prizeTrend() {
        List<Event> events = eventRepository.findAll();
        List<Map<String, Object>> res = new ArrayList<>();
        for (Event e : events) {
            List<?> rows = em.createNativeQuery(
                    "SELECT year, prize_fund_gbp FROM edition WHERE event_id = ? ORDER BY year ASC")
                    .setParameter(1, e.getEventId()).getResultList();
            List<Map<String, Object>> points = new ArrayList<>();
            for (Object o : rows) {
                Object[] r = (Object[]) o;
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("year", r[0]);
                m.put("prize", r[1]);
                points.add(m);
            }
            if (!points.isEmpty()) {
                Map<String, Object> ev = new LinkedHashMap<>();
                ev.put("eventId", e.getEventId());
                ev.put("eventName", e.getName());
                ev.put("level", e.getLevel());
                ev.put("points", points);
                res.add(ev);
            }
        }
        return res;
    }
}
