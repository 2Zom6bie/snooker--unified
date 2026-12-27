package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.time.LocalDateTime;

@Entity
@Table(name = "head_to_head")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class HeadToHead {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "h2h_id")
    private Long h2hId;

    @Column(name = "player_a_id", nullable = false)
    private Long playerAId;

    @Column(name = "player_b_id", nullable = false)
    private Long playerBId;

    @Column(name = "matches")
    private Integer matches;

    @Column(name = "wins_a")
    private Integer winsA;

    @Column(name = "wins_b")
    private Integer winsB;

    @Column(name = "last_event")
    private String lastEvent;

    @Column(name = "updated_at")
    private LocalDateTime updatedAt;
}
