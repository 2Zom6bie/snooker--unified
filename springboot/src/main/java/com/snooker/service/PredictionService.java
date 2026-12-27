package com.snooker.service;

import com.snooker.dto.PredictRequest;
import com.snooker.dto.PredictResponse;
import com.snooker.entity.HeadToHead;
import com.snooker.entity.Player;
import com.snooker.entity.Prediction;
import com.snooker.repository.HeadToHeadRepository;
import com.snooker.repository.PlayerRepository;
import com.snooker.repository.PredictionRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestTemplate;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.*;

/**
 * AI 胜率预测：优先调用 Flask 大模型中台（/ai/predict），
 * 失败或无密钥时回退到「确定性可解释」规则模型（基于破百/冠军/交手/排名加权）。
 */
@Service
@Slf4j
@RequiredArgsConstructor
public class PredictionService {

    private final PlayerRepository playerRepository;
    private final HeadToHeadRepository headToHeadRepository;
    private final PredictionRepository predictionRepository;
    private final LiveService liveService;

    @Value("${flask.ai-url:}")
    private String flaskAiUrl;

    private final RestTemplate rest = buildRestTemplate();

    private static RestTemplate buildRestTemplate() {
        RestTemplate rt = new RestTemplate();
        var f = new org.springframework.http.client.SimpleClientHttpRequestFactory();
        f.setConnectTimeout(3000);
        f.setReadTimeout(15000);
        rt.setRequestFactory(f);
        return rt;
    }

    public PredictResponse predict(PredictRequest req) {
        String a = req.getPlayerA();
        String b = req.getPlayerB();
        String ctx = req.getEventContext();

        PredictResponse flaskResp = tryFlask(a, b, ctx);
        PredictResponse resp = (flaskResp != null) ? flaskResp : fallback(a, b, ctx);

        // 落库 + 实时推送
        save(a, b, ctx, resp);
        liveService.pushPrediction(a, b, resp.getWinRateA());
        return resp;
    }

    private PredictResponse tryFlask(String a, String b, String ctx) {
        if (flaskAiUrl == null || flaskAiUrl.isBlank()) return null;
        try {
            HttpHeaders headers = new HttpHeaders();
            headers.setContentType(MediaType.APPLICATION_JSON);
            Map<String, Object> body = Map.of("player_a", a, "player_b", b,
                    "event_context", ctx == null ? "" : ctx);
            HttpEntity<Map<String, Object>> entity = new HttpEntity<>(body, headers);
            ResponseEntity<Map> r = rest.postForEntity(flaskAiUrl + "/ai/predict", entity, Map.class);
            if (r.getStatusCode().is2xxSuccessful() && r.getBody() != null) {
                Map<?, ?> m = r.getBody();
                Double wa = toDouble(m.get("win_rate_a"));
                Double wb = toDouble(m.get("win_rate_b"));
                PredictResponse.PredictResponseBuilder rb = PredictResponse.builder()
                        .playerA(a).playerB(b).eventContext(ctx)
                        .winRateA(wa)
                        .winRateB(wb)
                        .factors(castList(m.get("factors")))
                        .highlights(str(m.get("highlights")))
                        .model(str(m.get("model")))
                        .source("flask");
                if (wb == null && wa != null) {
                    rb.winRateB(round(100 - wa));
                }
                return rb.build();
            }
        } catch (ResourceAccessException | org.springframework.web.client.HttpStatusCodeException e) {
            log.warn("Flask AI 不可达，启用兜底预测: {}", e.getMessage());
        }
        return null;
    }

