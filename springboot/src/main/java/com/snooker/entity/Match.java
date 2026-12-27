package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.LocalDate;

@Entity
@Table(name = "matches")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Match {
    @Id
    @Column(name = "match_id")
    private Long matchId;

    @Column(name = "edition_id", nullable = false)
    private Long editionId;

    @Column(name = "round")
    private String round;

    @Column(name = "player1_id")
    private Long player1Id;

    @Column(name = "player2_id")
    private Long player2Id;

    @Column(name = "winner_id")
    private Long winnerId;

    @Column(name = "score")
    private String score;

    @Column(name = "match_date")
    private LocalDate matchDate;

    /** 决胜局制，如 31 表示 31 局 16 胜 */
    @Column(name = "best_of")
    private Integer bestOf;

    /** 逐局比分，如 "20-58; 31-90; 56-52" */
    @Column(name = "frame_scores", columnDefinition = "TEXT")
    private String frameScores;
}
