package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.LocalDate;

/**
 * WST 官方排名榜单的一条排位记录（快照）。
 * 数据来源：rankings.snooker API，包含 World Rankings / 1 Year List / BetVictor Series /
 * End of Season / Centuries Count / Players AST 六类榜单，每类各有 live 与非 live 两版。
 */
@Entity
@Table(name = "wst_ranking")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class WstRanking {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    /** world / one_year / betvictor / end_of_season / centuries / ast */
    @Column(name = "list_type")
    private String listType;

    @Column(name = "list_name")
    private String listName;

    /** 是否为「实时（live）」榜单 */
    @Column(name = "is_live")
    private Boolean isLive;

    /** 赛季标签，如 2026-27（部分榜单无） */
    @Column(name = "season_label")
    private String seasonLabel;

    @Column(name = "recalculate_after")
    private String recalculateAfter;

    @Column(name = "position")
    private Integer position;

    @Column(name = "player_uuid")
    private String playerUuid;

    /** 匹配到的本地 player_id，可能为空（官方有、本地库无） */
    @Column(name = "player_id")
    private Long playerId;

    @Column(name = "player_name")
    private String playerName;

    @Column(name = "country")
    private String country;

    /** 奖金积分（英镑） */
    @Column(name = "prize_money")
    private Long prizeMoney;

    @Column(name = "centuries_count")
    private Integer centuriesCount;

    /** Players AST 榜的平均出杆时间（秒），如 16.2 */
    @Column(name = "player_ast")
    private java.math.BigDecimal playerAst;

    @Column(name = "snapshot_date")
    private LocalDate snapshotDate;
}
