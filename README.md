# Student Support & FAQ Intelligent Routing Automation
**Level-3: n8n Intelligent Workflow Automation with Local LLM (Ollama)**

---

## 📌 Executive Summary

Educational and administrative operations deal with hundreds of repetitive inquiries daily—such as library operating hours, Wi-Fi configuration, and academic deadlines—alongside critical, high-stakes matters like grading appeals, financial aid emergencies, and student counseling requests.

Relying entirely on manual responses causes severe administrative bottlenecks. Conversely, fully autonomous AI agents risk producing incorrect or insensitive answers when uncertain.

This project delivers a **hybrid, deterministic human-in-the-loop workflow** built on **n8n** and powered by a local **Ollama LLM (Llama-3)**. The workflow automatically answers high-confidence routine FAQ queries while deterministically intercepting and escalating uncertain, sensitive, or high-priority requests to the appropriate human department.

---

## 🏗️ Architecture & Workflow Pipeline

```mermaid
flowchart TD
    WH["POST /webhook/student-ticket<br/>(Student Ticket Webhook)"] --> VAL["Validate Input Payload<br/>(Code Node)"]
    VAL --> COND{"Is Input Valid?<br/>(IF Node)"}
    
    %% Invalid path
    COND -- No (Malformed) --> ERR["Format Malformed Error<br/>(Code Node)"]
    ERR --> RESP_ERR["Respond - Malformed Input<br/>(HTTP 400 Webhook Response)"]
    
    %% Valid path
    COND -- Yes (Valid) --> PROMPT["Build Ollama Prompt<br/>(Code Node)"]
    PROMPT --> OLLAMA["Call Ollama LLM<br/>(HTTP Request Node: POST /api/generate)"]
    OLLAMA --> PARSE["Parse & Validate LLM Output<br/>(Code Node: Guardrails & Policy Engine)"]
    
    PARSE --> SWITCH{"Route by Decision<br/>(Switch Node)"}
    
    %% Branch 1: Auto Resolve
    SWITCH -- "AUTO_RESOLVE" --> AUTO_FMT["Format Auto Response<br/>(Code Node)"]
    AUTO_FMT --> RESP_AUTO["Respond - Auto Resolved<br/>(HTTP 200 Webhook Response)"]
    
    %% Branch 2: Human Escalation
    SWITCH -- "HUMAN_ESCALATION" --> ESC_FMT["Format Escalation Ticket<br/>(Code Node & SLA Mapping)"]
    ESC_FMT --> RESP_ESC["Respond - Escalated<br/>(HTTP 200 Webhook Response)"]
```

---

## 📋 Key Features & Design Compliance

| Requirement (Problem Statement) | Implementation Details | Node in n8n |
| :--- | :--- | :--- |
| **Automation Use Case** | Student FAQ & Support Ticket Routing in Higher Education | Full Workflow |
| **n8n Webhook (JSON input)** | Accepts structured student ticket payload via `POST /webhook/student-ticket` | `Student Ticket Webhook` |
| **Local Ollama Integration** | Calls `http://localhost:11434/api/generate` with strict JSON schema and low temperature | `Call Ollama LLM` |
| **Structured LLM Fields** | Requests `category`, `confidence`, `summary_or_answer`, `priority`, `requires_human`, `reason` | `Build Ollama Prompt` |
| **Code Node Parsing & Validation** | Robust JSON parsing, markdown fence removal, field normalization, clamping | `Parse and Validate LLM Output` |
| **Deterministic Guardrails** | Enforces confidence threshold (<0.75), sensitive keywords, and explicit human requests | `Parse and Validate LLM Output` |
| **Conditional Routing** | Uses Switch node to bifurcate into Auto-Response vs. Human Escalation | `Route by Decision (Switch)` |
| **Escalation Rules** | Assigns tickets to Academic Advising, Financial Aid, IT Helpdesk, or Counseling | `Format Escalation Ticket` |
| **Respond to Webhook** | Emits standardized JSON responses with status codes, SLAs, and routing metadata | `Respond - Auto Resolved` / `Respond - Escalated` |
| **Test Matrix** | Comprehensive suite covering Normal, Uncertain, Sensitive, Escalation, Malformed | `test_cases.json`, `simulate_workflow.py` |
| **Anonymized Data** | Uses 100% fictional student names, IDs, emails, and scenarios | All test datasets |

---

## 🛡️ Deterministic Guardrail Policy Engine

The workflow ensures safety by overriding LLM hallucinations through strict programmatic logic in the Code node:

1. **Confidence Threshold Guardrail ($< 0.75$)**:
   - If the model's confidence is below `0.75`, the query is flagged as uncertain and automatically routed for human review.
2. **Sensitive & Hardship Detection**:
   - Scans inquiry text and category for sensitive topics (mental health, distress, medical emergencies, tuition hardships, disciplinary actions).
   - Automatically escalates to **Student Wellbeing & Counseling Services** or **Bursar & Financial Aid Office** with `High` or `Urgent` priority.
3. **Explicit Human Request Override**:
   - If the student uses phrases like *"speak to a human"*, *"talk to an advisor"*, or *"appeal"*, the system immediately bypasses the automated FAQ answer and routes the ticket to staff.
4. **Urgent Priority Verification**:
   - Urgent tickets require $\ge 0.90$ confidence; otherwise, human intervention is mandated.

---

## 📂 Repository File Structure

