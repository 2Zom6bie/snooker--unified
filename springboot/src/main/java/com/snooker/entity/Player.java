package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.LocalDate;
import java.time.LocalDateTime;

@Entity
@Table(name = "player")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Player {
    @Id
    @Column(name = "player_id")
    private Long playerId;

    @Column(name = "name_en", nullable = false)
    private String nameEn;

    @Column(name = "name_cn")
    private String nameCn;

    @Column(name = "nationality")
    private String nationality;

    @Column(name = "born_year")
    private Integer bornYear;

    @Column(name = "century_breaks")
    private Integer centuryBreaks;

    @Column(name = "ranking_titles")
    private Integer rankingTitles;

    @Column(name = "triple_crown_titles")
    private Integer tripleCrownTitles;

    // ===== 单杆统计（由 crawler/import_player_stats.py 从 player_break 聚合）=====

    /** 生涯 50+ 单杆总数 */
    @Column(name = "career_50_plus")
    private Integer career50Plus;

    /** 生涯最高单杆 */
    @Column(name = "career_high_break")
    private Integer careerHighBreak;

    /** 生涯 147 满分杆次数 */
    @Column(name = "career_147")
    private Integer career147;

    /** 当前赛季破百数（WST Centuries Count 榜单快照） */
    @Column(name = "season_centuries")
    private Integer seasonCenturies;

    // ===== WST 官方生涯数据（由 crawler/wst_players.py 抓取 careerStats）=====

    /** 生涯 147 满分杆次数（官方权威值） */
    @Column(name = "career_max_breaks")
    private Integer careerMaxBreaks;

    /** 生涯最高世界排名 */
    @Column(name = "highest_rank")
    private Integer highestRank;

    /** 世锦赛冠军次数 */
    @Column(name = "world_championships")
    private Integer worldChampionships;

    /** 大师赛冠军次数 */
    @Column(name = "masters_titles")
    private Integer mastersTitles;

    /** 英锦赛冠军次数 */
    @Column(name = "uk_championships")
    private Integer ukChampionships;

    /** 排名赛决赛次数 */
    @Column(name = "ranking_finals")
    private Integer rankingFinals;

    /** 生涯总冠军数（含邀请赛、联赛、小型排名赛等所有类型） */
    @Column(name = "total_titles")
    private Integer totalTitles;

    @Column(name = "profile_summary", columnDefinition = "TEXT")
    private String profileSummary;

    // ===== 以下为 WST 官方资料（由 crawler/wst_players.py 抓取）=====

    /** WST 官网球员 UUID，可拼官网球员页 https://www.wst.tv/players/{wstUuid} */
    @Column(name = "wst_uuid")
    private String wstUuid;

    @Column(name = "wst_slug")
    private String wstSlug;

    /** 绰号，如 Mark Allen = "The Pistol" */
    @Column(name = "nickname")
    private String nickname;

    @Column(name = "dob")
    private LocalDate dob;

    /** 转职业年份 */
    @Column(name = "turned_pro")
    private Integer turnedPro;

    /** 头像文件名，前端拼 https://images.gc.wstservices.co.uk/600x600/{photo} */
    @Column(name = "photo")
    private String photo;

    /** 官方生平简介 */
    @Column(name = "bio", columnDefinition = "TEXT")
    private String bio;

    @Column(name = "bio_quote")
    private String bioQuote;

    @Column(name = "bio_quote_source")
    private String bioQuoteSource;

    @Column(name = "profile_updated_at")
    private LocalDateTime profileUpdatedAt;

    @Column(name = "created_at")
    private LocalDateTime createdAt;
}
