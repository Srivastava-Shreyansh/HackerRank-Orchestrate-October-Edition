#!/usr/bin/env python3
"""
Test script to verify Google AI Studio Gemini API Key connection.
Uses only Python standard library (urllib.request, json, os) - no pip packages needed!
"""

import os
import sys
import json
import urllib.request
import urllib.error
import time

def load_env():
    """Load GEMINI_API_KEY from environment or .env file if present."""
    key = os.environ.get("GEMINI_API_KEY")
    if key:
        return key.strip()
    
    env_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("GEMINI_API_KEY="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
    return None

def main():
    print("=" * 65)
    print(" Google AI Studio Gemini API Key Verification")
    print("=" * 65)

    api_key = load_env()
    if not api_key:
        print("\n[!] GEMINI_API_KEY not found in environment or .env file.")
        print("\nHow to set your Gemini API Key:")
        print("  Option 1 (PowerShell - current session):")
        print('    $env:GEMINI_API_KEY="YOUR_GEMINI_API_KEY_HERE"')
        print("\n  Option 2 (Command Prompt - current session):")
        print('    set GEMINI_API_KEY=YOUR_GEMINI_API_KEY_HERE')
        print("\n  Option 3 (.env file in repository root):")
        print('    Create a file named .env containing:')
        print('    GEMINI_API_KEY=YOUR_GEMINI_API_KEY_HERE')
        print("\nThen re-run: python test_gemini.py")
        print("=" * 65)
        return

    # Redact key for display
    masked_key = api_key[:6] + "..." + api_key[-4:] if len(api_key) > 10 else "***"
    print(f"\n[+] Found GEMINI_API_KEY: {masked_key}")
    print("[+] Connecting to Google AI Studio Gemini REST endpoint...")

    # We try gemini-1.5-flash as default on AI Studio Free Tier
    model_name = "gemini-1.5-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"

    sample_request_text = "Please permanently delete my customer account, wipe my saved payment methods, and remove my profile."
    prompt = f"""You are a deletion audit agent for HackerRank Orchestrate.
Task: Determine whether the following user message authorizes personal data deletion/account erasure.

Message: "{sample_request_text}"

Respond in JSON format:
{{"is_deletion_request": true, "intent": "ERASURE_REQUESTED", "confidence": 1.0, "reason": "brief explanation"}}"""

    payload = {
        "contents": [{
            "parts": [{"text": prompt}]
        }],
        "generationConfig": {
            "temperature": 0.0,
            "maxOutputTokens": 200
        }
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json"}
    )

    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            elapsed = time.time() - t0
            result = json.loads(resp.read().decode("utf-8"))
            
            print(f"[+] HTTP Status: {resp.status} (OK)")
            print(f"[+] Response Time: {elapsed:.2f}s")
            
            candidates = result.get("candidates", [])
            if candidates:
                content = candidates[0].get("content", {}).get("parts", [{}])[0].get("text", "")
                print("\n" + "-" * 40)
                print("Gemini Output:")
                print(content.strip())
                print("-" * 40)
                print("\n[SUCCESS] Your Gemini Free Tier API Key is working perfectly!")
            else:
                print("\n[!] API responded but returned no candidates:")
                print(result)

    except urllib.error.HTTPError as e:
        elapsed = time.time() - t0
        err_body = e.read().decode("utf-8", errors="replace")
        print(f"\n[-] HTTP Error {e.code}: {e.reason} ({elapsed:.2f}s)")
        print(f"[-] Details: {err_body}")
    except Exception as e:
        elapsed = time.time() - t0
        print(f"\n[-] Request failed ({elapsed:.2f}s): {e}")

    print("=" * 65)

if __name__ == "__main__":
    main()
