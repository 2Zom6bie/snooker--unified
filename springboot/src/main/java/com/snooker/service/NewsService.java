package com.snooker.service;

import com.snooker.entity.News;
import com.snooker.repository.NewsRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestTemplate;

import java.time.LocalDateTime;
import java.util.*;

/**
 * 资讯服务：列表 + 新增。新增时若 Flask 大模型中台可达，则调用 /ai/summarize
 * 生成摘要与标签；不可达时保留原文，由人工或定时任务补全。
 */
@Service
@Slf4j
@RequiredArgsConstructor
public class NewsService {

    private final NewsRepository newsRepository;
    private final LiveService liveService;

    @Value("${flask.ai-url:}")
    private String flaskAiUrl;

    private final RestTemplate rest = new RestTemplate();

    public List<News> list() {
        return list(50);
    }

    /** 返回最近 limit 条资讯（默认 50，最大 200） */
    public List<News> list(int limit) {
        int n = Math.min(Math.max(limit, 1), 200);
        return newsRepository.findAll(
                org.springframework.data.domain.PageRequest.of(
                        0, n, org.springframework.data.domain.Sort.by(
                                org.springframework.data.domain.Sort.Direction.DESC, "publishTime"))
        ).getContent();
    }

    public News add(Map<String, Object> body) {
        News n = News.builder()
                .title(str(body.get("title")))
                .source(str(body.get("source")))
                .url(str(body.get("url")))
                .content(str(body.get("content")))
                .tags(str(body.get("tags")))
                .publishTime(body.get("publishTime") != null ? LocalDateTime.parse(str(body.get("publishTime")).replace(" ", "T")) : LocalDateTime.now())
                .createdAt(LocalDateTime.now())
                .build();
        n = newsRepository.save(n);
        summarizeAsync(n);
        liveService.pushNews(n.getTitle(), n.getSource());
        return n;
    }

    private void summarizeAsync(News n) {
        if (flaskAiUrl == null || flaskAiUrl.isBlank() || n.getContent() == null) return;
        new Thread(() -> {
            try {
                HttpHeaders h = new HttpHeaders();
                h.setContentType(MediaType.APPLICATION_JSON);
                Map<String, Object> req = Map.of("title", n.getTitle(), "content", n.getContent());
                ResponseEntity<Map> r = rest.postForEntity(flaskAiUrl + "/ai/summarize", new HttpEntity<>(req, h), Map.class);
                if (r.getStatusCode().is2xxSuccessful() && r.getBody() != null) {
                    Map<?, ?> m = r.getBody();
                    n.setSummary(str(m.get("summary")));
                    n.setTags(str(m.get("tags")) != null ? str(m.get("tags")) : n.getTags());
                    newsRepository.save(n);
                }
            } catch (ResourceAccessException e) {
                log.info("Flask 摘要服务不可达，保留原文摘要");
            } catch (Exception e) {
                log.warn("摘要生成失败: {}", e.getMessage());
            }
        }).start();
    }

    private String str(Object o) { return o == null ? null : o.toString(); }
}
