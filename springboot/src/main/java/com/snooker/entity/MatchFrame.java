package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

/** 单场逐局比分（match_frame 表，由 crawler/import_frame_scores.py 从 frame_scores 解析写入）。 */
@Entity
@Table(name = "match_frame")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class MatchFrame {

    @Id
    @Column(name = "match_id")
    private Long matchId;

    @Column(name = "frame_no")
    private Integer frameNo;

    @Column(name = "player1_score")
    private Integer player1Score;

    @Column(name = "player2_score")
    private Integer player2Score;

    /** 该局 player1 的单杆（逗号分隔，如 "60,57"），可能为空 */
    @Column(name = "p1_breaks")
    private String p1Breaks;

    /** 该局 player2 的单杆，可能为空 */
    @Column(name = "p2_breaks")
    private String p2Breaks;
}
