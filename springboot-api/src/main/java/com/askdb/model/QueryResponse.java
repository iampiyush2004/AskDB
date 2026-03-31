package com.askdb.model;

import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

/**
 * Response model for the /query endpoint.
 * Unified format for both SQL and MongoDB answers.
 */
@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
@JsonInclude(JsonInclude.Include.NON_NULL)
public class QueryResponse {

    /** Human-readable answer to the question */
    private String answer;

    /** Database source: "sql" or "mongo" */
    private String source;

    /** The generated query (SQL or MongoDB pipeline) */
    private String query;

    /** Explanation of how the query answers the question */
    private String explanation;

    /** Error message, if any */
    private String error;

    /** Processing latency in milliseconds */
    @JsonProperty("latency_ms")
    private Integer latencyMs;
}
