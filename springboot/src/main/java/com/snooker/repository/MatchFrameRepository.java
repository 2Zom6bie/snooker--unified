package com.snooker.repository;

import com.snooker.entity.MatchFrame;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface MatchFrameRepository extends JpaRepository<MatchFrame, Long> {

    /** 某场比赛的逐局比分，按局号升序 */
    @Query(value = "SELECT match_id, frame_no, player1_score, player2_score, p1_breaks, p2_breaks "
            + "FROM match_frame WHERE match_id = :matchId ORDER BY frame_no ASC", nativeQuery = true)
    List<Object[]> framesByMatch(@Param("matchId") Long matchId);
}
