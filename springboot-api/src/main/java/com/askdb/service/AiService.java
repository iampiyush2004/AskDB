package com.askdb.service;

import com.askdb.model.AiServiceRequest;
import com.askdb.model.QueryResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.*;
import org.springframework.retry.annotation.Backoff;
import org.springframework.retry.annotation.Recover;
import org.springframework.retry.annotation.Retryable;
import org.springframework.stereotype.Service;
import org.springframework.web.client.HttpClientErrorException;
import org.springframework.web.client.HttpServerErrorException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.client.RestTemplate;

/**
 * Service that communicates with the Python AI service via REST.
 * Includes retry logic with exponential backoff.
 */
@Service
@Slf4j
public class AiService {

    private final RestTemplate restTemplate;

    @Value("${ai.service.url:http://localhost:8000}")
    private String aiServiceUrl;

    public AiService(RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    /**
     * Send a query to the Python AI service with retry support.
     * Retries up to 3 times on server errors or connection failures.
     *
     * @param question   The natural language question
     * @param dbOverride Optional database override ("sql" or "mongo")
     * @return QueryResponse from the AI service
     */
    @Retryable(
            retryFor = {ResourceAccessException.class, HttpServerErrorException.class},
            maxAttempts = 3,
            backoff = @Backoff(delay = 1000, multiplier = 2.0)
    )
    public QueryResponse processQuery(String question, String dbOverride) {
        log.info("Sending query to AI service: '{}' (dbOverride={})", question, dbOverride);

        String url = aiServiceUrl + "/query";

        // Build request
        AiServiceRequest aiRequest = new AiServiceRequest(question, dbOverride);

        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        HttpEntity<AiServiceRequest> entity = new HttpEntity<>(aiRequest, headers);

        try {
            long startTime = System.currentTimeMillis();

            ResponseEntity<QueryResponse> response = restTemplate.exchange(
                    url,
                    HttpMethod.POST,
                    entity,
                    QueryResponse.class
            );

            long latency = System.currentTimeMillis() - startTime;
            log.info("AI service responded in {}ms", latency);

            QueryResponse body = response.getBody();
            if (body != null && body.getLatencyMs() == null) {
                body.setLatencyMs((int) latency);
            }
            return body;

        } catch (HttpClientErrorException e) {
            log.error("Client error from AI service: {} - {}", e.getStatusCode(), e.getResponseBodyAsString());
            return QueryResponse.builder()
                    .answer("The AI service could not process your question.")
                    .source("none")
                    .query("")
                    .explanation("")
                    .error("AI service error: " + e.getMessage())
                    .build();
        }
    }

    /**
     * Recovery method called after all retry attempts are exhausted.
     */
    @Recover
    public QueryResponse recoverFromFailure(Exception e, String question, String dbOverride) {
        log.error("All retry attempts exhausted for question: '{}'. Error: {}", question, e.getMessage());
        return QueryResponse.builder()
                .answer("The AI service is currently unavailable. Please try again later.")
                .source("none")
                .query("")
                .explanation("")
                .error("Service unavailable after retries: " + e.getMessage())
                .build();
    }
}
