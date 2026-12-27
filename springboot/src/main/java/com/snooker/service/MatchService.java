package com.snooker.service;

import com.snooker.dto.MatchNode;
import com.snooker.entity.Edition;
import com.snooker.entity.Event;
import com.snooker.entity.HeadToHead;
import com.snooker.entity.Match;
import com.snooker.repository.EditionRepository;
import com.snooker.repository.EventRepository;
import com.snooker.repository.HeadToHeadRepository;
import com.snooker.repository.MatchRepository;
import lombok.RequiredArgsConstructor;
import org.springframework.stereotype.Service;

import java.util.*;

@Service
@RequiredArgsConstructor
public class MatchService {

    private final MatchRepository matchRepository;
    private final HeadToHeadRepository headToHeadRepository;
    private final PlayerService playerService;
    private final EditionRepository editionRepository;
    private final EventRepository eventRepository;

    // 轮次从晚到早的顺序，用于回溯构建对阵树（覆盖库里的各种写法）
    private static final List<String> ORDER = List.of(
            "Final", "SF", "Semi-final", "Semi-finals", "Semi Final",
            "QF", "Quarter-final", "Quarter-finals", "Quarter Final",
            "R16", "Last 16", "R32", "Last 32", "R64", "Last 64",
            "R128", "Last 128", "R96", "Last 96", "R80", "Last 80",
            "R48", "Last 48", "R24", "Last 24", "R112", "R144", "R160");

    /**
     * 轮次排序权重：数值越大越晚（资格赛最小，决赛最大）。
     * 支持 R128 / R134 这类任意规模，避免历史赛事的杂牌轮次挤在一起。
     */
    private static int roundRank(String r) {
        if (r == null) return 900;
        String s = r.trim();
        if (s.isEmpty()) return 900;
        String low = s.toLowerCase();
        if (low.startsWith("qualif")) return 0;
        // 第 N 轮（资格赛阶段）：序号越小越早
        java.util.regex.Matcher rd = java.util.regex.Pattern
                .compile("^(?:Round|PreQ)\\s*(\\d+)$", java.util.regex.Pattern.CASE_INSENSITIVE)
                .matcher(s);
        if (rd.matches()) {
            int n = Integer.parseInt(rd.group(1));
            return low.startsWith("preq") ? Math.max(1, n) : 10 + n;
        }
        // R+人数（规模轮）：人数越多越早
        java.util.regex.Matcher m = java.util.regex.Pattern
                .compile("^[Rr](\\d+)$").matcher(s);
        if (m.matches()) {
            int n = Integer.parseInt(m.group(1));
            if (n <= 1) return 100;
            // 用 log2 连续值排序，R96 才会排在 R64 之前（非 2 次幂轮次）
            return 100 - (int) (Math.log(n) / Math.log(2) * 10);
        }
        if (low.equals("final")) return 100;
        if (low.equals("sf") || low.contains("semi")) return 80;
        if (low.equals("qf") || low.contains("quarter")) return 70;
        return 900;   // 小组赛 / 名次赛 / 特殊赛制，统一放最后
    }

