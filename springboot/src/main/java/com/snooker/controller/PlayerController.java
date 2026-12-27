package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.entity.PlayerVideo;
import com.snooker.repository.PlayerVideoRepository;
import com.snooker.service.PlayerService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.Collectors;

@RestController
@RequestMapping("/api/players")
@RequiredArgsConstructor
public class PlayerController {

    private final PlayerService playerService;
    private final PlayerVideoRepository videoRepository;

    @GetMapping
    public ApiResponse<?> list(@RequestParam(required = false) String kw) {
        if (kw != null && !kw.isBlank()) return ApiResponse.ok(playerService.search(kw));
        return ApiResponse.ok(playerService.list());
    }

    /** 英文名 -> 中文名映射（只含已汉化的球员，供前端展示用） */
    @GetMapping("/name-map")
    public ApiResponse<?> nameMap() {
        return ApiResponse.ok(playerService.nameMap());
    }

    @GetMapping("/{id}")
    public ApiResponse<Map<String, Object>> detail(@PathVariable Long id) {
        return ApiResponse.ok(playerService.detail(id));
    }

    /** 当赛季表现汇总（当前排名 + 本赛季胜负 + 本赛季夺冠 + 近期战绩） */
    @GetMapping("/{id}/season")
    public ApiResponse<Map<String, Object>> season(@PathVariable Long id) {
        return ApiResponse.ok(playerService.season(id));
    }

    /** 球员抖音视频（集锦/复盘），按分类可选过滤 */
    @GetMapping("/{id}/videos")
    public ApiResponse<List<Map<String, Object>>> videos(@PathVariable Long id,
                                                         @RequestParam(required = false) String category) {
        List<PlayerVideo> list = (category == null || category.isBlank())
                ? videoRepository.findByPlayerIdOrderBySortOrderAsc(id)
                : videoRepository.findByPlayerIdAndCategoryOrderBySortOrderAsc(id, category);
        return ApiResponse.ok(list.stream().map(PlayerController::toMap).collect(Collectors.toList()));
    }

    /** 新增一条球员视频链接（系统不爬取抖音，仅存跳转链接） */
    @PostMapping("/{id}/videos")
    public ApiResponse<Map<String, Object>> addVideo(@PathVariable Long id,
                                                     @RequestBody Map<String, Object> body) {
        PlayerVideo v = PlayerVideo.builder()
                .playerId(id)
                .category(str(body.get("category"), "highlights"))
                .title(str(body.get("title"), null))
                .url(str(body.get("url"), null))
                .cover(str(body.get("cover"), null))
                .source(str(body.get("source"), null))
                .sortOrder(intOr(body.get("sortOrder"), 0))
                .createdAt(LocalDateTime.now())
                .build();
        return ApiResponse.ok(toMap(videoRepository.save(v)));
    }

    private static String str(Object o, String def) {
        return o == null ? def : String.valueOf(o);
    }

    private static int intOr(Object o, int def) {
        if (o == null) return def;
        try { return Integer.parseInt(String.valueOf(o)); } catch (Exception e) { return def; }
    }

    private static Map<String, Object> toMap(PlayerVideo v) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("id", v.getId());
        m.put("playerId", v.getPlayerId());
        m.put("category", v.getCategory());
        m.put("title", v.getTitle());
        m.put("url", v.getUrl());
        m.put("cover", v.getCover());
        m.put("source", v.getSource());
        m.put("sortOrder", v.getSortOrder());
        m.put("createdAt", v.getCreatedAt() == null ? null : v.getCreatedAt().toString());
        return m;
    }
}
