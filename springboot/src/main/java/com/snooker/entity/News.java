package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.LocalDateTime;

@Entity
@Table(name = "news")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class News {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "news_id")
    private Long newsId;

    @Column(name = "title", nullable = false)
    private String title;

    @Column(name = "title_cn")
    private String titleCn;

    @Column(name = "source")
    private String source;

    @Column(name = "url")
    private String url;

    @Column(name = "content", columnDefinition = "TEXT")
    private String content;

    @Column(name = "summary", columnDefinition = "TEXT")
    private String summary;

    @Column(name = "summary_cn", columnDefinition = "TEXT")
    private String summaryCn;

    @Column(name = "tags")
    private String tags;

    @Column(name = "publish_time")
    private LocalDateTime publishTime;

    @Column(name = "created_at")
    private LocalDateTime createdAt;

    @Column(name = "image_url")
    private String imageUrl;

    @Column(name = "author")
    private String author;
}
