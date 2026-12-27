package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.service.DashboardService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.LinkedHashMap;
import java.util.Map;

@RestController
@RequestMapping("/api/dashboard")
@RequiredArgsConstructor
public class DashboardController {

    private final DashboardService dashboardService;

    @GetMapping("/overview")
    public ApiResponse<Map<String, Object>> overview() {
        Map<String, Object> res = new LinkedHashMap<>();
        res.put("worldNo1", dashboardService.worldNo1Timeline());
        res.put("tripleCrown", dashboardService.tripleCrownDistribution());
        res.put("heatmap", dashboardService.nationalityHeatmap());
        res.put("prizeTrend", dashboardService.prizeTrend());
        res.putAll(dashboardService.playerStats());
        return ApiResponse.ok(res);
    }

    @GetMapping("/world-no1")
    public ApiResponse<?> worldNo1() {
        return ApiResponse.ok(dashboardService.worldNo1Timeline());
    }

    @GetMapping("/triple-crown")
    public ApiResponse<?> tripleCrown() {
        return ApiResponse.ok(dashboardService.tripleCrownDistribution());
    }

    @GetMapping("/heatmap")
    public ApiResponse<?> heatmap() {
        return ApiResponse.ok(dashboardService.nationalityHeatmap());
    }

    @GetMapping("/prize-trend")
    public ApiResponse<?> prizeTrend() {
        return ApiResponse.ok(dashboardService.prizeTrend());
    }
}
