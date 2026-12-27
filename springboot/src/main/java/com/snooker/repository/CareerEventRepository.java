package com.snooker.repository;

import com.snooker.entity.CareerEvent;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.stereotype.Repository;

import java.util.List;

@Repository
public interface CareerEventRepository extends JpaRepository<CareerEvent, Long> {
    List<CareerEvent> findByPlayerIdOrderByYearAsc(Long playerId);
}
