package com.snooker.repository;

import com.snooker.entity.PlayerCareerHighlight;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface PlayerCareerHighlightRepository extends JpaRepository<PlayerCareerHighlight, Long> {

    /** 按官方给出的顺序返回该球员的生涯大事记 */
    List<PlayerCareerHighlight> findByPlayerIdOrderBySortOrderAsc(Long playerId);
}
