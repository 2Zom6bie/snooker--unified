package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.service.RankingService;
import lombok.RequiredArgsConstructor;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/rankings")
@RequiredArgsConstructor
public class RankingController {

    private final RankingService rankingService;

    /** 榜单索引（World Rankings / 1 Year List / BetVictor Series / End of Season / Centuries / AST） */
    @GetMapping
    public ApiResponse<?> lists() {
        return ApiResponse.ok(rankingService.lists());
    }

    /** 某榜单明细；live 省略时优先实时榜 */
    @GetMapping("/{type}")
    public ApiResponse<?> detail(@PathVariable String type,
                                 @RequestParam(required = false) Boolean live) {
        return ApiResponse.ok(rankingService.detail(type, live));
    }
}
