# 11 — Docker & Selenium Grid

## What Interviewers Ask

- "How does Selenium Grid work? What are the components?"
- "How would you set up a Selenium Grid with Docker?"
- "What's the difference between Grid 3 and Grid 4?"
- "How do you run cross-browser tests on Grid?"

---

## Selenium Grid Architecture

### Grid 4 Components

```
┌─────────────────────────────────────────────────────┐
│                    Grid Router                        │
│    (receives test requests, routes to sessions)       │
└─────────────────┬───────────────────────────────────┘
                  │
          ┌───────▼────────┐
          │  Session Map   │
          │ (tracks active │
          │   sessions)    │
          └───────┬────────┘
                  │
    ┌─────────────┼─────────────┐
    ▼             ▼             ▼
┌───────┐    ┌───────┐    ┌───────┐
│ Node  │    │ Node  │    │ Node  │
│Chrome │    │Firefox│    │ Edge  │
└───────┘    └───────┘    └───────┘
```

Grid 4 decomposed architecture:
- **Router** — receives all HTTP requests, routes new sessions to distributor
- **Distributor** — finds available nodes with matching capabilities
- **Session Map** — tracks which session is on which node
- **Node** — runs the actual browser and browser driver
- **Event Bus** — internal messaging between components

In practice, most teams use **Standalone mode** or **Docker Hub+Node**.

---

## Selenium Grid 4 — Docker Compose Setup

```yaml
# docker-compose.yml — Selenium Grid with Chrome and Firefox nodes

version: "3.8"

services:
  selenium-hub:
    image: selenium/hub:4.18.1
    container_name: selenium-hub
    ports:
      - "4442:4442"   # Event bus publish
      - "4443:4443"   # Event bus subscribe
      - "4444:4444"   # HTTP / Grid console
    environment:
      - SE_SESSION_REQUEST_TIMEOUT=300
      - SE_SESSION_RETRY_INTERVAL=2

  chrome:
    image: selenium/node-chrome:4.18.1
    shm_size: "2gb"   # Shared memory — prevents Chrome crashes in containers
    depends_on:
      - selenium-hub
    environment:
      - SE_EVENT_BUS_HOST=selenium-hub
      - SE_EVENT_BUS_PUBLISH_PORT=4442
      - SE_EVENT_BUS_SUBSCRIBE_PORT=4443
      - SE_NODE_MAX_SESSIONS=3       # How many Chrome instances this node runs
      - SE_NODE_SESSION_TIMEOUT=300
    deploy:
      replicas: 2   # Scale to 2 Chrome nodes

  firefox:
    image: selenium/node-firefox:4.18.1
    shm_size: "2gb"
    depends_on:
      - selenium-hub
    environment:
      - SE_EVENT_BUS_HOST=selenium-hub
      - SE_EVENT_BUS_PUBLISH_PORT=4442
      - SE_EVENT_BUS_SUBSCRIBE_PORT=4443
      - SE_NODE_MAX_SESSIONS=2

  # Video recording (optional)
  chrome-video:
    image: selenium/video:ffmpeg-7.0-20240419
    depends_on:
      - chrome
    environment:
      - DISPLAY_CONTAINER_NAME=chrome
      - FILE_NAME=chrome-video.mp4
    volumes:
      - ./videos:/videos
```

```bash
# Start the Grid
docker-compose up -d

# Check Grid status
curl http://localhost:4444/status | python3 -m json.tool

# Grid console (visual)
open http://localhost:4444/ui

# Scale Chrome nodes
docker-compose up -d --scale chrome=5

# Stop
docker-compose down
```

---

## Standalone Mode (Simple Setup)

```yaml
# docker-compose-standalone.yml — single container with hub + nodes
version: "3.8"
services:
  selenium-standalone:
    image: selenium/standalone-chrome:4.18.1
    shm_size: "2gb"
    ports:
      - "4444:4444"
      - "7900:7900"   # noVNC — view browser visually
    environment:
      - SE_NODE_MAX_SESSIONS=5
```

```bash
docker-compose -f docker-compose-standalone.yml up -d
# View browser at http://localhost:7900 (password: secret)
```

---

## Dynamic Grid (Selenium Grid 4.1+)

Dynamic Grid provisions browser containers on demand — no idle nodes running.

```yaml
# docker-compose-dynamic.yml
version: "3.8"
services:
  selenium-hub:
    image: selenium/hub:4.18.1
    ports:
      - "4444:4444"
    volumes:
      - ./config.toml:/opt/selenium/config.toml  # Grid config
      - /var/run/docker.sock:/var/run/docker.sock  # Docker socket for spawning nodes

  # No static node services — Grid creates them dynamically
```

```toml
# config.toml — Dynamic Grid configuration
[node]
detect-drivers = false
driver-implementation = []

[[node.driver-configuration]]
display-name = "Chrome"
stereotype = '{"browserName": "chrome", "browserVersion": "latest", "se:nodeDockerImage": "selenium/node-chrome"}'
max-sessions = 5

[[node.driver-configuration]]
display-name = "Firefox"
stereotype = '{"browserName": "firefox", "se:nodeDockerImage": "selenium/node-firefox"}'
max-sessions = 3
```

---

## Connecting Tests to the Grid