```
Assignment_2/
├── student_support_workflow.json   # Ready-to-import n8n workflow file (v1.x compatible)
├── test_cases.json                 # Comprehensive test cases with anonymized payloads
├── simulate_workflow.py            # End-to-end workflow execution simulator & verifier
├── mock_ollama_service.py          # Standalone mock Ollama HTTP server (no external dependencies)
├── test_runner.py                  # Integration test client for live n8n webhook testing
├── test_results.json               # Recorded test execution output logs
├── PROJECT_REPORT.md               # Detailed academic project submission report
└── README.md                       # Complete project guide and setup documentation
```

---

## 🚀 Quickstart & Setup Guide

### Option 1: Running the Automated Workflow Simulator (Zero-Setup)
You can verify the entire workflow logic, guardrails, and all 6 test cases without installing n8n:
```bash
python simulate_workflow.py
```
*Output: All 6 test scenarios execute with colored terminal reporting and assertions verification.*

---

### Option 2: Running with n8n & Local Ollama

#### 1. Start Ollama
Ensure Ollama is installed and run:
```bash
ollama run llama3
```
*(Alternatively, run the included zero-dependency mock server: `python mock_ollama_service.py`)*

#### 2. Start n8n
```bash
npx n8n
```
Open `http://localhost:5678` in your browser.

#### 3. Import Workflow
1. In the n8n canvas, click the menu button (top right) $\rightarrow$ **Import from File**.
2. Select [`student_support_workflow.json`](file:///c:/Users/Thrupthi%20M/Downloads/Assignment_2/student_support_workflow.json).
3. The complete 13-node execution graph will appear.
4. Click **Publish** or **Save** and activate the workflow.

#### 4. Run Test Suite against Webhook
```bash
python test_runner.py --url http://localhost:5678/webhook/student-ticket
```

---

## 🧪 Test Scenarios & Results

All test cases utilize fictional, anonymized student records:

| Test ID | Scenario | Input Message Excerpt | Confidence | Routing Decision | Assigned Target | Status |
| :--- | :--- | :--- | :---: | :---: | :--- | :---: |
| **TC-01** | Normal FAQ | *"What are the campus library operating hours during final exam week?"* | 0.96 | `AUTO_RESOLVE` | AI FAQ Bot | **PASSED** |
| **TC-02** | Uncertain / Vague | *"My thing is not working properly, what should I do about it?"* | 0.42 | `HUMAN_ESCALATION` | Campus IT Service Desk | **PASSED** |
| **TC-03** | Sensitive / Hardship | *"I am experiencing an extreme family medical emergency and severe financial hardship..."* | 0.88 | `HUMAN_ESCALATION` | Bursar & Financial Aid Office | **PASSED** |
| **TC-04** | Explicit Escalation | *"I strongly disagree with the midterm grade... I want to speak to a human academic advisor..."* | 0.82 | `HUMAN_ESCALATION` | Academic Advising Office | **PASSED** |
| **TC-05** | Malformed Input | `{ "ticket_id": "TICK-MAL-505" }` *(missing message)* | N/A | `REJECT_MALFORMED` | HTTP 400 Error Response | **PASSED** |
| **TC-06** | Routine IT FAQ | *"How do I configure my laptop to connect to the campus secure Wi-Fi network?"* | 0.93 | `AUTO_RESOLVE` | AI FAQ Bot | **PASSED** |

---

## 📑 Sample Webhook Responses

### 1. Automated FAQ Response (HTTP 200)
```json
{
  "status": "success",
  "resolution_type": "AUTOMATED_RESPONSE",
  "ticket_id": "TICK-FAQ-101",
  "student_id": "S100249",
  "category": "General_FAQ",
  "confidence_score": 0.96,
  "priority": "Low",
  "answer": "During final exam week, the University Main Library operates 24/7. Quiet study floors are accessible via student ID badge scanning after 10:00 PM.",
  "routing_metadata": {
    "routed_to": "AI_FAQ_BOT",
    "decision_engine": "deterministic_guardrails_v1",
    "human_escalation_needed": false
  },
  "student_notice": "This answer was automatically generated by the University AI Assistant. If this does not resolve your query, reply with 'escalate' to reach a staff advisor.",
  "timestamp": "2026-11-23T04:12:00.000Z"
}
```

### 2. Human Escalation Response (HTTP 200)
```json
{
  "status": "escalated",
  "resolution_type": "HUMAN_ESCALATION",
  "ticket_id": "TICK-SEN-303",
  "student_id": "S100412",
  "category": "Financial",
  "confidence_score": 0.88,
  "priority": "High",
  "assigned_department": "Bursar & Financial Aid Office",
  "escalation_reasons": [
    "Inquiry contains sensitive personal, financial hardship, or disciplinary matters"
  ],
  "ai_issue_summary": "Student reports an urgent personal hardship / financial emergency affecting tuition payments. Requires human case worker intervention.",
  "estimated_sla": "Within 8 business hours",
  "routing_metadata": {
    "routed_to": "Bursar & Financial Aid Office",
    "decision_engine": "deterministic_guardrails_v1",
    "human_escalation_needed": true
  },
  "message_to_student": "Your inquiry has been assigned to the Bursar & Financial Aid Office. A staff specialist will review your ticket and contact you.",
  "timestamp": "2026-11-23T04:12:00.000Z"
}
```

### 3. Malformed Request Response (HTTP 400)
```json
{
  "status": "error",
  "error_code": "MALFORMED_INPUT",
  "error_message": "The 'message' field is required and must be a non-empty string.",
  "received_payload": {
    "ticket_id": "TICK-MAL-505",
    "student_name": "Anonymous",
    "student_id": "S100999"
  },
  "timestamp": "2026-11-23T04:12:00.000Z"
}
```
#   A s s i g n m e n t _ 2  
 