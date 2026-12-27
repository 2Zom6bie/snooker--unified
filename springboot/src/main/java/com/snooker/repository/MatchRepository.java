package com.snooker.repository;

import com.snooker.entity.Match;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface MatchRepository extends JpaRepository<Match, Long> {
    List<Match> findByEditionIdOrderByMatchDateAsc(Long editionId);

    @Query("SELECT m FROM Match m WHERE m.editionId = :editionId AND m.round = :round")
    List<Match> findByEditionAndRound(@Param("editionId") Long editionId, @Param("round") String round);

    List<Match> findByRound(String round);

    /** 每届次的代表日期：Final 日期优先，退化到该届最晚 match_date（赛季判定 + 赛季内排序用） */
    @Query(value = "SELECT edition_id, MAX(match_date) AS max_date, "
            + "MIN(CASE WHEN round = 'Final' THEN match_date END) AS final_date "
            + "FROM matches GROUP BY edition_id", nativeQuery = true)
    List<Object[]> dateRangeByEdition();

    @Query("SELECT m FROM Match m WHERE m.player1Id = :p1 AND m.player2Id = :p2 OR m.player1Id = :p2 AND m.player2Id = :p1")
    List<Match> findBetween(@Param("p1") Long p1, @Param("p2") Long p2);

    /** 生涯胜场数（winner_id = 该球员） */
    long countByWinnerId(Long winnerId);

    /** 生涯参赛且有胜者的场数（player1/player2 其一为该球员，且 winner_id 非空） */
    long countByPlayer1IdOrPlayer2IdAndWinnerIdIsNotNull(Long player1Id, Long player2Id);

    /** 关注球员的近期比赛（player1/player2 任一在关注集合内），按比赛日倒序 */
    @Query("SELECT m FROM Match m WHERE m.player1Id IN :ids OR m.player2Id IN :ids ORDER BY m.matchDate DESC")
    List<Match> findRecentByPlayerIds(@Param("ids") List<Long> ids, Pageable pageable);

    /** 某球员的未来赛程（比赛日 >= 今天），按比赛日升序 */
    @Query("SELECT m FROM Match m WHERE (m.player1Id = :pid OR m.player2Id = :pid) AND m.matchDate >= CURRENT_DATE ORDER BY m.matchDate ASC")
    List<Match> findUpcomingByPlayerId(@Param("pid") Long pid);

    /** 某球员自指定日期起的对阵（用于计算当赛季表现），按比赛日倒序 */
    @Query("SELECT m FROM Match m WHERE (m.player1Id = :pid OR m.player2Id = :pid) AND m.matchDate >= :since ORDER BY m.matchDate DESC")
    List<Match> findByPlayerIdSince(@Param("pid") Long pid, @Param("since") java.time.LocalDate since);
}
