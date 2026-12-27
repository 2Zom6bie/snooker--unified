package com.snooker.service;

import com.snooker.dto.LoginRequest;
import com.snooker.dto.LoginResponse;
import com.snooker.entity.User;
import com.snooker.repository.UserRepository;
import com.snooker.security.JwtUtil;
import com.snooker.security.UserDetailsServiceImpl;
import lombok.RequiredArgsConstructor;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.GrantedAuthority;
import org.springframework.security.core.userdetails.UserDetails;
import org.springframework.stereotype.Service;

@Service
@RequiredArgsConstructor
public class AuthService {

    private final AuthenticationManager authenticationManager;
    private final UserDetailsServiceImpl userDetailsService;
    private final JwtUtil jwtUtil;
    private final UserRepository userRepository;

    public LoginResponse login(LoginRequest req) {
        Authentication auth = authenticationManager.authenticate(
                new UsernamePasswordAuthenticationToken(req.getUsername(), req.getPassword()));
        UserDetails ud = userDetailsService.loadUserByUsername(req.getUsername());
        String role = ud.getAuthorities().stream().map(GrantedAuthority::getAuthority)
                .map(a -> a.replace("ROLE_", "")).findFirst().orElse("FAN");
        String token = jwtUtil.generate(req.getUsername(), role);
        User user = userRepository.findByUsername(req.getUsername()).orElseThrow();
        return LoginResponse.builder()
                .token(token).username(user.getUsername()).role(role).userId(user.getUserId())
                .build();
    }
}
