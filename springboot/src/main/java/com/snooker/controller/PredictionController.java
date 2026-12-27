package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.dto.PredictRequest;
import com.snooker.dto.PredictResponse;
import com.snooker.service.PredictionService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/predictions")
@RequiredArgsConstructor
public class PredictionController {

    private final PredictionService predictionService;

    /** 需要登录（JWT），演示大模型可解释胜率预测 */
    @PostMapping
    public ApiResponse<PredictResponse> predict(@RequestBody PredictRequest req) {
        return ApiResponse.ok(predictionService.predict(req));
    }

    @GetMapping
    public ApiResponse<List<Map<String, Object>>> history() {
        return ApiResponse.ok(predictionService.history().stream().map(p -> {
            Map<String, Object> m = new java.util.LinkedHashMap<>();
            m.put("playerA", p.getPlayerA());
            m.put("playerB", p.getPlayerB());
            m.put("eventContext", p.getEventContext());
            m.put("winRateA", p.getWinRateA());
            m.put("model", p.getModel());
            m.put("createdAt", p.getCreatedAt());
            return m;
        }).toList());
    }
}
