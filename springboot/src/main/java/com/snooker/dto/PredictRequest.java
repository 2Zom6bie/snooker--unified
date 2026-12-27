package com.snooker.dto;

import lombok.*;

@Data
@NoArgsConstructor
@AllArgsConstructor
public class PredictRequest {
    private String playerA;
    private String playerB;
    private String eventContext;
}
