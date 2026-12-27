package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

@Entity
@Table(name = "player_alias")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class PlayerAlias {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    @Column(name = "alias_id")
    private Long aliasId;

    @Column(name = "player_id", nullable = false)
    private Long playerId;

    @Column(name = "alias", nullable = false)
    private String alias;

    @Column(name = "source")
    private String source;
}
