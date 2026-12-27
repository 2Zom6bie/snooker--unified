package com.snooker.service;

import com.snooker.entity.CareerEvent;
import com.snooker.entity.Match;
import com.snooker.entity.Player;
import com.snooker.entity.RankingRecord;
import com.snooker.repository.CareerEventRepository;
import com.snooker.repository.MatchRepository;
import com.snooker.repository.PlayerCareerHighlightRepository;
import com.snooker.repository.PlayerRepository;
import com.snooker.repository.PlayerSeasonStatRepository;
import com.snooker.repository.RankingRecordRepository;
import com.snooker.repository.WstRankingRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.util.*;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
public class PlayerService {

    private final PlayerRepository playerRepository;
    private final CareerEventRepository careerEventRepository;
    private final RankingRecordRepository rankingRecordRepository;
    private final PlayerCareerHighlightRepository highlightRepository;
    private final PlayerSeasonStatRepository seasonStatRepository;
    private final WstRankingRepository wstRankingRepository;
    private final MatchRepository matchRepository;

    public List<Player> list() {
        return playerRepository.findAll();
    }

    public List<Player> search(String kw) {
        if (kw == null || kw.isBlank()) return playerRepository.findAll();
        return playerRepository.search(kw);
    }

    public Optional<Player> get(Long id) {
        return playerRepository.findById(id);
    }

    /** 英文名 -> 中文名映射，只返回已汉化的球员 */
    public List<Map<String, String>> nameMap() {
        return playerRepository.findWithNameCn().stream().map(p -> {
            Map<String, String> m = new java.util.LinkedHashMap<>();
            m.put("nameEn", p.getNameEn());
            m.put("nameCn", p.getNameCn());
            return m;
        }).toList();
    }

    /** id 可能为空（如未记录胜者的历史对阵），这里必须容错而不是抛异常 */
    public String nameOf(Long id) {
        if (id == null) return "—";
        return playerRepository.findById(id)
                .map(p -> p.getNameCn() != null ? p.getNameCn() : p.getNameEn())
                .orElse("未知");
    }

    /** 一次性构建全量 id->显示名 映射，供批量聚合使用（避免逐条 findById 的 N+1 查询） */
    public Map<Long, String> nameMapById() {
        Map<Long, String> m = new HashMap<>();
        for (Player p : playerRepository.findAll()) {
            String nm = p.getNameCn() != null ? p.getNameCn() : p.getNameEn();
            m.put(p.getPlayerId(), nm);
        }
        return m;
    }

    /** 球员详情：基本信息 + 生涯事件 + 排名轨迹 + 登顶世界第一的赛季 + 官方生平/大事记 + 当前排名 */
    public Map<String, Object> detail(Long id) {
        Map<String, Object> res = new LinkedHashMap<>();
        Player player = playerRepository.findById(id).orElseThrow(() -> new NoSuchElementException("球员不存在: " + id));
        List<CareerEvent> career = careerEventRepository.findByPlayerIdOrderByYearAsc(id);
        List<RankingRecord> ranks = rankingRecordRepository.findByPlayerIdOrderBySeasonAsc(id);
        List<RankingRecord> no1 = rankingRecordRepository.worldNo1(id);
        res.put("player", player);
        res.put("careerEvents", career);
        res.put("rankingRecords", ranks);
        res.put("worldNo1Seasons", no1.stream().map(RankingRecord::getSeason).collect(Collectors.toList()));
        // WST 官方：生涯大事记（官网球员页 Career History）
        res.put("careerHighlights", highlightRepository.findByPlayerIdOrderBySortOrderAsc(id));
        // WST 官方：逐赛季单杆统计（50+/破百/147/最高单杆）
        res.put("seasonStats", seasonStatRepository.findByPlayerIdOrderBySeasonDesc(id));
        // 当前（最新快照）世界排名实时名次
        res.put("currentRank", currentRank(id));
        // 生涯胜负：来自本站 matches 对阵库（底层为本地 CSV 数据集），与 WST/CueTracker 共同构成综合档案
        Map<String, Object> rec = new LinkedHashMap<>();
        long wins = matchRepository.countByWinnerId(id);
        long played = matchRepository.countByPlayer1IdOrPlayer2IdAndWinnerIdIsNotNull(id, id);
        rec.put("win", wins);
        rec.put("loss", played - wins);
        rec.put("total", played);
        res.put("careerRecord", rec);
        return res;
    }

    /** 当赛季表现：当前排名 + 本赛季胜负 + 本赛季夺冠 + 近期战绩 */
    public Map<String, Object> season(Long id) {
        Player player = playerRepository.findById(id).orElseThrow(() -> new NoSuchElementException("球员不存在: " + id));
        LocalDate now = LocalDate.now();
        int year = now.getYear();
        int startYear = now.getMonthValue() >= 6 ? year : year - 1;   // 赛季判定：6 月起算新赛季
        String label = startYear + "-" + (startYear + 1);
        LocalDate since = LocalDate.of(startYear, 6, 1);

        List<Match> seasonMatches = matchRepository.findByPlayerIdSince(id, since);
        long win = 0, played = 0;
        List<Map<String, Object>> recent = new ArrayList<>();
        for (Match m : seasonMatches) {
            if (m.getWinnerId() != null) {
                played++;
                if (m.getWinnerId().equals(id)) win++;
            }
            if (recent.size() < 12) {
                Long opp = (m.getPlayer1Id() != null && m.getPlayer1Id().equals(id)) ? m.getPlayer2Id() : m.getPlayer1Id();
                String result = m.getWinnerId() == null ? "-"
                        : (m.getWinnerId().equals(id) ? "W" : (m.getWinnerId().equals(opp) ? "L" : "-"));
                Map<String, Object> it = new LinkedHashMap<>();
                it.put("date", m.getMatchDate() == null ? null : m.getMatchDate().toString());
                it.put("round", m.getRound());
                it.put("score", m.getScore());
                it.put("result", result);
                it.put("opponentId", opp);
                it.put("opponentName", nameOf(opp));
                recent.add(it);
            }
        }
        long loss = played - win;

        List<Map<String, Object>> seasonTitles = careerEventRepository.findByPlayerIdOrderByYearAsc(id).stream()
                .filter(c -> c.getYear() != null && c.getYear() == startYear)
                .map(c -> {
                    Map<String, Object> t = new LinkedHashMap<>();
                    t.put("year", c.getYear());
                    t.put("title", c.getTitle());
                    t.put("type", c.getType());
                    return t;
                }).collect(Collectors.toList());

        Map<String, Object> res = new LinkedHashMap<>();
        res.put("season", label);
        res.put("seasonStart", since.toString());
        res.put("rank", currentRank(id));
        res.put("wins", win);
        res.put("losses", loss);
        res.put("played", played);
        res.put("seasonTitles", seasonTitles);
        res.put("seasonTitleCount", seasonTitles.size());
        res.put("centuryBreaks", player.getCenturyBreaks());
        res.put("recent", recent);
        return res;
    }

    /** 最新快照下的 World Rankings 实时名次（无则 null） */
    private Map<String, Object> currentRank(Long id) {
        return wstRankingRepository
                .findFirstByPlayerIdAndListTypeAndIsLiveOrderBySnapshotDateDesc(id, "world", true)
                .map(r -> {
                    Map<String, Object> m = new LinkedHashMap<>();
                    m.put("position", r.getPosition());
                    m.put("prizeMoney", r.getPrizeMoney());
                    m.put("listName", r.getListName());
                    m.put("snapshotDate", r.getSnapshotDate() == null ? null : r.getSnapshotDate().toString());
                    return m;
                }).orElse(null);
    }
}
