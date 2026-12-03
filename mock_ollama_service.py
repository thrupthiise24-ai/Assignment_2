#!/usr/bin/env python3
"""
Mock Ollama Service for n8n Intelligent Workflow Automation
Simulates Ollama's local LLM API (http://localhost:11434/api/generate)
"""

import json
import re
from datetime import datetime, timezone
from http.server import HTTPServer, BaseHTTPRequestHandler
import sys
import argparse

class MockOllamaHandler(BaseHTTPRequestHandler):
    def _set_headers(self, status=200, content_type="application/json"):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_OPTIONS(self):
        self._set_headers(200)

    def do_GET(self):
        if self.path == "/" or self.path == "/api/version":
            self._set_headers(200)
            self.wfile.write(json.dumps({"version": "0.40.16-mock"}).encode("utf-8"))
        elif self.path == "/api/tags":
            self._set_headers(200)
            self.wfile.write(json.dumps({
                "models": [
                    {"name": "llama3:latest", "size": 4661224676},
                    {"name": "mistral:latest", "size": 4109841804}
                ]
            }).encode("utf-8"))
        else:
            self._set_headers(200)
            self.wfile.write(b"Ollama is running")

    def do_POST(self):
        if self.path == "/api/generate":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            
            try:
                request_data = json.loads(body)
            except Exception as e:
                self._set_headers(400)
                self.wfile.write(json.dumps({"error": f"Invalid JSON body: {str(e)}"}).encode("utf-8"))
                return

            prompt = request_data.get("prompt", "")
            model_name = request_data.get("model", "llama3")

            # Extract the actual student message from the prompt
            student_message = ""
            msg_match = re.search(r'Student Message:\s*"([^"]+)"', prompt, re.IGNORECASE)
            if msg_match:
                student_message = msg_match.group(1)
            else:
                msg_match = re.search(r'Message:\s*"([^"]+)"', prompt, re.IGNORECASE)
                if msg_match:
                    student_message = msg_match.group(1)
                else:
                    student_message = prompt

            simulated_response = self.classify_inquiry(student_message)

            response_payload = {
                "model": model_name,
                "created_at": datetime.now(timezone.utc).isoformat(),
                "response": json.dumps(simulated_response),
                "done": True,
                "total_duration": 420000000,
                "load_duration": 12000000,
                "prompt_eval_count": 85,
                "eval_count": 92
            }

            self._set_headers(200)
            self.wfile.write(json.dumps(response_payload).encode("utf-8"))
        else:
            self._set_headers(404)
            self.wfile.write(json.dumps({"error": "Endpoint not found"}).encode("utf-8"))

    def classify_inquiry(self, message: str) -> dict:
        lower = message.lower()

        # 1. Check for explicit human request
        human_phrases = ["speak to a human", "talk to a human", "speak to someone", "real person", "human advisor", "advisor directly", "appeal"]
        requested_human = any(phrase in lower for phrase in human_phrases)

        # 2. Check for sensitive personal / hardship / distress
        sensitive_keywords = ["medical emergency", "hardship", "financial distress", "cannot pay", "depress", "suicide", "crisis", "harass"]
        is_sensitive = any(kw in lower for kw in sensitive_keywords)

        # 3. Check for uncertain / vague queries
        uncertain_keywords = ["my thing is not working", "some issue", "help me with stuff", "broken thing", "not working properly"]
        is_uncertain = any(kw in lower for kw in uncertain_keywords) or len(message.strip().split()) <= 4

        # Scenario Handling
        if is_sensitive:
            return {
                "category": "Financial" if ("pay" in lower or "tuition" in lower or "fee" in lower) else "Sensitive_Personal",
                "confidence": 0.88,
                "summary_or_answer": "Student reports an urgent personal hardship / financial emergency affecting tuition payments. Requires human case worker intervention.",
                "priority": "High",
                "requires_human": True,
                "reason": "Contains sensitive personal and financial hardship circumstances requiring human discretion."
            }
        elif requested_human:
            return {
                "category": "Academic" if ("grade" in lower or "course" in lower or "exam" in lower) else "General_FAQ",
                "confidence": 0.82,
                "summary_or_answer": "Student disputes mid-term grading and explicitly requests an in-person or direct conference with an academic advisor.",
                "priority": "High" if "grade" in lower else "Medium",
                "requires_human": True,
                "reason": "Student explicitly requested direct communication with a human advisor."
            }
        elif is_uncertain:
            return {
                "category": "IT_Support",
                "confidence": 0.42,
                "summary_or_answer": "The inquiry lacks necessary technical details, specific error messages, or context regarding what system is malfunctioning.",
                "priority": "Medium",
                "requires_human": True,
                "reason": "Low confidence due to ambiguous and insufficient input details."
            }
        elif "library" in lower and ("hour" in lower or "open" in lower or "exam" in lower):
            return {
                "category": "General_FAQ",
                "confidence": 0.96,
                "summary_or_answer": "During final exam week, the University Main Library operates 24/7. Quiet study floors are accessible via student ID badge scanning after 10:00 PM.",
                "priority": "Low",
                "requires_human": False,
                "reason": "High confidence match with official campus library operating policy."
            }
        elif "wi-fi" in lower or "wifi" in lower or "network" in lower or "connect" in lower:
            return {
                "category": "IT_Support",
                "confidence": 0.93,
                "summary_or_answer": "To connect to campus Wi-Fi, select the 'Campus-Secure' network and log in using your student portal credentials (ID and password). Ensure WPA2-Enterprise is enabled.",
                "priority": "Low",
                "requires_human": False,
                "reason": "High confidence match with IT standard network setup documentation."
            }
        elif "registration" in lower or "prerequisite" in lower or "course" in lower:
            return {
                "category": "Academic",
                "confidence": 0.89,
                "summary_or_answer": "Course registration for the upcoming semester opens on Monday at 08:00 AM via the Student Information Portal.",
                "priority": "Medium",
                "requires_human": False,
                "reason": "Routine academic calendar query."
            }
        else:
            return {
                "category": "General_FAQ",
                "confidence": 0.78,
                "summary_or_answer": f"Inquiry regarding '{message[:50]}...' received. Please refer to student services handbook or reply for assistance.",
                "priority": "Low",
                "requires_human": False,
                "reason": "Standard automated inquiry classification."
            }

def run_mock_server(host="127.0.0.1", port=11434):
    server_address = (host, port)
    httpd = HTTPServer(server_address, MockOllamaHandler)
    print(f"[*] Mock Ollama API Server running on http://{host}:{port}")
    print("[*] Ready to accept n8n HTTP Request node calls on /api/generate")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[*] Shutting down Mock Ollama server.")
        httpd.server_close()

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mock Ollama Server for n8n Automation")
    parser.add_argument("--host", default="127.0.0.1", help="Host address (default: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=11434, help="Port (default: 11434)")
    args = parser.parse_args()
    run_mock_server(args.host, args.port)
