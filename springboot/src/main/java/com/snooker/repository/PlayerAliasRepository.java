package com.snooker.repository;

import com.snooker.entity.PlayerAlias;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.Optional;

@Repository
public interface PlayerAliasRepository extends JpaRepository<PlayerAlias, Long> {
    @Query("SELECT a.playerId FROM PlayerAlias a WHERE a.alias = :alias")
    Optional<Long> findPlayerIdByAlias(@Param("alias") String alias);
}
