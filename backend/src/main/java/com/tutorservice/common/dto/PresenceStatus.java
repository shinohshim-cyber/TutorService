package com.tutorservice.common.dto;

import java.util.UUID;

public record PresenceStatus(UUID userId, boolean online) {}
