package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.service.EventService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.Optional;

@RestController
@RequestMapping("/api/events")
@RequiredArgsConstructor
public class EventController {

    private final EventService eventService;

    @GetMapping
    public ApiResponse<?> list() {
        return ApiResponse.ok(eventService.list());
    }

    @GetMapping("/stats")
    public ApiResponse<?> stats() {
        return ApiResponse.ok(eventService.stats());
    }

    @GetMapping("/{id}")
    public ApiResponse<?> get(@PathVariable Long id) {
        return ApiResponse.ok(eventService.get(id));
    }

    @GetMapping("/{id}/editions")
    public ApiResponse<?> editions(@PathVariable Long id) {
        return ApiResponse.ok(eventService.editions(id));
    }

    @GetMapping("/{id}/champions")
    public ApiResponse<?> champions(@PathVariable Long id) {
        return ApiResponse.ok(eventService.champions(id));
    }

    /** 全量届次（兼容旧调用）：含赛事名/类型/级别 + 该届冠军（Final 胜者） */
    @GetMapping("/editions")
    public ApiResponse<?> editionsAll() {
        return ApiResponse.ok(eventService.allEditionsFlat());
    }

    /** 可用赛季列表（新赛季在前），供历届页按需加载 */
    @GetMapping("/seasons")
    public ApiResponse<?> seasons() {
        return ApiResponse.ok(eventService.seasons());
    }

    /** 按赛季取届次（按需加载）：?season=2026-27 */
    @GetMapping("/editions/by-season")
    public ApiResponse<?> editionsBySeason(@RequestParam String season) {
        return ApiResponse.ok(eventService.editionsBySeason(season));
    }

    @GetMapping("/edition/{id}")
    public ApiResponse<?> edition(@PathVariable Long id) {
        return ApiResponse.ok(eventService.edition(id));
    }
}
