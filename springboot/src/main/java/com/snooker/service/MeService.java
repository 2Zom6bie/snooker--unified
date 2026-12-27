package com.snooker.service;

import com.snooker.entity.*;
import com.snooker.repository.*;
import lombok.RequiredArgsConstructor;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.Collectors;

@Service
@RequiredArgsConstructor
public class MeService {
    private final PlayerFollowRepository followRepository;
    private final UserRepository userRepository;
    private final PlayerRepository playerRepository;
    private final MatchRepository matchRepository;
    private final EditionRepository editionRepository;
    private final EventRepository eventRepository;

    public Long userIdByUsername(String username) {
        return userRepository.findByUsername(username)
                .orElseThrow(() -> new NoSuchElementException("用户不存在: " + username))
                .getUserId();
    }

    /** 关注列表：返回已关注球员的基本信息（id/中英文名/国籍/wst_slug） */
    public List<Map<String, Object>> follows(Long userId) {
        List<Long> ids = followRepository.findByUserId(userId).stream()
                .map(PlayerFollow::getPlayerId).collect(Collectors.toList());
        if (ids.isEmpty()) return Collections.emptyList();
        Map<Long, Player> pm = playerRepository.findAllById(ids).stream()
                .collect(Collectors.toMap(Player::getPlayerId, p -> p));
        List<Map<String, Object>> out = new ArrayList<>();
        for (Long id : ids) {
            Player p = pm.get(id);
            if (p == null) continue;
            Map<String, Object> m = new LinkedHashMap<>();
            m.put("playerId", p.getPlayerId());
            m.put("nameEn", p.getNameEn());
            m.put("nameCn", p.getNameCn());
            m.put("nationality", p.getNationality());
            m.put("wstSlug", p.getWstSlug());
            out.add(m);
        }
        return out;
    }

    /** 关注（幂等）：已关注则不变，未关注则新建记录 */
    public Map<String, Object> follow(Long userId, Long playerId) {
        followRepository.findByUserIdAndPlayerId(userId, playerId).ifPresentOrElse(
                f -> {},
                () -> {
                    PlayerFollow f = PlayerFollow.builder()
                            .userId(userId).playerId(playerId).createdAt(LocalDateTime.now()).build();
                    followRepository.save(f);
                });
        Map<String, Object> r = new LinkedHashMap<>();
        r.put("userId", userId);
        r.put("playerId", playerId);
        r.put("following", true);
        return r;
    }

    /** 取消关注：delete 派生查询需要事务上下文，否则抛 TransactionRequiredException（表现为 403） */
    @Transactional
    public void unfollow(Long userId, Long playerId) {
        followRepository.deleteByUserIdAndPlayerId(userId, playerId);
    }

    public boolean isFollowing(Long userId, Long playerId) {
        return followRepository.findByUserIdAndPlayerId(userId, playerId).isPresent();
    }

    /** 关注球员的近期比赛动态（按比赛日倒序，最多 60 场） */
    public List<Map<String, Object>> feed(Long userId) {
        List<Long> ids = followRepository.findByUserId(userId).stream()
                .map(PlayerFollow::getPlayerId).collect(Collectors.toList());
        if (ids.isEmpty()) return Collections.emptyList();
        List<Match> matches = matchRepository.findRecentByPlayerIds(ids, PageRequest.of(0, 60));

        Set<Long> allPids = new HashSet<>();
        for (Match m : matches) {
            if (m.getPlayer1Id() != null) allPids.add(m.getPlayer1Id());
            if (m.getPlayer2Id() != null) allPids.add(m.getPlayer2Id());
        }
        Map<Long, Player> pm = playerRepository.findAllById(allPids).stream()
                .collect(Collectors.toMap(Player::getPlayerId, p -> p));

        Map<Long, String> eventName = new HashMap<>();
        for (Match m : matches) {
            if (m.getEditionId() == null || eventName.containsKey(m.getEditionId())) continue;
            editionRepository.findById(m.getEditionId()).ifPresent(e ->
                    eventRepository.findById(e.getEventId()).ifPresent(ev ->
                            eventName.put(m.getEditionId(), ev.getName())));
        }

        List<Map<String, Object>> out = new ArrayList<>();
        for (Match m : matches) {
            Long focus = ids.contains(m.getPlayer1Id()) ? m.getPlayer1Id()
                    : (ids.contains(m.getPlayer2Id()) ? m.getPlayer2Id() : m.getPlayer1Id());
            Long opp = focus.equals(m.getPlayer1Id()) ? m.getPlayer2Id() : m.getPlayer1Id();
            String result = m.getWinnerId() == null ? "-"
                    : (m.getWinnerId().equals(focus) ? "W"
                    : (m.getWinnerId().equals(opp) ? "L" : "-"));
            Map<String, Object> item = new LinkedHashMap<>();
            item.put("matchId", m.getMatchId());
            item.put("date", m.getMatchDate() == null ? null : m.getMatchDate().toString());
            item.put("round", m.getRound());
            item.put("score", m.getScore());
            item.put("result", result);
            item.put("eventName", eventName.get(m.getEditionId()));
            item.put("editionId", m.getEditionId());
            item.put("focus", playerBrief(pm.get(focus)));
            item.put("opponent", playerBrief(pm.get(opp)));
            out.add(item);
        }
        return out;
    }

    private Map<String, Object> playerBrief(Player p) {
        Map<String, Object> m = new LinkedHashMap<>();
        if (p == null) {
            m.put("playerId", null);
            m.put("nameEn", "未知");
            m.put("nameCn", null);
            return m;
        }
        m.put("playerId", p.getPlayerId());
        m.put("nameEn", p.getNameEn());
        m.put("nameCn", p.getNameCn());
        return m;
    }
}
