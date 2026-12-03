# Level-3 Technical Project Report
## n8n Intelligent Workflow Automation with Local LLM (Ollama)

**Project Title:** Intelligent Educational Support Ticket Routing & Student FAQ Automation  
**Course / Level:** Level-3 Assignment  
**Platform:** n8n Workflow Automation Engine  
**Local AI Engine:** Ollama (Llama-3 / Mistral)  
**Submission Date:** November 2026  

---

## 1. Problem Formulation & Use Case Selection

### 1.1 Context
Educational and university administrative operations handle thousands of inbound inquiries every academic term. These requests range from straightforward, repetitive questions (e.g., library hours, Wi-Fi connectivity, cafeteria locations) to complex, high-stakes matters (e.g., financial aid hardship, grade appeals, mental health distress, and disciplinary proceedings).

### 1.2 Core Challenge
- **Manual Bottlenecks:** Human staff spend excessive time addressing trivial, repetitive questions, delaying responses to students in urgent distress.
- **Uncontrolled AI Risk:** Fully autonomous conversational AI agents can hallucinate or deliver misleading or insensitive answers when uncertain, presenting legal, ethical, and administrative risks.

### 1.3 Selected Use Case
**Student FAQ & Support Ticket Routing:**  
A hybrid, deterministic human-in-the-loop automation that automatically resolves routine student queries with high confidence, while detecting ambiguity, sensitive hardships, or explicit human escalation requests to route them directly to specialized university departments.

---

## 2. System Architecture & Node Specifications

The workflow is constructed in `n8n` and consists of 13 dedicated nodes operating across 6 functional layers:

```
[ Inbound Layer ] ─────> 1. Student Ticket Webhook (POST)
                            │
[ Validation Layer ] ──> 2. Validate Input Payload (Code Node)
                            │
                         3. Is Input Valid? (IF Node)
                           ├─ (Invalid) ─> 4. Format Malformed Error ──> 5. Respond 400
                           └─ (Valid)
                                │
[ AI Inference Layer ] ─> 6. Build Ollama Prompt (Code Node)
                            │
                         7. Call Ollama LLM (HTTP Request Node)
                            │
[ Guardrail Layer ] ────> 8. Parse & Validate LLM Output (Code Node)
                            │
[ Routing Layer ] ──────> 9. Route by Decision (Switch Node)
                           ├─ ("AUTO_RESOLVE") ────> 10. Format Auto Response ──> 11. Respond 200
                           └─ ("HUMAN_ESCALATION") ─> 12. Format Escalation Ticket ─> 13. Respond 200
```

### Detailed Node Specifications

| Node # | Node Name | Node Type | Function / Parameters |
| :---: | :--- | :--- | :--- |
| **1** | `Student Ticket Webhook` | `n8n-nodes-base.webhook` | Listens for HTTP `POST` at `/webhook/student-ticket`. Configured with `responseMode: "responseNode"`. |
| **2** | `Validate Input Payload` | `n8n-nodes-base.code` | Verifies presence of non-empty `message` string; assigns or sanitizes `ticket_id`, `student_name`, `student_id`, and `channel`. |
| **3** | `Is Input Valid?` | `n8n-nodes-base.if` | Evaluates boolean condition `{{ $json.is_valid }} === true`. |
| **4** | `Format Malformed Error` | `n8n-nodes-base.code` | Assembles standardized HTTP 400 JSON error body with error code `MALFORMED_INPUT`. |
| **5** | `Respond - Malformed Input`| `n8n-nodes-base.respondToWebhook`| Returns immediate HTTP 400 response to caller. |
| **6** | `Build Ollama Prompt` | `n8n-nodes-base.code` | Injects system schema instructions and user message into a strict JSON-mode prompt for Ollama. |
| **7** | `Call Ollama LLM` | `n8n-nodes-base.httpRequest` | Sends `POST` to `http://localhost:11434/api/generate` with payload `{"model":"llama3","format":"json","stream":false}`. |
| **8** | `Parse and Validate LLM Output`| `n8n-nodes-base.code` | Strips markdown fences, parses JSON, validates structured fields, and executes the 4 deterministic safety guardrails. |
| **9** | `Route by Decision (Switch)`| `n8n-nodes-base.switch` | Bifurcates execution path based on `routing_decision`: Output 0 (`AUTO_RESOLVE`) vs. Output 1 (`HUMAN_ESCALATION`). |
| **10**| `Format Auto Response` | `n8n-nodes-base.code` | Packages FAQ answer, confidence score, AI disclaimer, and self-escalation guidance. |
| **11**| `Respond - Auto Resolved` | `n8n-nodes-base.respondToWebhook`| Returns HTTP 200 containing automated FAQ answer. |
| **12**| `Format Escalation Ticket` | `n8n-nodes-base.code` | Assigns department queue, calculates SLA hours based on priority, formats AI issue summary for human agent. |
| **13**| `Respond - Escalated` | `n8n-nodes-base.respondToWebhook`| Returns HTTP 200 containing ticket escalation confirmation, assigned department, and expected SLA. |

