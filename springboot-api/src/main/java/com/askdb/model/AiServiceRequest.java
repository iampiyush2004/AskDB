package com.askdb.model;

import com.fasterxml.jackson.annotation.JsonProperty;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

/**
 * Internal request model sent to the Python AI service.
 * Maps Java naming conventions to Python's snake_case.
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiServiceRequest {

    private String question;

    @JsonProperty("db_override")
    private String dbOverride;
}
