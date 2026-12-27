package com.snooker.repository;

import com.snooker.entity.PlayerVideo;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface PlayerVideoRepository extends JpaRepository<PlayerVideo, Long> {
    List<PlayerVideo> findByPlayerIdAndCategoryOrderBySortOrderAsc(Long playerId, String category);
    List<PlayerVideo> findByPlayerIdOrderBySortOrderAsc(Long playerId);
}
