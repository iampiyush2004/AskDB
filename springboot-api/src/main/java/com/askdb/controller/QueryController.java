package com.askdb.controller;

import com.askdb.model.QueryRequest;
import com.askdb.model.QueryResponse;
import com.askdb.service.AiService;
import jakarta.validation.Valid;
import lombok.extern.slf4j.Slf4j;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

/**
 * REST controller for handling natural language database queries.
 */
@RestController
@CrossOrigin
@Slf4j
public class QueryController {

    private final AiService aiService;

    public QueryController(AiService aiService) {
        this.aiService = aiService;
    }

    /**
     * Process a natural language question and return an AI-generated answer.
     *
     * POST /query
     * Request:  { "question": "...", "dbOverride": "sql" | "mongo" | null }
     * Response: { "answer": "...", "source": "...", "query": "...", "explanation": "..." }
     */
    @PostMapping("/query")
    public ResponseEntity<QueryResponse> query(@Valid @RequestBody QueryRequest request) {
        log.info("Received query: question='{}', dbOverride='{}'", request.getQuestion(), request.getDbOverride());

        // Validate dbOverride if provided
        String dbOverride = request.getDbOverride();
        if (dbOverride != null && !dbOverride.equals("sql") && !dbOverride.equals("mongo")) {
            return ResponseEntity.badRequest().body(
                    QueryResponse.builder()
                            .answer("Invalid database override. Use 'sql' or 'mongo'.")
                            .source("none")
                            .query("")
                            .explanation("")
                            .error("Invalid dbOverride value: " + dbOverride)
                            .build()
            );
        }

        QueryResponse response = aiService.processQuery(request.getQuestion(), dbOverride);
        return ResponseEntity.ok(response);
    }

    /**
     * Health check endpoint.
     */
    @GetMapping("/health")
    public ResponseEntity<Map<String, Object>> health() {
        return ResponseEntity.ok(Map.of(
                "status", "healthy",
                "service", "AskDB Spring Boot API",
                "version", "1.0.0"
        ));
    }
}
