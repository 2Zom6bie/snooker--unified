package com.snooker.dto;

import lombok.*;

import java.util.List;

@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class PredictResponse {
    private String playerA;
    private String playerB;
    private String eventContext;
    private Double winRateA;      // A 胜率 %
    private Double winRateB;      // B 胜率 %
    private List<String> factors; // 关键胜负因子（可解释性）
    private String highlights;    // 看点文案
    private String model;         // 使用的模型
    private String source;        // flask / fallback
}
