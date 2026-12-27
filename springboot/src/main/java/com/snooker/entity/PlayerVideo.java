package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;
import java.time.LocalDateTime;

/**
 * 球员抖音视频（集锦 / 比赛复盘）。
 * 数据由运营/用户手动录入（系统不爬取抖音），仅存跳转链接，点击后在抖音客户端或网页打开。
 */
@Entity
@Table(name = "player_video",
        indexes = {
                @Index(name = "idx_pv_player", columnList = "player_id"),
                @Index(name = "idx_pv_player_cat", columnList = "player_id,category")
        })
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class PlayerVideo {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    @Column(name = "player_id", nullable = false)
    private Long playerId;

    /** highlights=视频集锦, review=比赛复盘 */
    @Column(name = "category", nullable = false, length = 20)
    private String category;

    @Column(name = "title", length = 255)
    private String title;

    /** 抖音/视频链接（点击跳转客户端或网页） */
    @Column(name = "url", columnDefinition = "TEXT")
    private String url;

    @Column(name = "cover", columnDefinition = "TEXT")
    private String cover;

    @Column(name = "source", length = 100)
    private String source;

    @Column(name = "sort_order")
    private Integer sortOrder;

    @Column(name = "created_at")
    private LocalDateTime createdAt;
}
