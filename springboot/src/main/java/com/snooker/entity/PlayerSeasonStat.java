package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

/** 球员逐赛季单杆统计（player_season_stat 表，由 crawler/wst_players.py 从 WST seasonStats 抓取）。 */
@Entity
@Table(name = "player_season_stat")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class PlayerSeasonStat {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "player_id")
    private Long playerId;

    /** 赛季起始年，如 2026 表示 2026/2027 赛季 */
    @Column(name = "season")
    private Integer season;

    @Column(name = "ranking")
    private Integer ranking;

    @Column(name = "matches_played")
    private Integer matchesPlayed;

    @Column(name = "matches_won")
    private Integer matchesWon;

    @Column(name = "tournaments_won")
    private Integer tournamentsWon;

    @Column(name = "fifty_plus_breaks")
    private Integer fiftyPlusBreaks;

    @Column(name = "hundred_plus_breaks")
    private Integer hundredPlusBreaks;

    @Column(name = "max_breaks")
    private Integer maxBreaks;

    @Column(name = "highest_break")
    private Integer highestBreak;

    @Column(name = "avg_break")
    private java.math.BigDecimal avgBreak;
}
