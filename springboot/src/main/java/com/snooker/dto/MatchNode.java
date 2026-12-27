package com.snooker.dto;

import lombok.*;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class MatchNode {
    private Long matchId;
    private String round;
    private String player1Name;
    private String player2Name;
    private String winnerName;
    private String score;
    private String date;
    private List<MatchNode> children; // 回溯到更早轮次
}
