package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Table(name = "career_event")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class CareerEvent {
    @Id
    @Column(name = "career_id")
    private Long careerId;

    @Column(name = "player_id", nullable = false)
    private Long playerId;

    @Column(name = "year")
    private Integer year;

    @Column(name = "type")
    private String type;

    @Column(name = "title")
    private String title;

    @Column(name = "description")
    private String description;
}
