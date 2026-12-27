package com.snooker.repository;

import com.snooker.entity.PlayerSeasonStat;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface PlayerSeasonStatRepository extends JpaRepository<PlayerSeasonStat, Long> {

    List<PlayerSeasonStat> findByPlayerIdOrderBySeasonDesc(Long playerId);
}
