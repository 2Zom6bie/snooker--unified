package com.snooker.repository;

import com.snooker.entity.Player;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface PlayerRepository extends JpaRepository<Player, Long> {
    List<Player> findByNameEnContainingIgnoreCase(String kw);
    List<Player> findByNameCnContainingIgnoreCase(String kw);
    List<Player> findByNationality(String nationality);

    @Query("SELECT p FROM Player p WHERE p.nameEn LIKE %:kw% OR p.nameCn LIKE %:kw%")
    List<Player> search(@Param("kw") String kw);

    @Query("SELECT p FROM Player p ORDER BY p.tripleCrownTitles DESC")
    List<Player> findTopByTripleCrown();

    /** 只取有中文名的球员，供前端做英文名->中文名映射（轻量） */
    @Query("SELECT p FROM Player p WHERE p.nameCn IS NOT NULL AND p.nameCn <> ''")
    List<Player> findWithNameCn();
}
