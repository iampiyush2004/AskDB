/**
 * AskDB — Frontend Application Logic
 * Handles query submission, DB selection, API communication, and result rendering.
 */

(function () {
    'use strict';

    // ─── Configuration ─────────────────────────────────────────────────────
    // Try Spring Boot first, fall back to Python AI service directly
    const API_URL = 'http://localhost:8080/query';
    const FALLBACK_API_URL = 'http://localhost:8000/query';
    const REQUEST_TIMEOUT_MS = 90000;

    // ─── DOM Elements ──────────────────────────────────────────────────────
    const questionInput = document.getElementById('question-input');
    const charCount = document.getElementById('char-count');
    const submitBtn = document.getElementById('submit-btn');
    const dbSelector = document.getElementById('db-selector');
    const resultsArea = document.getElementById('results-area');
    const errorCard = document.getElementById('error-card');
    const errorText = document.getElementById('error-text');
    const retryBtn = document.getElementById('retry-btn');
    const examplesSection = document.getElementById('examples-section');

    // Result elements
    const answerText = document.getElementById('answer-text');
    const queryText = document.getElementById('query-text');
    const sourceText = document.getElementById('source-text');
    const sourceBadge = document.getElementById('source-badge');
    const explanationText = document.getElementById('explanation-text');
    const latencyBadge = document.getElementById('latency-badge');
    const copyQueryBtn = document.getElementById('copy-query-btn');

    // ─── State ─────────────────────────────────────────────────────────────
    let selectedDb = 'auto'; // "auto" | "sql" | "mongo"
    let isLoading = false;
    let lastQuery = '';

    // ─── Initialize ────────────────────────────────────────────────────────
    function init() {
        // Input event listeners
        questionInput.addEventListener('input', handleInputChange);
        questionInput.addEventListener('keydown', handleKeyDown);
        submitBtn.addEventListener('click', handleSubmit);

        // DB selector
        dbSelector.querySelectorAll('.db-btn').forEach(btn => {
            btn.addEventListener('click', () => selectDb(btn.dataset.db));
        });

        // Copy button
        copyQueryBtn.addEventListener('click', handleCopyQuery);

        // Retry button
        retryBtn.addEventListener('click', handleRetry);

        // Example buttons
        document.querySelectorAll('.example-btn').forEach(btn => {
            btn.addEventListener('click', () => {
                questionInput.value = btn.dataset.query;
                handleInputChange();
                questionInput.focus();
            });
        });

        // Focus input on load
        questionInput.focus();
    }

    // ─── Input Handling ────────────────────────────────────────────────────
    function handleInputChange() {
        const len = questionInput.value.length;
        charCount.textContent = `${len} / 1000`;
    }

    function handleKeyDown(e) {
        if (e.key === 'Enter' && !e.shiftKey && !isLoading) {
            e.preventDefault();
            handleSubmit();
        }
    }

    // ─── DB Selection ──────────────────────────────────────────────────────
    function selectDb(db) {
        selectedDb = db;
        dbSelector.querySelectorAll('.db-btn').forEach(btn => {
            btn.classList.toggle('active', btn.dataset.db === db);
        });
    }

    // ─── Submit Query ──────────────────────────────────────────────────────
    async function handleSubmit() {
        const question = questionInput.value.trim();
        if (!question || isLoading) return;

        lastQuery = question;
        setLoading(true);
        hideResults();
        hideError();

        const payload = {
            question: question,
        };

        // Add db override if not auto
        if (selectedDb === 'sql' || selectedDb === 'mongo') {
            payload.dbOverride = selectedDb;
            // Also add snake_case for Python service compatibility
            payload.db_override = selectedDb;
        }

        try {
            const data = await sendQuery(payload);
            displayResults(data);
        } catch (err) {
            showError(err.message || 'An unexpected error occurred. Please try again.');
        } finally {
            setLoading(false);
        }
    }

    // ─── API Communication ─────────────────────────────────────────────────
    async function sendQuery(payload) {
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);

        try {
            // Try primary API (Spring Boot)
            let response = await fetch(API_URL, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(payload),
                signal: controller.signal,
            });

            clearTimeout(timeoutId);

            if (!response.ok) {
                const errBody = await response.json().catch(() => ({}));
                throw new Error(errBody.detail || errBody.error || `Server error (${response.status})`);
            }

            return await response.json();
        } catch (err) {
            // If Spring Boot is unreachable, try Python service directly
            if (err.name === 'TypeError' || err.message.includes('fetch')) {
                console.log('Spring Boot unavailable, trying Python service directly...');
                const fallbackController = new AbortController();
                const fallbackTimeout = setTimeout(() => fallbackController.abort(), REQUEST_TIMEOUT_MS);

                try {
                    const response = await fetch(FALLBACK_API_URL, {
                        method: 'POST',
                        headers: { 'Content-Type': 'application/json' },
                        body: JSON.stringify(payload),
                        signal: fallbackController.signal,
                    });

                    clearTimeout(fallbackTimeout);

                    if (!response.ok) {
                        const errBody = await response.json().catch(() => ({}));
                        throw new Error(errBody.detail || errBody.error || `Server error (${response.status})`);
                    }

                    return await response.json();
                } catch (fallbackErr) {
                    clearTimeout(fallbackTimeout);
                    throw fallbackErr;
                }
            }

            clearTimeout(timeoutId);

            if (err.name === 'AbortError') {
                throw new Error('Request timed out. The query may be too complex. Please try again.');
            }
            throw err;
        }
    }

    // ─── Display Results ───────────────────────────────────────────────────
    function displayResults(data) {
        // Answer
        answerText.textContent = data.answer || 'No answer returned.';

        // Source badge
        const source = (data.source || 'unknown').toLowerCase();
        sourceText.textContent = source === 'sql' ? 'PostgreSQL' : source === 'mongo' ? 'MongoDB' : source;
        sourceBadge.className = 'source-badge ' + source;

        // Query
        queryText.textContent = data.query || 'No query generated.';

        // Explanation
        explanationText.textContent = data.explanation || '';

        // Latency
        if (data.latency_ms || data.latencyMs) {
            const ms = data.latency_ms || data.latencyMs;
            latencyBadge.textContent = `${ms}ms`;
            latencyBadge.style.display = 'inline-flex';
        } else {
            latencyBadge.style.display = 'none';
        }

        // Show results
        resultsArea.style.display = 'flex';
        examplesSection.style.display = 'none';

        // Scroll to results
        resultsArea.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function hideResults() {
        resultsArea.style.display = 'none';
    }

    // ─── Error Handling ────────────────────────────────────────────────────
    function showError(message) {
        errorText.textContent = message;
        errorCard.style.display = 'block';
        examplesSection.style.display = 'none';
    }

    function hideError() {
        errorCard.style.display = 'none';
    }

    function handleRetry() {
        if (lastQuery) {
            questionInput.value = lastQuery;
            handleSubmit();
        }
    }

    // ─── Copy Query ────────────────────────────────────────────────────────
    async function handleCopyQuery() {
        const text = queryText.textContent;
        if (!text) return;

        try {
            await navigator.clipboard.writeText(text);
            copyQueryBtn.classList.add('copied');
            setTimeout(() => copyQueryBtn.classList.remove('copied'), 2000);
        } catch {
            // Fallback: select text
            const range = document.createRange();
            range.selectNodeContents(queryText);
            const selection = window.getSelection();
            selection.removeAllRanges();
            selection.addRange(range);
        }
    }

    // ─── Loading State ─────────────────────────────────────────────────────
    function setLoading(loading) {
        isLoading = loading;
        submitBtn.disabled = loading;
        submitBtn.classList.toggle('loading', loading);
        questionInput.disabled = loading;
    }

    // ─── Boot ──────────────────────────────────────────────────────────────
    document.addEventListener('DOMContentLoaded', init);
})();
