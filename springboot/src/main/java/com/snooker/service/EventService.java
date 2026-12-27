package com.snooker.service;

import com.snooker.dto.MatchNode;
import com.snooker.entity.Edition;
import com.snooker.entity.Event;
import com.snooker.entity.Match;
import com.snooker.repository.EditionRepository;
import com.snooker.repository.EventRepository;
import com.snooker.repository.MatchRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.util.*;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;
import java.util.HashMap;
import java.time.LocalDate;

@Service
@RequiredArgsConstructor
public class EventService {

    private final EventRepository eventRepository;
    private final EditionRepository editionRepository;
    private final MatchRepository matchRepository;
    private final PlayerService playerService;

    /** 当赛季赛事等聚合结果的内存快照：避免每次请求都做全表聚合 + N+1 球员查询。
     *  数据由 updater 定时更新（每日 06:30），这里每 5 分钟后台重算一次，请求只读内存。 */
    private volatile List<Map<String, Object>> flatSnapshot = null;
    private volatile long flatSnapshotAt = 0L;
    private static final long FLAT_TTL_MS = 5 * 60 * 1000L;

    public List<Event> list() {
        return eventRepository.findAll();
    }

    public Optional<Event> get(Long id) {
        return eventRepository.findById(id);
    }

    public List<Edition> editions(Long eventId) {
        return editionRepository.findByEventIdOrderByYearAsc(eventId);
    }

    public Optional<Edition> edition(Long id) {
        return editionRepository.findById(id);
    }

    /** 每项赛事的届次数 / 有冠军记录的届次数（列表页用，避免逐项请求） */
    public List<Map<String, Object>> stats() {
        List<Map<String, Object>> res = new ArrayList<>();
        for (Object[] row : editionRepository.statsByEvent()) {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("eventId", ((Number) row[0]).longValue());
            m.put("editions", ((Number) row[1]).longValue());
            m.put("champions", row[2] == null ? 0L : ((Number) row[2]).longValue());
            res.add(m);
        }
        return res;
    }

    /** 全量届次扁平列表（赛季分组页 / 大屏当赛季用）：读内存快照，后台定时重算。
     *  首次访问或快照过期才同步构建一次，之后所有请求都是内存读取，秒开。 */
    public List<Map<String, Object>> allEditionsFlat() {
        List<Map<String, Object>> snap = flatSnapshot;
        if (snap != null && System.currentTimeMillis() - flatSnapshotAt < FLAT_TTL_MS) {
            return snap;
        }
        return rebuildFlatSnapshot();
    }

    /** 后台每 5 分钟刷新快照（@EnableScheduling 已在主类开启）。失败不影响旧快照继续服务。 */
    @Scheduled(fixedDelay = 300000, initialDelay = 30000)
    public void refreshFlatSnapshot() {
        try { rebuildFlatSnapshot(); } catch (Exception ignore) { /* 保留上一版快照 */ }
    }

    private synchronized List<Map<String, Object>> rebuildFlatSnapshot() {
        List<Map<String, Object>> snap = flatSnapshot;
        if (snap != null && System.currentTimeMillis() - flatSnapshotAt < FLAT_TTL_MS) {
            return snap;
        }
        List<Map<String, Object>> built = buildFlat(editionRepository.findAll());
        flatSnapshot = built;
        flatSnapshotAt = System.currentTimeMillis();
        return built;
    }

    /** 按赛季取届次（按需加载）：复用统一赛季归属逻辑，只返回该赛季的数据给前端渲染。
     *  历史 edition 无 start_date，靠 year / 决赛日归属，因此这里按 season 标签过滤全量聚合结果。 */
    public List<Map<String, Object>> editionsBySeason(String season) {
        List<Map<String, Object>> all = allEditionsFlat();
        List<Map<String, Object>> out = new ArrayList<>();
        for (Map<String, Object> m : all) {
            if (season.equals(m.get("season"))) out.add(m);
        }
        return out; // allEditionsFlat 已按赛季倒序 + 赛季内日期升序排好
    }

    /** 可用赛季列表（新赛季在前）：从全量聚合的 season 字段去重，覆盖历史赛季 */
    public List<String> seasons() {
        Set<String> set = new HashSet<>();
        for (Map<String, Object> m : allEditionsFlat()) {
            Object s = m.get("season");
            if (s != null && !"未知赛季".equals(s)) set.add((String) s);
        }
        return set.stream().sorted((a, b) -> Integer.compare(seasonStartOf(b), seasonStartOf(a)))
                .collect(Collectors.toList());
    }

    private static int seasonStartOf(String season) {
        if (season == null) return 0;
        Matcher mm = Pattern.compile("(\\d{4})").matcher(season);
        return mm.find() ? Integer.parseInt(mm.group(1)) : 0;
    }

