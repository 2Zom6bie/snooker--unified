package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Table(name = "ranking_record")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class RankingRecord {
    @Id
    @Column(name = "record_id")
    private Long recordId;

    @Column(name = "player_id", nullable = false)
    private Long playerId;

    @Column(name = "season")
    private String season;

    @Column(name = "rank_pos")
    private Integer rankPos;

    @Column(name = "points")
    private Integer points;
}
