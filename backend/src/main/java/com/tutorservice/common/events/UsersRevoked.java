package com.tutorservice.common.events;
import java.util.Set;
import java.util.UUID;
public record UsersRevoked(Set<UUID> userIds) {}