    /** 把给定 edition 列表组装成扁平 map（event 名/冠军/日期/赛季） */
    private List<Map<String, Object>> buildFlat(List<Edition> eds) {
        Map<Long, Event> evMap = eventRepository.findAll().stream()
                .collect(Collectors.toMap(Event::getEventId, e -> e, (a, b) -> a));
        // 一次查询构建 id->姓名 映射，替代逐场 nameOf() 的 N+1 查询
        Map<Long, String> names = playerService.nameMapById();
        Map<Long, Match> finalMap = new HashMap<>();
        for (Match m : matchRepository.findByRound("Final")) {
            finalMap.putIfAbsent(m.getEditionId(), m); // 每届取首个 Final 作为总冠军
        }
        // 每届代表日期：finalDate 优先，退化到该届最晚 match_date
        Map<Long, LocalDate> sortDateMap = new HashMap<>();
        for (Object[] row : matchRepository.dateRangeByEdition()) {
            Long eid = ((Number) row[0]).longValue();
            // SQL 列顺序: row[1]=max_date, row[2]=final_date（注意别取反）
            LocalDate max = row[1] == null ? null : ((java.sql.Date) row[1]).toLocalDate();
            LocalDate fin = row[2] == null ? null : ((java.sql.Date) row[2]).toLocalDate();
            sortDateMap.put(eid, fin != null ? fin : max);
        }
        List<Map<String, Object>> res = new ArrayList<>();
        for (Edition ed : eds) {
            Map<String, Object> m = new LinkedHashMap<>();
            Event ev = evMap.get(ed.getEventId());
            m.put("editionId", ed.getEditionId());
            m.put("eventId", ed.getEventId());
            m.put("eventName", ev == null ? null : ev.getName());
            m.put("eventType", ev == null ? null : ev.getType());
            m.put("eventLevel", ev == null ? null : ev.getLevel());
            m.put("year", ed.getYear());
            m.put("venue", ed.getVenue());
            m.put("prizeFundGbp", ed.getPrizeFundGbp());
            m.put("startDate", ed.getStartDate() == null ? null : ed.getStartDate().toString());
            m.put("endDate", ed.getEndDate() == null ? null : ed.getEndDate().toString());
            LocalDate sd = sortDateMap.get(ed.getEditionId());
            if (sd == null) sd = ed.getStartDate();
            int seasonStart = sd != null
                    ? (sd.getMonthValue() >= 6 ? sd.getYear() : sd.getYear() - 1)
                    : (ed.getYear() == null ? 0 : ed.getYear());
            m.put("seasonStart", seasonStart);
            m.put("season", seasonLabel(seasonStart));
            m.put("sortDate", sd == null ? null : sd.toString());
            Match f = finalMap.get(ed.getEditionId());
            if (f != null) {
                m.put("championId", f.getWinnerId());
                m.put("champion", names.get(f.getWinnerId()));
                Long ru = Objects.equals(f.getWinnerId(), f.getPlayer1Id())
                        ? f.getPlayer2Id() : f.getPlayer1Id();
                m.put("runnerUp", names.get(ru));
                m.put("score", scoreChampionFirst(f));
                m.put("bestOf", f.getBestOf());
            } else {
                m.put("champion", null);
                m.put("runnerUp", null);
                m.put("score", null);
            }
            res.add(m);
        }
        res.sort((a, b) -> {
            int sa = (Integer) a.get("seasonStart"), sb = (Integer) b.get("seasonStart");
            if (sa != sb) return Integer.compare(sb, sa);
            String da = (String) a.get("sortDate"), db = (String) b.get("sortDate");
            if (da == null && db == null) return 0;
            if (da == null) return 1;
            if (db == null) return -1;
            return da.compareTo(db);
        });
        return res;
    }

    /** 把 player1-player2 顺序的比分转成「冠军在前」展示顺序（仅用于冠军汇总表，不影响签表） */
    private static String scoreChampionFirst(Match f) {
        String s = f.getScore();
        if (s == null || !s.matches("\\d+-\\d+")) return s;
        String[] p = s.split("-");
        // winner==player2 时首位是亚军得分，交换后冠军得分在前
        if (f.getWinnerId() != null && f.getWinnerId().equals(f.getPlayer2Id())
                && !f.getWinnerId().equals(f.getPlayer1Id())) {
            return p[1] + "-" + p[0];
        }
        return s;
    }

    /** 跨年赛季标签：如 2026 -> "2026-27"（以 6 月为新赛季起点，世锦赛在春季收尾） */
    private static String seasonLabel(int start) {
        if (start <= 0) return "未知赛季";
        int end = (start + 1) % 100;
        return start + "-" + (end < 10 ? "0" + end : end);
    }

    /** 历届冠军：从对阵表 Final 轮胜者聚合 */
    public List<Map<String, Object>> champions(Long eventId) {
        List<Edition> eds = editionRepository.findByEventIdOrderByYearAsc(eventId);
        List<Map<String, Object>> res = new ArrayList<>();
        for (Edition ed : eds) {
            List<Match> finals = matchRepository.findByEditionAndRound(ed.getEditionId(), "Final");
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("editionId", ed.getEditionId());
            m.put("year", ed.getYear());
            m.put("venue", ed.getVenue());
            m.put("prizeFundGbp", ed.getPrizeFundGbp());
            if (finals.size() == 1) {
                Match f = finals.get(0);
                m.put("championId", f.getWinnerId());
                m.put("champion", playerService.nameOf(f.getWinnerId()));
                m.put("runnerUp", playerService.nameOf(
                        Objects.equals(f.getWinnerId(), f.getPlayer1Id()) ? f.getPlayer2Id() : f.getPlayer1Id()));
                m.put("score", scoreChampionFirst(f));
            } else if (finals.size() > 1) {
                // 冠军联赛等分组赛制：一届有多个小组决赛，没有唯一总冠军
                m.put("champion", "分组赛制（" + finals.size() + " 场小组决赛）");
                m.put("runnerUp", "—");
                m.put("score", "—");
            } else {
                m.put("champion", "—");
            }
            res.add(m);
        }
        return res;
    }
}