```python
# conftest.py

import pytest
from selenium import webdriver
import os

GRID_URL = os.getenv("SELENIUM_REMOTE_URL", "http://localhost:4444")

@pytest.fixture(params=["chrome", "firefox"], scope="function")
def driver(request):
    """Run each test on both Chrome and Firefox via Grid."""
    browser = request.param
    
    match browser:
        case "chrome":
            options = webdriver.ChromeOptions()
            options.add_argument("--start-maximized")
        case "firefox":
            options = webdriver.FirefoxOptions()
            options.set_preference("browser.download.folderList", 2)
        case _:
            raise ValueError(f"Unknown browser: {browser}")
    
    # Connect to Grid instead of local driver
    d = webdriver.Remote(
        command_executor=f"{GRID_URL}/wd/hub",
        options=options
    )
    
    # Useful: add test name to browser session for Grid UI visibility
    d.execute_script(
        "sauce:job-name={}".format(request.node.name)
    ) if "saucelabs" in GRID_URL else None
    
    yield d
    d.quit()

# Run with Grid:
# SELENIUM_REMOTE_URL=http://selenium-hub:4444 pytest -n 4
```

---

## Grid in CI/CD (GitHub Actions Example)

```yaml
# .github/workflows/selenium-tests.yml
name: Selenium Tests

on: [push, pull_request]

jobs:
  selenium-tests:
    runs-on: ubuntu-latest
    
    services:
      selenium:
        image: selenium/standalone-chrome:4.18.1
        options: --shm-size="2g"
        ports:
          - 4444:4444
    
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
      
      - name: Install dependencies
        run: pip install -r requirements.txt
      
      - name: Wait for Grid to be ready
        run: |
          for i in {1..30}; do
            curl -s http://localhost:4444/status | grep -q '"ready":true' && break
            echo "Waiting for Grid... ($i/30)"
            sleep 2
          done
      
      - name: Run tests
        env:
          SELENIUM_REMOTE_URL: http://localhost:4444
          BASE_URL: http://localhost:8080
        run: pytest tests/ -n 4 --dist=loadfile -v
      
      - name: Upload screenshots on failure
        uses: actions/upload-artifact@v4
        if: failure()
        with:
          name: failure-screenshots
          path: screenshots/
```

---

## Monitoring Grid

```bash
# Grid API endpoints
GET /status                # Overall readiness, node list
GET /sessions              # Active sessions
GET /se/grid/api/config    # Grid configuration

# Using curl
curl http://localhost:4444/status
curl http://localhost:4444/sessions | python3 -m json.tool

# Python — check grid health before running tests
import requests

def wait_for_grid(grid_url: str, timeout: int = 60):
    import time
    start = time.time()
    while time.time() - start < timeout:
        try:
            resp = requests.get(f"{grid_url}/status", timeout=5)
            if resp.json().get("value", {}).get("ready"):
                return True
        except requests.RequestException:
            pass
        time.sleep(2)
    raise TimeoutError(f"Grid at {grid_url} not ready after {timeout}s")
```

---

## Grid 3 vs Grid 4 Comparison

| Feature | Grid 3 | Grid 4 |
|---------|--------|--------|
| Architecture | Hub + Nodes (simple) | Distributed components |
| Configuration | `-role hub`, `-role node` flags | Standalone/Hub/Node/Distributed |
| Docker support | Third-party images | Official Docker images + Compose |
| Dynamic scaling | Manual | Dynamic Grid with Docker/K8s |
| Observability | Limited UI | GraphQL API, better console |
| Browser download | Manual | Can auto-download via Selenium Manager |
| BiDi support | No | Yes (experimental) |

---

## Gotchas & Common Mistakes

| Mistake | Impact | Fix |
|---------|--------|-----|
| No `shm_size` in Docker | Chrome crashes in containers | Always set `shm_size: "2gb"` for Chrome nodes |
| Wrong Grid URL format | Connection refused | Grid 4 hub: `/`, not `/wd/hub` (though both work) |
| Not waiting for Grid startup | Tests start before Grid ready | Healthcheck loop before `pytest` command |
| Using `webdriver.Chrome()` against Grid | Local Chrome opened, not Grid | Use `webdriver.Remote(command_executor=GRID_URL)` |
| No session timeout | Hung sessions block nodes forever | Set `SE_NODE_SESSION_TIMEOUT=300` |

---

## Interview Questions on This Topic

**Q1: Explain how Selenium Grid distributes tests across nodes.**  
A: When a test calls `webdriver.Remote(command_executor=grid_url, options=options)`, it sends a new session request to the Grid Router. The Router passes it to the Distributor, which queries the Session Map for available nodes with matching capabilities (browser, version, platform). The Distributor assigns the session to an available node. The node starts the browser driver, creates a session, and the session ID is returned to the test. Subsequent WebDriver commands go to the Router, which looks up the Session Map to find which node handles that session ID and routes accordingly.

**Q2: Why do Chrome containers often crash in Docker and how do you fix it?**  
A: Chrome uses `/dev/shm` (shared memory) for rendering. Docker containers default to 64MB of `/dev/shm`, which is insufficient for Chrome's GPU-accelerated rendering pipeline. Chrome crashes when it runs out of shared memory. Fix: Add `shm_size: "2gb"` to the Docker service, or run Chrome with `--disable-dev-shm-usage --no-sandbox` flags (uses `/tmp` instead but may be slightly slower).

**Q3: How would you set up cross-browser testing in CI?**  
A: Start a Selenium Grid via Docker Compose in the CI job (as a service). Use parameterized fixtures in conftest.py with `params=["chrome", "firefox"]` so pytest creates one test run per browser. Connect using `webdriver.Remote`. Run with `-n auto` for parallel execution. Upload screenshots as artifacts on failure. The Grid UI (port 4444) shows real-time test distribution.

**Q4: What is Dynamic Grid and when would you use it?**  
A: Dynamic Grid provisions browser containers on demand via Docker or Kubernetes when a session is requested, then tears them down when done. No idle nodes sit running between tests. Use when: (1) You have variable load and don't want to over-provision. (2) You're running on Kubernetes and want auto-scaling. (3) You need different browser versions per test (each session can get a fresh container). Static nodes are simpler and better for teams with consistent load.
