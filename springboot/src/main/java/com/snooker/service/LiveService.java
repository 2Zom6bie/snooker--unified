package com.snooker.service;

import lombok.RequiredArgsConstructor;
import org.springframework.messaging.simp.SimpMessagingTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

import java.time.LocalDateTime;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 动态实时聚合推送：新预测 / 新资讯产生时主动推送前端动态看板；
 * 另以心跳维持 WebSocket 连接活跃度。
 */
@Service
@RequiredArgsConstructor
public class LiveService {

    private final SimpMessagingTemplate template;

    public void broadcast(Map<String, Object> payload) {
        template.convertAndSend("/topic/updates", payload);
    }

    public void pushPrediction(String playerA, String playerB, Double winRateA) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("type", "prediction");
        m.put("playerA", playerA);
        m.put("playerB", playerB);
        m.put("winRateA", winRateA);
        m.put("time", LocalDateTime.now().toString());
        broadcast(m);
    }

    public void pushNews(String title, String source) {
        Map<String, Object> m = new LinkedHashMap<>();
        m.put("type", "news");
        m.put("title", title);
        m.put("source", source);
        m.put("time", LocalDateTime.now().toString());
        broadcast(m);
    }

    // 已移除 60 秒应用层心跳广播：SockJS/STOMP 传输层自带心跳维持连接，
    // 应用层定时广播会让前端一直收到"消息"，导致浏览器任务栏图标持续闪烁。
    // 动态看板仅在有新预测 / 新资讯时推送真实事件。
}
