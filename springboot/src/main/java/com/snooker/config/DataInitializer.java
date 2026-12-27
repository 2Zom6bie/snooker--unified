package com.snooker.config;

import com.snooker.entity.Role;
import com.snooker.entity.User;
import com.snooker.repository.RoleRepository;
import com.snooker.repository.UserRepository;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.CommandLineRunner;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;

/**
 * 启动初始化：写入角色与演示账号（仅当不存在时）。
 * 管理员 admin / admin123，分析师 analyst / analyst123，球迷 fan / fan123
 */
@Component
@Slf4j
@RequiredArgsConstructor
public class DataInitializer implements CommandLineRunner {

    private final RoleRepository roleRepository;
    private final UserRepository userRepository;
    private final PasswordEncoder passwordEncoder;

    @Override
    public void run(String... args) {
        ensureRole(1L, "ADMIN", "user:read,user:write,prediction:run,news:write");
        ensureRole(2L, "ANALYST", "user:read,prediction:run,news:read");
        ensureRole(3L, "FAN", "user:read,prediction:run,news:read");

        ensureUser("admin", "admin123", "admin@snooker.com", 1L);
        ensureUser("analyst", "analyst123", "analyst@snooker.com", 2L);
        ensureUser("fan", "fan123", "fan@snooker.com", 3L);
    }

    private void ensureRole(Long id, String name, String perms) {
        if (roleRepository.findByName(name).isEmpty()) {
            roleRepository.save(Role.builder().roleId(id).name(name).permissions(perms).build());
            log.info("已创建角色: {}", name);
        }
    }

    private void ensureUser(String username, String pwd, String email, Long roleId) {
        if (userRepository.findByUsername(username).isEmpty()) {
            userRepository.save(User.builder()
                    .username(username)
                    .password(passwordEncoder.encode(pwd))
                    .email(email)
                    .roleId(roleId)
                    .build());
            log.info("已创建用户: {}", username);
        }
    }
}
