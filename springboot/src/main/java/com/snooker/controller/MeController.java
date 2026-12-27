package com.snooker.controller;

import com.snooker.dto.ApiResponse;
import com.snooker.service.MeService;
import lombok.RequiredArgsConstructor;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/me")
@RequiredArgsConstructor
public class MeController {
    private final MeService meService;

    /** 从 SecurityContext 解析当前登录用户 id（匿名则 401） */
    private Long currentUserId() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        if (auth == null || "anonymousUser".equals(auth.getName())
                || !(auth.getPrincipal() instanceof UserDetails)) {
            throw new ResponseStatusException(HttpStatus.UNAUTHORIZED, "请先登录");
        }
        return meService.userIdByUsername(((UserDetails) auth.getPrincipal()).getUsername());
    }

    @GetMapping("/follows")
    public ApiResponse<List<Map<String, Object>>> follows() {
        return ApiResponse.ok(meService.follows(currentUserId()));
    }

    @PostMapping("/follow/{playerId}")
    public ApiResponse<Map<String, Object>> follow(@PathVariable Long playerId) {
        return ApiResponse.ok(meService.follow(currentUserId(), playerId));
    }

    @DeleteMapping("/follow/{playerId}")
    public ApiResponse<String> unfollow(@PathVariable Long playerId) {
        meService.unfollow(currentUserId(), playerId);
        return ApiResponse.ok("ok");
    }

    @GetMapping("/follow/status")
    public ApiResponse<Map<String, Object>> status(@RequestParam Long playerId) {
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("following", meService.isFollowing(currentUserId(), playerId));
        return ApiResponse.ok(r);
    }

    @GetMapping("/feed")
    public ApiResponse<List<Map<String, Object>>> feed() {
        return ApiResponse.ok(meService.feed(currentUserId()));
    }
}
