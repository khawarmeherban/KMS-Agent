# Week 8 agent

This project puts the Week 8 lessons together: a Gemini call, tools, single-turn evals, Laminar tracing, and a bounded streaming agent loop.

## Run it

Copy `.env.example` to `.env` in this folder and add your `GEMINI_API_KEY`. Set `LMNR_PROJECT_API_KEY` to enable Laminar traces and hosted evals. In the course workspace, the app also accepts the shared `.env` one folder up.

From this folder:

```bash
uv sync
npm install
npm run dev
```

Open http://localhost:5173. To run the mocked-tool selection evals, use `npm run eval`. The model still makes the decisions, but the mock tools do not change files or run shell commands.

## How one chat request works

1. `src/App.jsx` sends the message to `/api/chat` and reads newline-delimited JSON events as they arrive.
2. `server/main.py` runs the agent in a worker thread. Callbacks put token and tool events into a queue, which FastAPI streams back to the page.
3. `agents.run.run_agent` keeps the conversation steps, asks Gemini for the next step, runs requested tools, and repeats until Gemini answers or the 20-round safety cap is reached.
4. `agents.run.stream_model` makes one streaming Gemini request. `add_delta` joins partial text, tool arguments, and thought signatures back into complete steps.
5. `agents.tools.execute_tool` finds a tool, validates its arguments with Pydantic, and runs it. The model sees only the tool's name, description, and JSON schema from `Tool.definition()`.
6. Laminar initializes when its project key is set. Gemini calls and the agent/tool spans appear in the linked Laminar project.

## Main functions

| Function | Simple job |
| --- | --- |
| `run_agent` | Controls the agent loop and enforces the round limit. |
| `stream_model` | Calls Gemini once and returns the new conversation steps. |
| `add_delta` | Reassembles the small pieces Gemini sends while streaming. |
| `execute_tool` | Checks the requested tool and arguments, then runs it. |
| `get_date_time` | Returns the local date and time, including the weekday. |
| `roll_dice` | Returns a random number from 1 through the requested number of sides. |
| `single_turn_with_mocks` | Lets evals test tool choices without running the tools. |
| `score_by_category` | Scores golden, secondary, and negative tool-selection cases. |

Run the local unit checks with:

```bash
uv run python -m unittest discover -s tests
```

To check the latest trace, run from the `ai-agent` folder:

```bash
npx lmnr-cli sql query "SELECT * FROM traces ORDER BY start_time DESC LIMIT 1" --json
```
