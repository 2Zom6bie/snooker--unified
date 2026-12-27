package com.snooker.repository;

import com.snooker.entity.PlayerFollow;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;

@Repository
public interface PlayerFollowRepository extends JpaRepository<PlayerFollow, Long> {
    List<PlayerFollow> findByUserId(Long userId);

    Optional<PlayerFollow> findByUserIdAndPlayerId(Long userId, Long playerId);

    void deleteByUserIdAndPlayerId(Long userId, Long playerId);

    long countByPlayerId(Long playerId);
}