    /** 确定性可解释预测 */
    private PredictResponse fallback(String a, String b, String ctx) {
        Player pa = resolve(a);
        Player pb = resolve(b);

        int cbA = pa == null ? 0 : (pa.getCenturyBreaks() == null ? 0 : pa.getCenturyBreaks());
        int cbB = pb == null ? 0 : (pb.getCenturyBreaks() == null ? 0 : pb.getCenturyBreaks());
        int rtA = pa == null ? 0 : (pa.getRankingTitles() == null ? 0 : pa.getRankingTitles());
        int rtB = pb == null ? 0 : (pb.getRankingTitles() == null ? 0 : pb.getRankingTitles());
        int tcA = pa == null ? 0 : (pa.getTripleCrownTitles() == null ? 0 : pa.getTripleCrownTitles());
        int tcB = pb == null ? 0 : (pb.getTripleCrownTitles() == null ? 0 : pb.getTripleCrownTitles());

        double sA = cbA * 1.0 + rtA * 12 + tcA * 25;
        double sB = cbB * 1.0 + rtB * 12 + tcB * 25;

        // 交手权重
        String factorsA = "", factorsB = "";
        if (pa != null && pb != null) {
            Optional<HeadToHead> h2h = headToHeadRepository.findByPair(pa.getPlayerId(), pb.getPlayerId());
            if (h2h.isPresent()) {
                HeadToHead h = h2h.get();
                int total = (h.getWinsA() + h.getWinsB());
                if (total > 0) {
                    double ratio = (double) h.getWinsA() / total; // 以 A 视角
                    // A 视角：若 a 的 id < b 的 id, winsA 属于较小 id
                    boolean aIsFirst = pa.getPlayerId() < pb.getPlayerId();
                    double aWinsRatio = aIsFirst ? ratio : 1 - ratio;
                    sA += aWinsRatio * 60;
                    sB += (1 - aWinsRatio) * 60;
                    factorsA = String.format("历史交手 %d-%d（A 胜率 %.0f%%）",
                            aIsFirst ? h.getWinsA() : h.getWinsB(),
                            aIsFirst ? h.getWinsB() : h.getWinsA(),
                            aWinsRatio * 100);
                }
            }
        }

        double sum = sA + sB;
        if (sum <= 0) sum = 1;
        double rateA = Math.max(5, Math.min(95, sA / sum * 100));

        List<String> factors = new ArrayList<>();
        factors.add("生涯单杆破百：A " + cbA + " 杆 / B " + cbB + " 杆");
        factors.add("排名赛冠军：A " + rtA + " 座 / B " + rtB + " 座");
        factors.add("三大赛冠军：A " + tcA + " 座 / B " + tcB + " 座");
        if (!factorsA.isEmpty()) factors.add(factorsA);
        if (ctx != null && !ctx.isBlank()) factors.add("赛事背景：" + ctx);

        String highlights = String.format("综合破百、冠军荣誉与历史交手，%s 稍占上风（胜率 %.1f%%）。建议关注关键球的心理与防守韧性。",
                rateA >= 50 ? a : b, Math.max(rateA, 100 - rateA));

        return PredictResponse.builder()
                .playerA(a).playerB(b).eventContext(ctx)
                .winRateA(round(rateA)).winRateB(round(100 - rateA))
                .factors(factors).highlights(highlights)
                .model("deterministic-v1").source("fallback")
                .build();
    }

    private Player resolve(String name) {
        if (name == null || name.isBlank()) return null;
        List<Player> found = playerRepository.search(name.trim());
        return found.isEmpty() ? null : found.get(0);
    }

    private void save(String a, String b, String ctx, PredictResponse r) {
        try {
            Prediction p = Prediction.builder()
                    .playerA(a).playerB(b).eventContext(ctx)
                    .winRateA(BigDecimal.valueOf(r.getWinRateA()))
                    .factors(String.join(" | ", r.getFactors()))
                    .highlights(r.getHighlights())
                    .model(r.getModel())
                    .createdAt(LocalDateTime.now())
                    .build();
            predictionRepository.save(p);
        } catch (Exception e) {
            log.warn("预测落库失败: {}", e.getMessage());
        }
    }

    public List<Prediction> history() {
        return predictionRepository.findTop20ByOrderByCreatedAtDesc();
    }

    private Double toDouble(Object o) {
        if (o == null) return null;
        if (o instanceof Number n) return n.doubleValue();
        try { return Double.parseDouble(o.toString()); } catch (Exception e) { return null; }
    }

    private String str(Object o) { return o == null ? null : o.toString(); }

    @SuppressWarnings("unchecked")
    private List<String> castList(Object o) {
        if (o == null) return new ArrayList<>();
        if (o instanceof List<?> l) return l.stream().map(String::valueOf).toList();
        return new ArrayList<>();
    }

    private double round(double v) { return Math.round(v * 10.0) / 10.0; }
}