    /**
     * 某届赛事的完整对阵图：按轮次从早到晚分列，每场含双方、比分、胜者、逐局比分。
     * 前端据此渲染 bracket；轮次名不标准（历史赛事常见）时按出现顺序兜底排序。
     */
    public Map<String, Object> bracket(Long editionId) {
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("editionId", editionId);
        List<Match> all = matchRepository.findByEditionIdOrderByMatchDateAsc(editionId);
        editionRepository.findById(editionId).ifPresent(ed -> {
            res.put("year", ed.getYear());
            res.put("venue", ed.getVenue());
            if (ed.getEventId() != null) {
                eventRepository.findById(ed.getEventId())
                        .ifPresent(ev -> res.put("eventName", ev.getName()));
            }
        });
        if (all.isEmpty()) {
            res.put("rounds", Collections.emptyList());
            return res;
        }
        Map<String, List<Match>> byRound = new LinkedHashMap<>();
        for (Match m : all) {
            byRound.computeIfAbsent(m.getRound() == null ? "Unknown" : m.getRound(),
                    k -> new ArrayList<>()).add(m);
        }
        List<String> rounds = byRound.keySet().stream()
                .sorted(Comparator.comparingInt(MatchService::roundRank))
                .toList();

        List<Map<String, Object>> out = new ArrayList<>();
        for (String r : rounds) {
            List<Map<String, Object>> ms = new ArrayList<>();
            for (Match m : byRound.get(r)) {
                Map<String, Object> mm = new LinkedHashMap<>();
                mm.put("matchId", m.getMatchId());
                mm.put("round", m.getRound());
                mm.put("player1Id", m.getPlayer1Id());
                mm.put("player1", playerService.nameOf(m.getPlayer1Id()));
                mm.put("player2Id", m.getPlayer2Id());
                mm.put("player2", playerService.nameOf(m.getPlayer2Id()));
                mm.put("winnerId", m.getWinnerId());
                mm.put("winner", playerService.nameOf(m.getWinnerId()));
                mm.put("score", m.getScore());
                mm.put("bestOf", m.getBestOf());
                mm.put("frameScores", m.getFrameScores());
                mm.put("date", m.getMatchDate() == null ? null : m.getMatchDate().toString());
                ms.add(mm);
            }
            Map<String, Object> rr = new LinkedHashMap<>();
            rr.put("name", r);
            rr.put("count", ms.size());
            rr.put("matches", ms);
            out.add(rr);
        }
        res.put("rounds", out);
        // 冠军：Final 的胜者
        for (int i = rounds.size() - 1; i >= 0; i--) {
            if ("Final".equalsIgnoreCase(rounds.get(i))) {
                List<Match> fs = byRound.get(rounds.get(i));
                if (fs.size() == 1 && fs.get(0).getWinnerId() != null) {
                    res.put("championId", fs.get(0).getWinnerId());
                    res.put("champion", playerService.nameOf(fs.get(0).getWinnerId()));
                }
                break;
            }
        }
        return res;
    }

    /** 构建某届赛事的可回溯对阵树（决赛为根，逐层回溯更早轮次） */
    public MatchNode buildTree(Long editionId) {
        List<Match> all = matchRepository.findByEditionIdOrderByMatchDateAsc(editionId);
        if (all.isEmpty()) return null;
        Map<String, List<Match>> byRound = new LinkedHashMap<>();
        for (Match m : all) {
            byRound.computeIfAbsent(m.getRound(), k -> new ArrayList<>()).add(m);
        }
        // 根：Final（无则取轮次最晚的一场）
        Match root = all.stream()
                .filter(m -> "Final".equals(m.getRound()))
                .max(Comparator.comparing(m -> m.getMatchDate() == null ? "" : m.getMatchDate().toString()))
                .orElse(all.get(all.size() - 1));
        return build(root, byRound);
    }

    private MatchNode build(Match m, Map<String, List<Match>> byRound) {
        MatchNode node = MatchNode.builder()
                .matchId(m.getMatchId())
                .round(m.getRound())
                .player1Name(playerService.nameOf(m.getPlayer1Id()))
                .player2Name(playerService.nameOf(m.getPlayer2Id()))
                .winnerName(playerService.nameOf(m.getWinnerId()))
                .score(m.getScore())
                .date(m.getMatchDate() == null ? null : m.getMatchDate().toString())
                .children(new ArrayList<>())
                .build();
        int idx = ORDER.indexOf(m.getRound());
        if (idx >= 0 && idx < ORDER.size() - 1) {
            String prevRound = ORDER.get(idx + 1);
            for (Match prev : byRound.getOrDefault(prevRound, Collections.emptyList())) {
                if (Objects.equals(prev.getWinnerId(), m.getPlayer1Id())
                        || Objects.equals(prev.getWinnerId(), m.getPlayer2Id())) {
                    node.getChildren().add(build(prev, byRound));
                }
            }
        }
        return node;
    }

