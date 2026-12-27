package com.snooker.repository;

import com.snooker.entity.RankingRecord;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface RankingRecordRepository extends JpaRepository<RankingRecord, Long> {
    List<RankingRecord> findByPlayerIdOrderBySeasonAsc(Long playerId);

    @Query("SELECT r FROM RankingRecord r WHERE r.playerId = :pid AND r.rankPos = 1 ORDER BY r.season ASC")
    List<RankingRecord> worldNo1(@Param("pid") Long pid);
}
