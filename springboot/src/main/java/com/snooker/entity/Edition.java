package com.snooker.entity;

import jakarta.persistence.*;
import lombok.*;

import java.math.BigDecimal;
import java.time.LocalDate;

@Entity
@Table(name = "edition")
@Data
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class Edition {
    @Id
    @Column(name = "edition_id")
    private Long editionId;

    @Column(name = "event_id", nullable = false)
    private Long eventId;

    @Column(name = "year", nullable = false)
    private Integer year;

    @Column(name = "start_date")
    private LocalDate startDate;

    @Column(name = "end_date")
    private LocalDate endDate;

    @Column(name = "venue")
    private String venue;

    @Column(name = "prize_fund", precision = 14, scale = 2)
    private BigDecimal prizeFund;

    @Column(name = "currency")
    private String currency;

    @Column(name = "prize_fund_gbp", precision = 14, scale = 2)
    private BigDecimal prizeFundGbp;
}
