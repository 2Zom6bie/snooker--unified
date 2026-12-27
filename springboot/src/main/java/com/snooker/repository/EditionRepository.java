package com.snooker.repository;

import com.snooker.entity.Edition;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.time.LocalDate;

@Repository
public interface EditionRepository extends JpaRepository<Edition, Long> {
    List<Edition> findByEventIdOrderByYearAsc(Long eventId);
    List<Edition> findByYear(Integer year);

    /** 每项赛事的届次数 + 有冠军记录的届次数 */
    @Query(value = "SELECT e.event_id, COUNT(*), "
            + "SUM(CASE WHEN EXISTS (SELECT 1 FROM matches m WHERE m.edition_id = e.edition_id "
            + "AND m.round = 'Final' AND m.winner_id IS NOT NULL) THEN 1 ELSE 0 END) "
            + "FROM edition e GROUP BY e.event_id", nativeQuery = true)
    List<Object[]> statsByEvent();

    /** 按赛事官方日期范围取届次（赛季按需加载）：start_date 落在 [from,to] 内 */
    @Query("SELECT e FROM Edition e WHERE e.startDate >= :from AND e.startDate <= :to")
    List<Edition> findByStartDateBetween(@Param("from") LocalDate from, @Param("to") LocalDate to);

    /** 已有赛事日期的不同起始年（用于生成赛季下拉，避免全表扫描到前端） */
    @Query("SELECT DISTINCT e.startDate FROM Edition e WHERE e.startDate IS NOT NULL ORDER BY e.startDate DESC")
    List<LocalDate> findDistinctStartDates();
}
