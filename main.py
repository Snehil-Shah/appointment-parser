"""
AI-Powered Appointment Parser API

This module implements a minimal FastAPI backend that accepts either
plain text or image-based appointment requests and converts them into
structured scheduling data using Gemini Flash (multimodal).
"""

from dotenv import load_dotenv
load_dotenv()

import json
import os
from typing import Optional

from datetime import datetime, timezone

from fastapi import FastAPI, File, Form, UploadFile, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from google import genai
from google.genai import types

# -----------------------------------------------------------------------------
# App Initialization
# -----------------------------------------------------------------------------

app = FastAPI(
    title="AI Appointment Parser",
    description="Parses natural language or image-based appointment requests into structured JSON.",
    version="1.0.0",
)

# -----------------------------------------------------------------------------
# Gemini Client Initialization
# -----------------------------------------------------------------------------

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY environment variable is not set")

client = genai.Client(api_key=GEMINI_API_KEY)

MODEL_NAME = "gemini-3-flash-preview"  # Gemini Flash Preview (multimodal)

# -----------------------------------------------------------------------------
# Response Models (Swagger / OpenAPI clarity)
# -----------------------------------------------------------------------------

class Appointment(BaseModel):
    department: str = "Dentistry"
    date: str = "2025-01-10"
    time: str = "15:00"
    tz: str = "Asia/Kolkata"


class SuccessResponse(BaseModel):
    appointment: Appointment
    status: str = "ok"


class ClarificationResponse(BaseModel):
    status: str = "needs_clarification"
    message: str = "Ambiguous or missing date, time, or department"


# -----------------------------------------------------------------------------
# Helper Functions
# -----------------------------------------------------------------------------

def build_prompt() -> str:
    """
    Builds the system prompt instructing Gemini to return strict JSON output.
    Provides the current server datetime in explicit ISO-8601 format to allow
    deterministic resolution of relative date expressions (e.g., "next Friday").

    Returns:
        str: Prompt string.
    """
    now_utc = datetime.now(timezone.utc).isoformat()

    return (
        f"Current datetime (ISO-8601, UTC): {now_utc}\n"
        "Resolve all relative date/time expressions assuming Asia/Kolkata timezone.\n\n"
        "You are an AI assistant that parses appointment requests.\n"
        "You MUST return ONLY valid JSON.\n"
        "Do not include explanations, markdown, or extra text.\n\n"
        "Extract and return the following JSON structure:\n"
        "{\n"
        '  "raw_text": string,\n'
        '  "raw_confidence": number between 0 and 1,\n'
        '  "entities": {\n'
        '    "department": string or null,\n'
        '    "date_phrase": string or null,\n'
        '    "time_phrase": string or null\n'
        "  },\n"
        '  "normalized": {\n'
        '    "date": ISO-8601 date (YYYY-MM-DD) or null,\n'
        '    "time": 24h time (HH:MM) or null,\n'
        '    "tz": "Asia/Kolkata"\n'
        "  }\n"
        "}\n\n"
        "If information is missing or ambiguous, set the relevant fields to null."
    )


def validate_gemini_output(data: dict) -> bool:
    """
    Validates whether the Gemini response contains all required fields.

    Args:
        data (dict): Parsed Gemini JSON output.

    Returns:
        bool: True if valid, False otherwise.
    """
    try:
        if not data.get("raw_text"):
            return False

        entities = data.get("entities", {})
        normalized = data.get("normalized", {})

        required_entities = ["department", "date_phrase", "time_phrase"]
        required_normalized = ["date", "time", "tz"]

        if not all(key in entities for key in required_entities):
            return False

        if not all(key in normalized for key in required_normalized):
            return False

        if normalized.get("tz") != "Asia/Kolkata":
            return False

        return True
    except Exception:
        return False


# -----------------------------------------------------------------------------
# API Endpoint
# -----------------------------------------------------------------------------

@app.post(
    "/parse-appointment",
    response_model=SuccessResponse | ClarificationResponse,
)
async def parse_appointment(
    text: Optional[str] = Form(default=None),
    file: Optional[UploadFile] = File(default=None),
):
    """
    Parses an appointment request from text or image input.

    Accepts:
    - Plain text input via form field
    - Image input via multipart upload

    Returns:
    JSON response containing either:
    - Structured appointment data (status=ok)
    - Clarification request (status=needs_clarification)
    """
    if not text and not file:
        raise HTTPException(
            status_code=400,
            detail="Either text or image file must be provided",
        )

    prompt = build_prompt()

    try:
        # ---------------------------------------------------------------------
        # Build Gemini Input
        # ---------------------------------------------------------------------
        image_bytes = await file.read() if file else None

        if file and image_bytes:
            contents = [
                prompt,
                types.Part.from_bytes(
                    data=image_bytes,
                    mime_type=file.content_type,
                ),
            ]
        elif text:
            contents = f"{prompt}\n\nAppointment Request:\n{text}"
        else:
            raise HTTPException(
                status_code=400,
                detail="Either text or image file must be provided",
            )

        # ---------------------------------------------------------------------
        # Call Gemini
        # ---------------------------------------------------------------------
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=contents,
        )

        raw_output = response.text
        parsed_output = json.loads(raw_output)

    except json.JSONDecodeError:
        raise HTTPException(
            status_code=500,
            detail="Model returned invalid JSON",
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Gemini API error: {str(e)}",
        )

    # -------------------------------------------------------------------------
    # Guardrails
    # -------------------------------------------------------------------------
    if not validate_gemini_output(parsed_output):
        return {
            "status": "needs_clarification",
            "message": "Ambiguous or missing date, time, or department",
        }

    if (
        parsed_output["normalized"]["date"] is None
        or parsed_output["normalized"]["time"] is None
        or parsed_output["entities"]["department"] is None
    ):
        return {
            "status": "needs_clarification",
            "message": "Ambiguous or missing date, time, or department",
        }

    # -------------------------------------------------------------------------
    # Final Response
    # -------------------------------------------------------------------------
    return {
        "appointment": {
            "department": parsed_output["entities"]["department"].title(),
            "date": parsed_output["normalized"]["date"],
            "time": parsed_output["normalized"]["time"],
            "tz": parsed_output["normalized"]["tz"],
        },
        "status": "ok",
    }

# -----------------------------------------------------------------------------
# API test interface
# -----------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
async def root():
    """
    Simple HTML interface to test the appointment parser API.
    """
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>Appointment Parser</title>
    </head>
    <body>
        <h2>Test Appointment Parser</h2>

        <form action="/parse-appointment" method="post" enctype="multipart/form-data">
            <label>Appointment Text:</label><br>
            <textarea name="text" rows="4" cols="50"
                placeholder="Book dentist next Friday at 3pm"></textarea>
            <br><br>

            <label>Upload Image (optional):</label><br>
            <input type="file" name="file" accept="image/*">
            <br><br>

            <button type="submit">Submit</button>
        </form>

        <p>The response will be shown as raw JSON.</p>
    </body>
    </html>
    """

