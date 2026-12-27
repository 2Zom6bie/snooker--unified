package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.service.NewsService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/news")
@RequiredArgsConstructor
public class NewsController {

    private final NewsService newsService;

    @GetMapping
    public ApiResponse<List<?>> list(@RequestParam(defaultValue = "50") int limit) {
        return ApiResponse.ok(newsService.list(limit));
    }

    @PostMapping
    public ApiResponse<?> add(@RequestBody Map<String, Object> body) {
        return ApiResponse.ok(newsService.add(body));
    }
}
