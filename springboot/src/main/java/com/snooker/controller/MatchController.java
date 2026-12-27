package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.dto.MatchNode;
import com.snooker.dto.PredictRequest;
import com.snooker.entity.Edition;
import com.snooker.entity.Event;
import com.snooker.entity.Match;
import com.snooker.entity.Player;
import com.snooker.repository.EditionRepository;
import com.snooker.repository.EventRepository;
import com.snooker.repository.MatchFrameRepository;
import com.snooker.repository.MatchRepository;
import com.snooker.repository.PlayerRepository;
import com.snooker.service.MatchService;
import com.snooker.service.PredictionService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.*;

@RestController
@RequestMapping("/api/matches")
@RequiredArgsConstructor
public class MatchController {

    private final MatchService matchService;
    private final MatchRepository matchRepository;
    private final MatchFrameRepository matchFrameRepository;
    private final PlayerRepository playerRepository;
    private final EditionRepository editionRepository;
    private final EventRepository eventRepository;
    private final PredictionService predictionService;

    @GetMapping("/tree")
    public ApiResponse<MatchNode> tree(@RequestParam Long editionId) {
        return ApiResponse.ok(matchService.buildTree(editionId));
    }

    /** 某届赛事完整对阵图（按轮次分列，含逐局比分） */
    @GetMapping("/bracket")
    public ApiResponse<Map<String, Object>> bracket(@RequestParam Long editionId) {
        return ApiResponse.ok(matchService.bracket(editionId));
    }

    /** 单场比赛的逐局比分（含每局双方得分 + 各自单杆），供比赛详情弹窗展示 */
    @GetMapping("/{id}/frames")
    public ApiResponse<List<Map<String, Object>>> frames(@PathVariable Long id) {
        List<Object[]> rows = matchFrameRepository.framesByMatch(id);
        List<Map<String, Object>> out = new ArrayList<>();
        for (Object[] r : rows) {
            Map<String, Object> f = new LinkedHashMap<>();
            f.put("frameNo", r[1]);
            f.put("player1Score", r[2]);
            f.put("player2Score", r[3]);
            f.put("p1Breaks", r[4]);
            f.put("p2Breaks", r[5]);
            out.add(f);
        }
        return ApiResponse.ok(out);
    }

    @GetMapping("/head-to-head")
    public ApiResponse<Map<String, Object>> headToHead(@RequestParam Long a, @RequestParam Long b) {
        return ApiResponse.ok(matchService.headToHead(a, b));
    }

    /** 某球员未来赛程（比赛前瞻），每条附带对手与 AI 胜率 */
    @GetMapping("/upcoming")
    public ApiResponse<List<Map<String, Object>>> upcoming(@RequestParam Long playerId) {
        List<Match> ms = matchRepository.findUpcomingByPlayerId(playerId);

        Map<Long, String> eventName = new HashMap<>();
        for (Match m : ms) {
            if (m.getEditionId() == null || eventName.containsKey(m.getEditionId())) continue;
            editionRepository.findById(m.getEditionId()).ifPresent(e -> {
                Event ev = eventRepository.findById(e.getEventId()).orElse(null);
                if (ev != null) eventName.put(m.getEditionId(), ev.getName());
            });
        }

        Map<Long, Player> pm = new HashMap<>();
        for (Match m : ms) {
            if (m.getPlayer1Id() != null) pm.putIfAbsent(m.getPlayer1Id(), playerRepository.findById(m.getPlayer1Id()).orElse(null));
            if (m.getPlayer2Id() != null) pm.putIfAbsent(m.getPlayer2Id(), playerRepository.findById(m.getPlayer2Id()).orElse(null));
        }

        List<Map<String, Object>> out = new ArrayList<>();
        for (Match m : ms) {
            Long opp = (m.getPlayer1Id() != null && m.getPlayer1Id().equals(playerId))
                    ? m.getPlayer2Id() : m.getPlayer1Id();
            Player me = pm.get(playerId);
            Player op = pm.get(opp);
            String myName = me != null ? (me.getNameCn() != null ? me.getNameCn() : me.getNameEn()) : "?";
            String oppName = op != null ? (op.getNameCn() != null ? op.getNameCn() : op.getNameEn()) : "?";
            String evName = eventName.get(m.getEditionId());

            Map<String, Object> item = new LinkedHashMap<>();
            item.put("matchId", m.getMatchId());
            item.put("date", m.getMatchDate() == null ? null : m.getMatchDate().toString());
            item.put("round", m.getRound());
            item.put("editionId", m.getEditionId());
            item.put("eventName", evName);
            item.put("opponentId", opp);
            item.put("opponentName", oppName);
            // 附带 AI 胜率（可解释确定性模型）；失败则留空
            try {
                PredictRequest req = new PredictRequest(myName, oppName, evName);
                var pr = predictionService.predict(req);
                item.put("winRateA", pr.getWinRateA());
                item.put("winRateB", pr.getWinRateB());
            } catch (Exception ignore) { /* 预测不可用时不影响赛程展示 */ }
            out.add(item);
        }
        return ApiResponse.ok(out);
    }
}