    /**
     * 两球员交手（H2H）：以 matches 真实统计为准（head_to_head 表仅用于取最近赛事名），
     * 返回总战绩、胜率、按年/按赛事分布与最近交手明细。
     */
    public Map<String, Object> headToHead(Long a, Long b) {
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("playerAId", a);
        res.put("playerBId", b);
        res.put("playerA", playerService.nameOf(a));
        res.put("playerB", playerService.nameOf(b));

        List<Match> list = matchRepository.findBetween(a, b);
        int wa = 0, wb = 0;
        List<Map<String, Object>> detail = new ArrayList<>();
        Map<String, int[]> byYear = new TreeMap<>();   // year -> [winsA, winsB]
        Map<String, int[]> byEvent = new LinkedHashMap<>();
        Map<Long, String> edYear = new HashMap<>();

        List<Match> sorted = new ArrayList<>(list);
        sorted.sort(Comparator.comparing(m -> m.getMatchDate() == null ? "" : m.getMatchDate().toString()));
        Collections.reverse(sorted);

        for (Match m : sorted) {
            Long w = m.getWinnerId();
            boolean aWon = w != null && w.equals(a);
            boolean bWon = w != null && w.equals(b);
            if (aWon) wa++;
            else if (bWon) wb++;
            if (m.getRound() != null && m.getRound().equals("Group")) continue;

            String year = null, evName = null;
            if (m.getEditionId() != null) {
                String y = edYear.get(m.getEditionId());
                if (y == null) {
                    Optional<Edition> ed = editionRepository.findById(m.getEditionId());
                    if (ed.isPresent()) {
                        y = String.valueOf(ed.get().getYear());
                        edYear.put(m.getEditionId(), y);
                        Long evid = ed.get().getEventId();
                        if (evid != null) {
                            evName = eventRepository.findById(evid)
                                    .map(Event::getName).orElse(null);
                        }
                    }
                } else {
                    year = y;
                }
                if (year == null && y != null) year = y;
            }
            if (year != null) {
                byYear.computeIfAbsent(year, k -> new int[2]);
                if (aWon) byYear.get(year)[0]++;
                else if (bWon) byYear.get(year)[1]++;
            }
            if (evName != null) {
                byEvent.computeIfAbsent(evName, k -> new int[2]);
                if (aWon) byEvent.get(evName)[0]++;
                else if (bWon) byEvent.get(evName)[1]++;
            }

            Map<String, Object> mm = new LinkedHashMap<>();
            mm.put("matchId", m.getMatchId());
            mm.put("editionId", m.getEditionId());
            mm.put("year", year);
            mm.put("event", evName);
            mm.put("round", m.getRound());
            mm.put("date", m.getMatchDate() == null ? null : m.getMatchDate().toString());
            mm.put("player1", playerService.nameOf(m.getPlayer1Id()));
            mm.put("player2", playerService.nameOf(m.getPlayer2Id()));
            mm.put("winnerId", w);
            mm.put("winner", playerService.nameOf(w));
            mm.put("score", m.getScore());
            mm.put("bestOf", m.getBestOf());
            detail.add(mm);
        }

        // 权威总数优先取 head_to_head（来自 CueTracker 官方，matches 表本身可能不全）；
        // 仅当无权威记录时才回退到 matches 表本地统计。
        int total;
        Optional<HeadToHead> h2hOpt = headToHeadRepository.findByPair(a, b);
        if (h2hOpt.isPresent() && h2hOpt.get().getMatches() != null && h2hOpt.get().getMatches() > 0) {
            HeadToHead h = h2hOpt.get();
            boolean aIsLo = a.equals(h.getPlayerAId());
            wa = aIsLo ? h.getWinsA() : h.getWinsB();
            wb = aIsLo ? h.getWinsB() : h.getWinsA();
            total = h.getMatches();
        } else {
            total = wa + wb;
        }
        res.put("matches", total);
        res.put("winsA", wa);
        res.put("winsB", wb);
        res.put("winRateA", total > 0 ? round((double) wa / total * 100) : 50.0);
        res.put("winRateB", total > 0 ? round((double) wb / total * 100) : 50.0);
        res.put("matchesLogged", list.size());   // 已收录的逐场明细数（可能小于权威总数）
        h2hOpt.ifPresent(h -> res.put("lastEvent", h.getLastEvent()));

        List<Map<String, Object>> ys = new ArrayList<>();
        byYear.forEach((k, v) -> {
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("year", k);
            m.put("winsA", v[0]);
            m.put("winsB", v[1]);
            ys.add(m);
        });
        res.put("byYear", ys);

        List<Map<String, Object>> evs = new ArrayList<>();
        byEvent.entrySet().stream()
                .sorted((x, y) -> (y.getValue()[0] + y.getValue()[1])
                        - (x.getValue()[0] + x.getValue()[1]))
                .limit(12)
                .forEach(e -> {
                    Map<String, Object> m = new LinkedHashMap<>();
                    m.put("event", e.getKey());
                    m.put("winsA", e.getValue()[0]);
                    m.put("winsB", e.getValue()[1]);
                    evs.add(m);
                });
        res.put("byEvent", evs);
        res.put("recentMatches", detail.stream().limit(40).toList());
        return res;
    }

    private double round(double v) {
        return Math.round(v * 10.0) / 10.0;
    }
}
