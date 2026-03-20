# AI Travel Itinerary Planner

A Streamlit-based AI application for generating personalized single-city and multi-city travel plans with structured cost estimation, attraction research, hotel recommendations, and HTML email delivery.

## Table of Contents

- Overview
- Screenshots and Visuals
- Core Features
- Tech Stack
- Project Structure
- How It Works (End-to-End)
- Setup and Installation
- Environment Variables
- Run the Application
- Usage Guide
- Cost Model Details
- Email Delivery
- Troubleshooting
- LangChain Integration Guide (Technical)
- Security and Best Practices
- Future Enhancements

## Overview

This project combines deterministic travel-data processing with LLM-based narrative planning.

![Application Overview](Images/AI_Travel_UI.PNG)

It provides:
- A guided Streamlit UI for trip configuration.
- Multi-city input parsing and day distribution insights.
- Structured data retrieval for hotels and attractions.
- Deterministic cost breakdowns (group and per-person).
- AI-generated itinerary text aligned with user preferences.
- Rich HTML email delivery for better readability.

The design separates:
- UI and interaction flow (`app.py`)
- Deterministic planning and email utilities (`agent.py`)
- Tool modules for domain retrieval and cost logic (`tools/`)

## Screenshots and Visuals

### Landing and Input Experience

![Trip Input Form](Images/Jounery_Customisation_Options.PNG)

### Generated Results

![Generated Itinerary](Images/Itinerary-Details.PNG)

### Cost Breakdown

![Cost Bifurcation](Images/All_Cost_Included_Itinerary.PNG)
![Cost Breakdown Dashboard](Images/Cost_Breakdown_Estimated.PNG)

### Travel Estimation Conversion in Desired Currencies:

![Converted Currency](Images/Cost_Breakdown_INR.PNG)



### Email Output Preview

![HTML Email Preview](Images/Automated_Mailing_System.PNG)

## Core Features

- Single-city and multi-city trip planning.
- Budget-aware accommodation recommendations.
- Interest-aware attraction discovery.
- Currency conversion for displayed totals.
- Group and per-person cost visualization.
- Offline fallback mode when no LLM key is present.
- Research generation and itinerary generation as separate actions.
- Download and re-send itinerary options.
- Branded HTML email formatting for itinerary content.

## Tech Stack

- Python
- Streamlit
- Groq API (LLM)
- SERP API (hotel + attraction data retrieval)
- Brevo API (transactional email)
- Requests
- python-dotenv

## Project Structure

```text
AI-Travel-Itinerary-Planner/
  app.py
  agent.py
  requirements.txt
  .env
  tools/
    __init__.py
    attractions.py
    hotels.py
    cost.py
```

## Research and Quick Tips Section:

![Travel Trips Section](Images/Travel-Tips-Included.PNG)
![Travel Research Section](Images/Deep-Research-about-each-place.PNG)

![Local Currency Conversion Facility](Images/Cost_Breakdown_INR.PNG)

1. User enters trip details in Streamlit.
2. App parses destination input into one or multiple stops.
3. Optional research phase generates narrative destination insights.
4. Itinerary generation triggers deterministic planning pipeline:
   - Per-destination accommodation lookup
   - Per-destination attraction lookup
   - Deterministic cost calculation
   - Structured prompt section assembly
5. Planner LLM receives:
   - User constraints (style, budget, interests, mobility, requirements)
   - Optional research output
   - Mandatory structured planning data
6. App renders:
   - itinerary text
   - hotel summary
   - attraction summary
   - group + per-person cost metrics
7. If recipient email is provided, itinerary is sent as styled HTML via Brevo.

## Setup and Installation

### 1. Clone and enter project

```bash
git clone https://github.com/dev18kapadiaa/AI-Travel-Itinerary-Planner.git
cd AI-Travel-Itinerary-Planner
```

### 2. Create virtual environment

Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

## Environment Variables

Create a `.env` file in the project root.

```env
GROQ_API_KEY=your_groq_api_key
SERP_API_KEY=your_serpapi_key
BREVO_API_KEY=your_brevo_api_key
BREVO_SENDER_EMAIL=you@yourdomain.com
BREVO_SENDER_NAME=AI Travel Planner
```

Notes:
- If `GROQ_API_KEY` is missing, the app uses offline template responses.
- If `SERP_API_KEY` is missing, deterministic lookup tools return notes and empty data.
- If `BREVO_API_KEY` is missing, itinerary email sending is skipped with a clear message.

## Run the Application

```bash
streamlit run app.py
```

Then open the local URL shown in terminal (usually `http://localhost:8501`).

## Usage Guide

