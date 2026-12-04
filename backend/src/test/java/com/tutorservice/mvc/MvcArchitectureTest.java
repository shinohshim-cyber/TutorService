package com.tutorservice.mvc;

import com.tutorservice.aichat.web.AiController;
import com.tutorservice.chat.web.ChatController;
import com.tutorservice.common.presence.PresenceController;
import com.tutorservice.graph.web.GraphController;
import com.tutorservice.learning.web.OverviewController;
import java.lang.reflect.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.ClassPathScanningCandidateComponentProvider;
import org.springframework.core.annotation.AnnotatedElementUtils;
import org.springframework.core.type.filter.AnnotationTypeFilter;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import static org.junit.jupiter.api.Assertions.*;

class MvcArchitectureTest {
    private static Set<Class<?>> types(Type type) {
        var result = new HashSet<Class<?>>();
        if (type instanceof Class<?> c) result.add(c);
        if (type instanceof ParameterizedType p) {
            result.addAll(types(p.getRawType()));
            for (var argument : p.getActualTypeArguments()) result.addAll(types(argument));
        }
        return result;
    }

    @Test void controllerDeclarationsDoNotDependOnPersistence() throws Exception {
        var scanner = new ClassPathScanningCandidateComponentProvider(false);
        scanner.addIncludeFilter(new AnnotationTypeFilter(RestController.class));
        var controllers = scanner.findCandidateComponents("com.tutorservice");
        assertTrue(controllers.size() >= 12, "Controller scan unexpectedly empty/incomplete");
        for (var definition : controllers) {
            var controller = Class.forName(definition.getBeanClassName());
            var dependencies = new HashSet<Class<?>>();
            for (var field : controller.getDeclaredFields()) dependencies.addAll(types(field.getGenericType()));
            for (var constructor : controller.getDeclaredConstructors())
                for (var parameter : constructor.getGenericParameterTypes()) dependencies.addAll(types(parameter));
            for (var method : controller.getDeclaredMethods()) {
                dependencies.addAll(types(method.getGenericReturnType()));
                for (var parameter : method.getGenericParameterTypes()) dependencies.addAll(types(parameter));
            }
            for (var dependency : dependencies) {
                var name = dependency.getName();
                assertFalse(name.contains(".repository.") || name.endsWith("Repository") || name.contains(".entity.")
                    || name.startsWith("org.springframework.jdbc.") || name.startsWith("jakarta.persistence."),
                    controller.getName() + " depends on persistence type " + name);
            }
        }
    }

    @Test void pilotEndpointResponsesHaveExplicitDtoTypes() {
        for (var controller : List.of(ChatController.class, AiController.class, PresenceController.class,
                                      OverviewController.class, GraphController.class)) {
            for (var method : controller.getDeclaredMethods()) {
                if (!AnnotatedElementUtils.hasAnnotation(method, RequestMapping.class)) continue;
                dtoTypes(method.getGenericReturnType(), new HashSet<>());
            }
        }
    }

    private static void dtoTypes(Type response, Set<Class<?>> visited) {
        for (var type : types(response)) {
            assertNotEquals(Object.class, type, "Unspecified response: " + response);
            assertFalse(Map.class.isAssignableFrom(type), "Unspecified fields: " + response);
            if (!type.getName().startsWith("com.tutorservice.")) continue;
            assertTrue(type.getPackageName().contains(".dto") || type.getName().equals("com.tutorservice.common.web.PageResult"),
                       "Response depends on implementation: " + type);
            if (visited.add(type) && type.isRecord())
                for (var component : type.getRecordComponents()) dtoTypes(component.getGenericType(), visited);
        }
    }
}