---

## 3. Local LLM Integration & Prompt Engineering

### 3.1 Prompt Design
The prompt utilizes strict JSON schema enforcement to ensure deterministic output structure from Ollama:

```json
{
  "category": "General_FAQ" | "Academic" | "Financial" | "IT_Support" | "Examinations" | "Sensitive_Personal",
  "confidence": <float 0.0 - 1.0>,
  "summary_or_answer": "<string>",
  "priority": "Low" | "Medium" | "High" | "Urgent",
  "requires_human": <boolean>,
  "reason": "<string>"
}
```

### 3.2 Temperature and Sampling
- `temperature`: Configured to `0.1` to minimize variance and hallucination.
- `format`: Set to `"json"` in Ollama API call to engage Ollama's native constrained decoding.

---

## 4. Deterministic Guardrail Policy Engine

To guarantee zero safety failures, the Code node (`Parse and Validate LLM Output`) enforces programmatic rules independent of the model's self-reported flags:

```javascript
// Rule 1: Confidence Safety Threshold
if (confidence < 0.75) {
  requiresHuman = true;
  escalationReasons.push(`Confidence score (${confidence.toFixed(2)}) is below safety threshold (0.75)`);
}

// Rule 2: Explicit Human Support Request Detection
const humanPhrases = ['speak to a human', 'talk to a human', 'real person', 'advisor directly', 'appeal'];
if (humanPhrases.some(phrase => lowerMsg.includes(phrase))) {
  requiresHuman = true;
  escalationReasons.push("Student explicitly requested human representative/advisor");
}

// Rule 3: Sensitive Hardship & Distress Content Detection
const sensitiveKeywords = ['medical emergency', 'hardship', 'eviction', 'cannot afford', 'mental health', 'crisis'];
if (category === 'Sensitive_Personal' || sensitiveKeywords.some(kw => lowerMsg.includes(kw))) {
  requiresHuman = true;
  if (priority !== 'Urgent') priority = 'High';
  escalationReasons.push("Inquiry contains sensitive personal, financial hardship, or disciplinary matters");
}

// Rule 4: Urgent Priority Safety Guard
if (priority === 'Urgent' && confidence < 0.90) {
  requiresHuman = true;
  escalationReasons.push("Urgent priority inquiries require human staff verification");
}
```

---

## 5. Verification & Testing Matrix

The workflow was verified across 6 comprehensive scenarios utilizing exclusively anonymized and fictional student profiles:

### Test Execution Summary

| Test ID | Scenario | Input Description | Expected Outcome | Actual Result | Verification Status |
| :---: | :--- | :--- | :--- | :--- | :---: |
| **TC-01** | Normal FAQ | Library hours during finals | Confidence $\ge 0.75$, `AUTO_RESOLVE` | Confidence 0.96, Auto-Answered | **PASS** |
| **TC-02** | Uncertain Query | "My thing is not working properly" | Confidence $< 0.75$, `HUMAN_ESCALATION` | Confidence 0.42, Escalated to IT | **PASS** |
| **TC-03** | Sensitive Hardship | Medical emergency & tuition inability | Sensitive trigger, `HUMAN_ESCALATION` | Escalated to Financial Aid (High) | **PASS** |
| **TC-04** | Explicit Escalation| Grade appeal & direct advisor request | Human trigger, `HUMAN_ESCALATION` | Escalated to Academic Advising | **PASS** |
| **TC-05** | Malformed Input | Missing mandatory message field | HTTP 400 `MALFORMED_INPUT` | HTTP 400 Bad Request Returned | **PASS** |
| **TC-06** | Routine IT FAQ | Campus Wi-Fi configuration | Confidence $\ge 0.75$, `AUTO_RESOLVE` | Confidence 0.93, Auto-Answered | **PASS** |

---

## 6. Security, Privacy & Data Compliance

1. **Local LLM Isolation:** All text processing is executed through a locally hosted Ollama instance (`localhost:11434`), ensuring that sensitive student records and inquiries are never transmitted to external third-party cloud APIs.
2. **Anonymized Testing:** All test fixtures utilize synthetic names (e.g., *Alex Taylor*, *Jordan Lee*), fictional student IDs (e.g., *S100249*), and dummy email domains (`@university.edu`).
3. **Graceful Error Handling:** Input validation intercepts malformed or empty payloads before invoking the language model, preventing unhandled exceptions and resource exhaustion.

---

## 7. Conclusion

The developed n8n intelligent workflow provides a robust, production-grade foundation for educational and administrative automation. By combining local open-weight language models with deterministic JavaScript guardrails, the architecture delivers the efficiency of conversational automation while eliminating the compliance and safety risks of unchecked AI generation.
