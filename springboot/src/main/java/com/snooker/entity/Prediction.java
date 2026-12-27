package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.LocalDateTime;

@Entity
@Table(name = "prediction")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Prediction {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "prediction_id")
    private Long predictionId;

    @Column(name = "player_a", nullable = false)
    private String playerA;

    @Column(name = "player_b", nullable = false)
    private String playerB;

    @Column(name = "event_context")
    private String eventContext;

    @Column(name = "win_rate_a", precision = 5, scale = 2)
    private java.math.BigDecimal winRateA;

    @Column(name = "factors", columnDefinition = "TEXT")
    private String factors;

    @Column(name = "highlights", columnDefinition = "TEXT")
    private String highlights;

    @Column(name = "model")
    private String model;

    @Column(name = "created_at")
    private LocalDateTime createdAt;
}
