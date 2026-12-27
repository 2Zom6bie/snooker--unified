package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;
import java.time.LocalDateTime;

@Entity
@Table(name = "player_follow",
        uniqueConstraints = @UniqueConstraint(columnNames = {"user_id", "player_id"}))
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class PlayerFollow {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "id")
    private Long id;

    @Column(name = "user_id", nullable = false)
    private Long userId;

    @Column(name = "player_id", nullable = false)
    private Long playerId;

    @Column(name = "created_at")
    private LocalDateTime createdAt;
}
