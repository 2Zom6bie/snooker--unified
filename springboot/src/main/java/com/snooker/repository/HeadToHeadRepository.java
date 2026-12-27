package com.snooker.repository;

import com.snooker.entity.HeadToHead;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface HeadToHeadRepository extends JpaRepository<HeadToHead, Long> {
    @Query("SELECT h FROM HeadToHead h WHERE (h.playerAId = :a AND h.playerBId = :b) OR (h.playerAId = :b AND h.playerBId = :a)")
    Optional<HeadToHead> findByPair(@Param("a") Long a, @Param("b") Long b);
}
