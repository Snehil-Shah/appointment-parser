# Appointment Scheduler Assistant

> Single endpoint to parse appointment requests into schedules.

A backend service that parses natural language or document-based appointment requests and converts them into structured scheduling data. The system handles both typed text and noisy image inputs (e.g., scanned notes, emails).

![Demo](.assets/recording.gif)

> [!NOTE]
> 
> **The service is deployed on render at: https://appointment-parser-4b89.onrender.com**
> 
> Render's free tier spins down the server on inactivity, so be patient with the cold starts.

## Usage

### Run locally

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

The API will be available at:  
http://localhost:8000

### (Optional) Expose using ngrok

```bash
ngrok http 8000
```

Use the generated public URL to access the API remotely.

## API Reference

The root path exposes a simple interface to test the API.

### POST /parse-appointment

Parses a natural language or image-based appointment request into structured data.

**Input**
- `text` (optional, string): Appointment request text
- `file` (optional, image): Image containing appointment text  
At least one of `text` or `file` must be provided.

**Responses**
- `200 OK`: Parsed appointment or clarification request
- `400 Bad Request`: Missing input
- `422 Unprocessable Entity`: Invalid request format
- `500 Internal Server Error`: Model or parsing error

**Examples**
- Text input
```bash
curl -X POST http://localhost:8000/parse-appointment \
  -H "Content-Type: multipart/form-data" \
  -F 'text=Book dentist next Friday at 3pm'
```
- Image input (Example images in `/images` folder)
```bash
curl -X POST http://localhost:8000/parse-appointment \
  -H "Content-Type: multipart/form-data" \
  -F "file=@images/example.png"
```

### Interactive API Documentation

FastAPI automatically generates interactive OpenAPI documentation.

- Swagger UI: `/docs`
- OpenAPI JSON: `/openapi.json`

You can also use the test form at `/` to test the API with sample inputs.