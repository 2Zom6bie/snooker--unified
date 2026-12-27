package com.snooker;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.scheduling.annotation.EnableScheduling;

@SpringBootApplication
@EnableScheduling
public class SnookerGatewayApplication {
    public static void main(String[] args) {
        SpringApplication.run(SnookerGatewayApplication.class, args);
    }
}
