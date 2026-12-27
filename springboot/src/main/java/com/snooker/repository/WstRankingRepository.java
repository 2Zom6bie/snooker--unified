package com.snooker.repository;

import com.snooker.entity.WstRanking;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

@Repository
public interface WstRankingRepository extends JpaRepository<WstRanking, Long> {

    /** 最新一次快照日期 */
    @Query("SELECT MAX(r.snapshotDate) FROM WstRanking r")
    LocalDate latestSnapshot();

    /** 榜单索引：类型、名称、是否 live、赛季标签、重算说明、条数 */
    @Query("SELECT r.listType, r.listName, r.isLive, r.seasonLabel, r.recalculateAfter, COUNT(r) "
            + "FROM WstRanking r WHERE r.snapshotDate = :d "
            + "GROUP BY r.listType, r.listName, r.isLive, r.seasonLabel, r.recalculateAfter "
            + "ORDER BY r.listType ASC, r.isLive DESC")
    List<Object[]> listIndex(@Param("d") LocalDate d);

    List<WstRanking> findByListTypeAndIsLiveAndSnapshotDateOrderByPositionAsc(
            String listType, Boolean isLive, LocalDate snapshotDate);

    List<WstRanking> findByPlayerIdAndSnapshotDate(Long playerId, LocalDate snapshotDate);

    Optional<WstRanking> findFirstByPlayerIdAndListTypeAndIsLiveOrderBySnapshotDateDesc(
            Long playerId, String listType, Boolean isLive);
}
