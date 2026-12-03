package com.tutorservice.identity.repository;

import com.tutorservice.identity.entity.User;
import jakarta.persistence.LockModeType;
import java.util.*;
import org.springframework.data.jpa.repository.*;
import org.springframework.data.repository.query.Param;

public interface UserRepository extends JpaRepository<User, UUID> {
    interface AuthState { String getStatus(); long getSessionVersion(); }
    // Scalar projection executes a fresh query even inside a multi-event Outbox transaction.
    @Query("select u.status as status,u.sessionVersion as sessionVersion from User u where u.id=:id")
    Optional<AuthState> authState(@Param("id") UUID id);
    Optional<User> findByEmail(String email);
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select u from User u where u.email = :email")
    Optional<User> lockByEmail(@Param("email") String email);
    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select u from User u where u.id in :ids order by u.id")
    List<User> lockUsers(@Param("ids") Collection<UUID> ids);
}
