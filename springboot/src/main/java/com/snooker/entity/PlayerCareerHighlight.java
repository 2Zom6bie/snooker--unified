package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

/**
 * 球员生涯大事记（官方球员页 Career History 表格的一行）。
 * 数据来源：WST 官方 players API 的 attributes.careerHighlights[]。
 */
@Entity
@Table(name = "player_career_highlight")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class PlayerCareerHighlight {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "highlight_id")
    private Long highlightId;

    @Column(name = "player_id", nullable = false)
    private Long playerId;

    /** 年份，如 2023；官方偶尔为空 */
    @Column(name = "year")
    private Integer year;

    /** 大事记描述，如 "Wins first ranking title at the World Open in China, beating Stephen Lee 10-1" */
    @Column(name = "description", columnDefinition = "TEXT")
    private String description;

    /** 中文机翻描述（英文模式下仍展示 description 原文） */
    @Column(name = "description_cn", columnDefinition = "TEXT")
    private String descriptionCn;

    /** 官方给出的事件顺序，保持原序展示 */
    @Column(name = "sort_order")
    private Integer sortOrder;
}
