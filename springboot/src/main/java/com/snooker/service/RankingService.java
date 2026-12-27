package com.snooker.service;

import com.snooker.entity.Player;
import com.snooker.entity.WstRanking;
import com.snooker.repository.PlayerRepository;
import com.snooker.repository.WstRankingRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.util.*;

/**
 * 世界排名：直接读 WST 官方 ranking 快照（wst_ranking 表）。
 * 榜单类型：world / one_year / betvictor / end_of_season / centuries / ast，各有 live 与非 live 两版。
 */
@Service
@RequiredArgsConstructor
public class RankingService {

    private final WstRankingRepository rankingRepository;
    private final PlayerRepository playerRepository;

    /** 榜单索引：当前有哪些榜可看 */
    public Map<String, Object> lists() {
        Map<String, Object> res = new LinkedHashMap<>();
        LocalDate snap = rankingRepository.latestSnapshot();
        res.put("snapshotDate", snap == null ? null : snap.toString());
        List<Map<String, Object>> out = new ArrayList<>();
        if (snap != null) {
            for (Object[] r : rankingRepository.listIndex(snap)) {
                Map<String, Object> m = new LinkedHashMap<>();
                m.put("type", r[0]);
                m.put("name", r[1]);
                m.put("live", r[2]);
                m.put("seasonLabel", r[3]);
                m.put("recalculateAfter", r[4]);
                m.put("count", ((Number) r[5]).intValue());
                out.add(m);
            }
        }
        res.put("lists", out);
        return res;
    }

    /** 某榜单明细：补齐本地球员的中文名、绰号、头像文件名 */
    public Map<String, Object> detail(String type, Boolean live) {
        Map<String, Object> res = new LinkedHashMap<>();
        LocalDate snap = rankingRepository.latestSnapshot();
        res.put("type", type);
        res.put("snapshotDate", snap == null ? null : snap.toString());
        if (snap == null) {
            res.put("rows", List.of());
            return res;
        }
        boolean wantLive = live == null || live;
        List<WstRanking> rows = rankingRepository
                .findByListTypeAndIsLiveAndSnapshotDateOrderByPositionAsc(type, wantLive, snap);
        if (rows.isEmpty() && live == null) {   // 该榜单没有 live 版时退回非 live
            rows = rankingRepository
                    .findByListTypeAndIsLiveAndSnapshotDateOrderByPositionAsc(type, Boolean.FALSE, snap);
        }

        Set<Long> ids = new LinkedHashSet<>();
        for (WstRanking r : rows) {
            if (r.getPlayerId() != null) ids.add(r.getPlayerId());
        }
        Map<Long, Player> pmap = new HashMap<>();
        if (!ids.isEmpty()) {
            playerRepository.findAllById(ids).forEach(p -> pmap.put(p.getPlayerId(), p));
        }

        List<Map<String, Object>> out = new ArrayList<>();
        for (WstRanking r : rows) {
            Player p = r.getPlayerId() == null ? null : pmap.get(r.getPlayerId());
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("position", r.getPosition());
            m.put("playerId", r.getPlayerId());
            m.put("playerName", r.getPlayerName());
            m.put("nameCn", p == null ? null : p.getNameCn());
            m.put("country", r.getCountry());
            m.put("prizeMoney", r.getPrizeMoney());
            m.put("centuriesCount", r.getCenturiesCount());
            m.put("playerAst", r.getPlayerAst());
            m.put("nickname", p == null ? null : p.getNickname());
            m.put("photo", p == null ? null : p.getPhoto());
            out.add(m);
        }
        if (!rows.isEmpty()) {
            WstRanking first = rows.get(0);
            res.put("live", first.getIsLive());
            res.put("name", first.getListName());
            res.put("seasonLabel", first.getSeasonLabel());
            res.put("recalculateAfter", first.getRecalculateAfter());
        }
        res.put("metric", metricOf(type));
        res.put("rows", out);
        return res;
    }

    /** 榜单度量口径：破百数 / 平均出杆时间 / 奖金积分 */
    private String metricOf(String type) {
        if ("centuries".equals(type)) return "centuries";
        if ("ast".equals(type)) return "ast";
        return "money";
    }
}