1. Select trip preferences in sidebar (style, budget, accommodation, interests, mobility).
2. Enter destination(s):
   - Single stop: one location
   - Multi-stop: comma-separated locations
3. Set date range and number of travelers.
4. (Optional) Add recipient email.
5. Use actions:
   - `Research Destination / Multi-Destination`
   - `Generate Itinerary`
   - `Quick Tips`
6. Review generated content and cost cards.
7. Download text itinerary or re-send via email.

## Cost Model Details

The deterministic cost model is in `tools/cost.py`.

It computes:
- `hotel_total`:
  - Sum of per-destination stay totals (when available), or fallback to selected nightly rate x nights.
- `attractions_total`:
  - Per-person attraction tickets multiplied by traveler count.
- `food_total`:
  - Per-day per-person heuristic by budget bucket x days x travelers.
- `miscellaneous_total`:
  - Per-day per-person heuristic by budget bucket x days x travelers.

Final outputs:
- Group total
- Per-person hotel share
- Per-person attractions, food, misc
- Per-person final total

## Email Delivery

The app sends itinerary emails through Brevo transactional API using HTML content.

Current behavior:
- Converts itinerary text into structured HTML blocks.
- Supports heading and list-like formatting.
- Uses a card-based template for readability and engagement.
- Provides clear success/failure status in app UI.

## Troubleshooting

### App starts but itinerary is generic
- Ensure `GROQ_API_KEY` is valid.
- Confirm selected model exists and has access.

### Hotels/attractions are empty
- Verify `SERP_API_KEY` is present and active.
- Check API quota and request limits.

### Email not delivered
- Verify `BREVO_API_KEY`, sender email/name, and recipient email.
- Check Brevo sender/domain verification state.
- Inspect API response details shown in UI warning.

### Formatting artifacts in UI messages
- Use plain text in `st.success` messages.
- Use `st.markdown` only when Markdown rendering is intended.

## LangChain Integration Guide as the Future Enhancement (Technical)

This project can be migrated to LangChain without changing UI controls, user flow, or prompt intent.

### Migration Strategy

1. Keep `app.py` UI as-is.
2. Replace current direct Groq call wrapper with LangChain chat model wrapper.
3. Preserve deterministic planning pipeline in `agent.py`.
4. Keep final prompt text and output sections unchanged.
5. Add optional LangChain tracing, retries, and observability.

### Suggested Target Architecture

- `LLM Adapter Layer`
  - Current: custom `llm_chat_completion` + simple agent wrapper.
  - Target: `ChatGroq` + `PromptTemplate` / `ChatPromptTemplate`.

- `Research Chain`
  - Input: user trip preferences.
  - Output: structured research narrative.

- `Planner Chain`
  - Input: user constraints + deterministic structured data + optional research context.
  - Output: final itinerary text.

- `Tool Layer`
  - Keep deterministic functions as plain Python (recommended).
  - Optionally expose hotel/attraction/cost functions as LangChain tools later with the interference of AI model.

### Minimal Migration Example (Conceptual)

```python
from langchain_groq import ChatGroq
from langchain_core.prompts import ChatPromptTemplate

llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=os.getenv("GROQ_API_KEY"), temperature=0.3)

prompt = ChatPromptTemplate.from_messages([
    ("system", "{system_context}"),
    ("human", "{user_prompt}")
])

chain = prompt | llm
result = chain.invoke({
    "system_context": "...",
    "user_prompt": "..."
})

content = result.content
```

### Recommended LangChain Packages

```bash
pip install langchain langchain-core langchain-groq
```

Optional:

```bash
pip install langsmith
```

### Practical Migration Steps

1. Add a new module (for example `llm_adapter.py`) for LangChain model initialization.
2. Replace calls to custom completion function with LangChain chain invocation.
3. Keep the same system-role description and user prompts.
4. Keep deterministic planning pipeline and cost functions unchanged.
5. Validate parity using fixed test inputs:
   - Same inputs
   - Similar structure of outputs
   - Same section ordering and UI rendering compatibility
6. Roll out behind a feature flag:
   - `USE_LANGCHAIN=true` to switch backend gradually.

### Advanced LangChain Enhancements

- Structured outputs with Pydantic parsers for stricter section validation.
- Runnable branching for offline fallback behavior.
- Retry policies for transient API failures.
- Callback tracing for debugging and performance tuning.
- Guardrail step to enforce required section order before final display/email.



## Future Enhancements

- Persist generated plans to a database.
- Add user authentication and saved trips.
- Add flight search functionality so that travel plan can be end-to-end.
- Add unit and integration tests for deterministic modules.