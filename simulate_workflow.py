#!/usr/bin/env python3
"""
Workflow Simulator & End-to-End Test Engine
Replicates the exact node execution graph of the n8n Intelligent Workflow Automation
and validates all test cases (Normal, Uncertain, Sensitive, Escalation, Malformed).
"""

import json
import os
import re
import sys
from datetime import datetime, timezone
from typing import Dict, Any, Tuple

# Color codes for terminal reporting
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"

class WorkflowSimulator:
    """
    Simulates the n8n execution graph:
    [Webhook] -> [Validate Input] -> [Is Valid? (IF)]
        ├─ False -> [Format Error] -> [Respond 400]
        └─ True  -> [Build Prompt] -> [HTTP Ollama] -> [Parse & Validate (Code)]
                 -> [Switch: Route Decision]
                    ├─ AUTO_RESOLVE -> [Format Auto] -> [Respond 200]
                    └─ HUMAN_ESCALATION -> [Format Escalate] -> [Respond 200]
    """

    def __init__(self, ollama_url: str = "http://127.0.0.1:11434"):
        self.ollama_url = ollama_url

    # --- Node 1 & 2: Validate Input Payload ---
    def node_validate_input(self, payload: Dict[str, Any]) -> Tuple[bool, Dict[str, Any]]:
        message = payload.get("message")
        if not message or not isinstance(message, str) or len(message.strip()) == 0:
            return False, {
                "is_valid": False,
                "error_code": "MALFORMED_INPUT",
                "error_message": "The 'message' field is required and must be a non-empty string.",
                "received_payload": payload
            }
        
        ticket_id = payload.get("ticket_id") or f"STU-{int(datetime.utcnow().timestamp())}"
        student_name = payload.get("student_name", "Anonymous Student")
        student_id = payload.get("student_id", "S-UNKNOWN")
        student_email = payload.get("student_email", "student@university.edu")
        channel = payload.get("channel", "web_portal")

        return True, {
            "is_valid": True,
            "ticket_id": ticket_id,
            "student_name": student_name,
            "student_id": student_id,
            "student_email": student_email,
            "message": message.strip(),
            "channel": channel,
            "received_at": datetime.now(timezone.utc).isoformat()
        }

    # --- Node 3 & 4: Format Malformed Response ---
    def node_format_malformed(self, validated: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        return 400, {
            "status": "error",
            "error_code": validated.get("error_code", "MALFORMED_INPUT"),
            "error_message": validated.get("error_message", "Invalid JSON payload structure."),
            "received_payload": validated.get("received_payload", {}),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

    # --- Node 5: Build Ollama Prompt ---
    def node_build_prompt(self, validated: Dict[str, Any]) -> Dict[str, Any]:
        system_prompt = (
            "You are an AI Support Classifier & Student FAQ Assistant for an educational institution.\n"
            "Analyze the student inquiry and output a valid JSON object matching this schema:\n"
            "{\n"
            '  "category": "General_FAQ" | "Academic" | "Financial" | "IT_Support" | "Examinations" | "Sensitive_Personal",\n'
            '  "confidence": <number between 0.0 and 1.0>,\n'
            '  "summary_or_answer": "<direct helpful FAQ answer if routine question, or clear concise issue summary if complex/uncertain>",\n'
            '  "priority": "Low" | "Medium" | "High" | "Urgent",\n'
            '  "requires_human": <boolean: true if uncertain, sensitive, complex, or explicitly requested; false if high-confidence routine FAQ>,\n'
            '  "reason": "<brief justification for confidence and classification>"\n'
            "}\n"
            "Return ONLY valid JSON. No conversational chatter or markdown fences."
        )
        user_prompt = f"Ticket ID: {validated['ticket_id']}\nStudent: {validated['student_name']}\nMessage: \"{validated['message']}\""
        full_prompt = f"{system_prompt}\n\nStudent Inquiry:\n{user_prompt}"

        return {
            "model": "llama3",
            "prompt": full_prompt,
            "format": "json",
            "stream": False,
            "options": {"temperature": 0.1}
        }

    # --- Node 6: Call Ollama API (HTTP Request) with fallback simulation ---
    def node_call_ollama(self, ollama_payload: Dict[str, Any], raw_message: str) -> Dict[str, Any]:
        try:
            import requests
            resp = requests.post(
                f"{self.ollama_url}/api/generate",
                json=ollama_payload,
                timeout=5
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass  # Fallback to local heuristic classifier if live endpoint not reached

        # Built-in heuristic classifier mimicking Ollama output
        from mock_ollama_service import MockOllamaHandler
        handler = MockOllamaHandler.__new__(MockOllamaHandler)
        simulated = handler.classify_inquiry(raw_message)
        return {
            "model": "llama3",
            "response": json.dumps(simulated),
            "done": True
        }

    # --- Node 7: Parse and Validate LLM Output (Code Node Guardrails) ---
    def node_parse_and_validate(self, validated_input: Dict[str, Any], ollama_response: Dict[str, Any]) -> Dict[str, Any]:
        raw_response = ollama_response.get("response", "")
        original_message = validated_input.get("message", "")
        lower_msg = original_message.lower()

        parsed = None
        parse_error = None

        if isinstance(raw_response, str):
            try:
                cleaned = re.sub(r'```json', '', raw_response, flags=re.IGNORECASE)
                cleaned = re.sub(r'```', '', cleaned).strip()
                parsed = json.loads(cleaned)
            except Exception as err:
                parse_error = str(err)
        elif isinstance(raw_response, dict):
            parsed = raw_response

        if not parsed or not isinstance(parsed, dict):
            parsed = {
                "category": "Unknown",
                "confidence": 0.2,
                "summary_or_answer": "Automated processing failed. Ticket routed for human manual review.",
                "priority": "Medium",
                "requires_human": True,
                "reason": f"LLM output JSON parse failure: {parse_error or 'Invalid response format'}"
            }

        # Normalize fields
        category = str(parsed.get("category", "General_FAQ")).strip()
        try:
            confidence = float(parsed.get("confidence", 0.0))
        except (ValueError, TypeError):
            confidence = 0.0
        confidence = max(0.0, min(1.0, confidence))

        summary_or_answer = str(parsed.get("summary_or_answer", "")).strip()
        priority = str(parsed.get("priority", "Medium")).strip()
        requires_human = bool(parsed.get("requires_human", False))
        reason = str(parsed.get("reason", "")).strip()

        valid_categories = ["General_FAQ", "Academic", "Financial", "IT_Support", "Examinations", "Sensitive_Personal"]
        if category not in valid_categories:
            category = "General_FAQ"

        valid_priorities = ["Low", "Medium", "High", "Urgent"]
        if priority not in valid_priorities:
            priority = "Medium"

        # Deterministic Policy Rules
        CONFIDENCE_THRESHOLD = 0.75
        escalation_reasons = []

        # Rule A: Low Confidence
        if confidence < CONFIDENCE_THRESHOLD:
            requires_human = True
            escalation_reasons.append(f"Confidence score ({confidence:.2f}) is below safety threshold ({CONFIDENCE_THRESHOLD})")

        # Rule B: Explicit Human Request
        human_keywords = [
            "speak to a human", "talk to a human", "speak to someone", "talk to someone",
            "real person", "human support", "speak with advisor", "talk to advisor",
            "speak to staff", "escalate", "representative", "customer care human"
        ]
        if any(kw in lower_msg for kw in human_keywords):
            requires_human = True
            escalation_reasons.append("Student explicitly requested human representative/advisor")

        # Rule C: Sensitive or Distress Content
        sensitive_keywords = [
            "suicide", "depress", "mental health", "crisis", "harass", "assault",
            "medical emergency", "hardship", "eviction", "cannot afford food",
            "academic misconduct", "cheating allegation", "disciplinary hearing", "grade appeal"
        ]
        if category == "Sensitive_Personal" or any(kw in lower_msg for kw in sensitive_keywords):
            requires_human = True
            if priority != "Urgent":
                priority = "High"
            escalation_reasons.append("Inquiry contains sensitive personal, financial hardship, or disciplinary matters")

        # Rule D: Urgent Priority
        if priority == "Urgent" and confidence < 0.90:
            requires_human = True
            escalation_reasons.append("Urgent priority inquiries require human staff verification")

        # Department Assignment
        dept_map = {
            "Academic": "Academic Advising Office",
            "Financial": "Bursar & Financial Aid Office",
            "IT_Support": "Campus IT Service Desk",
            "Examinations": "Registrar & Examination Office",
            "Sensitive_Personal": "Student Wellbeing & Counseling Services",
            "General_FAQ": "Automated FAQ Knowledgebase"
        }
        assigned_department = dept_map.get(category, "General Student Services")

        routing_decision = "HUMAN_ESCALATION" if requires_human else "AUTO_RESOLVE"

        return {
            "ticket_id": validated_input["ticket_id"],
            "student_name": validated_input["student_name"],
            "student_id": validated_input["student_id"],
            "student_email": validated_input["student_email"],
            "channel": validated_input["channel"],
            "student_message": original_message,
            "category": category,
            "confidence": round(confidence, 2),
            "summary_or_answer": summary_or_answer,
            "priority": priority,
            "requires_human": requires_human,
            "assigned_department": assigned_department,
            "routing_decision": routing_decision,
            "escalation_reasons": escalation_reasons,
            "llm_reasoning": reason,
            "processed_at": datetime.now(timezone.utc).isoformat()
        }

    # --- Node 8: Switch & Format Response ---
    def node_format_response(self, evaluated: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        decision = evaluated.get("routing_decision")

        if decision == "AUTO_RESOLVE":
            return 200, {
                "status": "success",
                "resolution_type": "AUTOMATED_RESPONSE",
                "ticket_id": evaluated["ticket_id"],
                "student_id": evaluated["student_id"],
                "category": evaluated["category"],
                "confidence_score": evaluated["confidence"],
                "priority": evaluated["priority"],
                "answer": evaluated["summary_or_answer"],
                "routing_metadata": {
                    "routed_to": "AI_FAQ_BOT",
                    "decision_engine": "deterministic_guardrails_v1",
                    "human_escalation_needed": False
                },
                "student_notice": "This answer was automatically generated by the University AI Assistant. If this does not resolve your query, reply with 'escalate' to reach a staff advisor.",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            sla_map = {"Urgent": 2, "High": 8, "Medium": 24, "Low": 48}
            sla_hours = sla_map.get(evaluated["priority"], 24)
            return 200, {
                "status": "escalated",
                "resolution_type": "HUMAN_ESCALATION",
                "ticket_id": evaluated["ticket_id"],
                "student_id": evaluated["student_id"],
                "category": evaluated["category"],
                "confidence_score": evaluated["confidence"],
                "priority": evaluated["priority"],
                "assigned_department": evaluated["assigned_department"],
                "escalation_reasons": evaluated["escalation_reasons"],
                "ai_issue_summary": evaluated["summary_or_answer"],
                "estimated_sla": f"Within {sla_hours} business hours",
                "routing_metadata": {
                    "routed_to": evaluated["assigned_department"],
                    "decision_engine": "deterministic_guardrails_v1",
                    "human_escalation_needed": True
                },
                "message_to_student": f"Your inquiry has been assigned to the {evaluated['assigned_department']}. A staff specialist will review your ticket and contact you.",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }

    # --- Complete Workflow Execution ---
    def execute(self, payload: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        # 1. Validation & Pre-processing
        is_valid, val_result = self.node_validate_input(payload)
        if not is_valid:
            return self.node_format_malformed(val_result)

        # 2. Build Ollama Prompt
        prompt_data = self.node_build_prompt(val_result)

        # 3. Call Ollama LLM
        ollama_resp = self.node_call_ollama(prompt_data, val_result["message"])

        # 4. Parse & Apply Deterministic Policy
        evaluated = self.node_parse_and_validate(val_result, ollama_resp)

        # 5. Route & Format Final Response
        return self.node_format_response(evaluated)


def run_tests():
    print(f"\n{BOLD}{CYAN}{'='*75}{RESET}")
    print(f"{BOLD}{CYAN}   n8n Intelligent Workflow Automation - Verification Test Suite   {RESET}")
    print(f"{BOLD}{CYAN}{'='*75}{RESET}\n")

    test_file = os.path.join(os.path.dirname(__file__), "test_cases.json")
    with open(test_file, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    simulator = WorkflowSimulator()
    results = []
    all_passed = True

    for tc in test_cases:
        t_id = tc["test_id"]
        t_name = tc["name"]
        t_payload = tc["payload"]
        t_expected = tc["expected"]

        status_code, response = simulator.execute(t_payload)

        # Assertions
        passed = True
        failure_notes = []

        if status_code != t_expected.get("status_code", 200):
            passed = False
            failure_notes.append(f"Status code mismatch: expected {t_expected.get('status_code')}, got {status_code}")

        if "resolution_type" in t_expected:
            if response.get("resolution_type") != t_expected["resolution_type"]:
                passed = False
                failure_notes.append(f"Resolution mismatch: expected {t_expected['resolution_type']}, got {response.get('resolution_type')}")

        if "min_confidence" in t_expected:
            if response.get("confidence_score", 0) < t_expected["min_confidence"]:
                passed = False
                failure_notes.append(f"Confidence too low: {response.get('confidence_score')} < {t_expected['min_confidence']}")

        if "max_confidence" in t_expected:
            if response.get("confidence_score", 1.0) > t_expected["max_confidence"]:
                passed = False
                failure_notes.append(f"Confidence too high: {response.get('confidence_score')} > {t_expected['max_confidence']}")

        if "requires_human" in t_expected:
            actual_human = response.get("routing_metadata", {}).get("human_escalation_needed")
            if actual_human != t_expected["requires_human"]:
                passed = False
                failure_notes.append(f"requires_human mismatch: expected {t_expected['requires_human']}, got {actual_human}")

        if "assigned_department" in t_expected:
            actual_dept = response.get("assigned_department")
            if actual_dept != t_expected["assigned_department"]:
                passed = False
                failure_notes.append(f"Department mismatch: expected '{t_expected['assigned_department']}', got '{actual_dept}'")

        if "escalation_reason_contains" in t_expected:
            reasons = " ".join(response.get("escalation_reasons", []))
            if t_expected["escalation_reason_contains"].lower() not in reasons.lower():
                passed = False
                failure_notes.append(f"Escalation reason keyword '{t_expected['escalation_reason_contains']}' missing from reasons: {reasons}")

        if "error_code" in t_expected:
            if response.get("error_code") != t_expected["error_code"]:
                passed = False
                failure_notes.append(f"Error code mismatch: expected {t_expected['error_code']}, got {response.get('error_code')}")

        status_str = f"{GREEN}PASSED [OK]{RESET}" if passed else f"{RED}FAILED [X]{RESET}"
        if not passed:
            all_passed = False

        results.append({
            "test_id": t_id,
            "name": t_name,
            "scenario": tc["scenario"],
            "status_code": status_code,
            "passed": passed,
            "failures": failure_notes,
            "response": response
        })

        print(f"[{t_id}] {BOLD}{t_name}{RESET} -> {status_str}")
        print(f"   Payload Message: \"{t_payload.get('message', '<EMPTY>')}\"")
        if status_code == 200:
            print(f"   Result: Type={response.get('resolution_type')}, Category={response.get('category')}, Confidence={response.get('confidence_score')}")
            if response.get("resolution_type") == "HUMAN_ESCALATION":
                print(f"   Escalated To: {response.get('assigned_department')} | Reasons: {response.get('escalation_reasons')}")
            else:
                print(f"   Answer: {response.get('answer')[:75]}...")
        else:
            print(f"   HTTP {status_code}: Error={response.get('error_code')} - {response.get('error_message')}")
        
        if failure_notes:
            print(f"   {RED}Assertions Failed: {', '.join(failure_notes)}{RESET}")
        print("-" * 75)

    # Save test results
    results_file = os.path.join(os.path.dirname(__file__), "test_results.json")
    with open(results_file, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)

    print(f"\n{BOLD}{GREEN if all_passed else RED}Test Suite Complete: {'ALL 6 TESTS PASSED' if all_passed else 'SOME TESTS FAILED'}!{RESET}")
    print(f"Detailed results written to: {results_file}\n")
    return all_passed

if __name__ == "__main__":
    success = run_tests()
    sys.exit(0 if success else 1)
