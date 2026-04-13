# SDET Interview Prep Repository

> **Target audience:** 2+ years Python/pytest/Selenium/REST API experience.  
> Skip the basics — this repo goes deep on architecture, edge cases, and interview patterns.

---

## Repository Structure

```
interview-prep/
├── README.md                    ← You are here
├── PROGRESS.md                  ← Track your study progress
├── requirements.txt             ← All pinned dependencies
├── .gitignore
├── selenium/
│   ├── README.md                ← Selenium learning path
│   ├── theory/                  ← 12 deep-dive theory files
│   └── examples/                ← Runnable Python examples + POM mini-framework
├── rest-api/
│   ├── README.md                ← REST API learning path
│   ├── theory/                  ← 12 deep-dive theory files
│   └── examples/                ← Runnable Python examples + API framework
└── practice-questions/
    ├── selenium/                ← 20+ Qs: coding, design, scenario (+ solutions)
    └── rest-api/                ← 20+ Qs: coding, design, scenario (+ solutions)
```

---

## Quick Navigation

### Selenium
| # | Topic | File |
|---|-------|------|
| 01 | Architecture (how Selenium actually works) | [selenium/theory/01-architecture.md](selenium/theory/01-architecture.md) |
| 02 | Locator strategies & priority | [selenium/theory/02-locators-strategies.md](selenium/theory/02-locators-strategies.md) |
| 03 | Waits & synchronization (the #1 source of flakiness) | [selenium/theory/03-waits-synchronization.md](selenium/theory/03-waits-synchronization.md) |
| 04 | WebDriver API deep dive | [selenium/theory/04-webdriver-api.md](selenium/theory/04-webdriver-api.md) |
| 05 | Handling complex elements: iframes, windows, alerts, dropdowns | [selenium/theory/05-handling-elements.md](selenium/theory/05-handling-elements.md) |
| 06 | ActionChains & advanced interactions | [selenium/theory/06-action-chains.md](selenium/theory/06-action-chains.md) |
| 07 | Exception handling & recovery | [selenium/theory/07-exceptions-handling.md](selenium/theory/07-exceptions-handling.md) |
| 08 | Selenium 4.x features (CDP, relative locators, Selenium Manager) | [selenium/theory/08-selenium4-features.md](selenium/theory/08-selenium4-features.md) |
| 09 | Framework design: POM, Page Factory, Screenplay | [selenium/theory/09-framework-design.md](selenium/theory/09-framework-design.md) |
| 10 | Parallel execution with pytest-xdist & Grid | [selenium/theory/10-parallel-execution.md](selenium/theory/10-parallel-execution.md) |
| 11 | Docker & Selenium Grid setup | [selenium/theory/11-docker-grid.md](selenium/theory/11-docker-grid.md) |
| 12 | Best practices & anti-patterns | [selenium/theory/12-best-practices.md](selenium/theory/12-best-practices.md) |

### REST API
| # | Topic | File |
|---|-------|------|
| 01 | HTTP fundamentals: methods, idempotency, status codes | [rest-api/theory/01-http-fundamentals.md](rest-api/theory/01-http-fundamentals.md) |
| 02 | Headers, content types, encoding | [rest-api/theory/02-headers-content-types.md](rest-api/theory/02-headers-content-types.md) |
| 03 | Authentication: Basic, Bearer, OAuth2, API keys | [rest-api/theory/03-authentication.md](rest-api/theory/03-authentication.md) |
| 04 | REST principles & HATEOAS | [rest-api/theory/04-rest-principles.md](rest-api/theory/04-rest-principles.md) |
| 05 | `requests` library: sessions, timeouts, retries | [rest-api/theory/05-requests-library.md](rest-api/theory/05-requests-library.md) |
| 06 | JSON Schema validation | [rest-api/theory/06-json-schema-validation.md](rest-api/theory/06-json-schema-validation.md) |
| 07 | API test design: positive, negative, boundary | [rest-api/theory/07-api-test-design.md](rest-api/theory/07-api-test-design.md) |
| 08 | Contract testing with Pact | [rest-api/theory/08-contract-testing.md](rest-api/theory/08-contract-testing.md) |
| 09 | API framework design | [rest-api/theory/09-api-framework-design.md](rest-api/theory/09-api-framework-design.md) |
| 10 | Mocking & stubbing (responses, pytest-mock, WireMock) | [rest-api/theory/10-mocking-stubbing.md](rest-api/theory/10-mocking-stubbing.md) |
| 11 | Performance & security testing basics | [rest-api/theory/11-performance-security.md](rest-api/theory/11-performance-security.md) |
| 12 | Best practices & anti-patterns | [rest-api/theory/12-best-practices.md](rest-api/theory/12-best-practices.md) |

### Practice Questions
| Topic | Coding Challenges | Framework Design | Scenario-Based |
|-------|-----------------|-----------------|----------------|
| Selenium | [coding-challenges.md](practice-questions/selenium/coding-challenges.md) | [framework-design.md](practice-questions/selenium/framework-design.md) | [scenario-based.md](practice-questions/selenium/scenario-based.md) |
| REST API | [coding-challenges.md](practice-questions/rest-api/coding-challenges.md) | [framework-design.md](practice-questions/rest-api/framework-design.md) | [scenario-based.md](practice-questions/rest-api/scenario-based.md) |

---

## 2-Week Study Plan

> **Assumption:** 2–3 hours per day. Adjust if your interview is sooner.

### Week 1 — Selenium Mastery

| Day | Focus | Files | Goal |
|-----|-------|-------|------|
| **Day 1** | Architecture + Locators | `selenium/theory/01`, `02` | Understand the W3C protocol; master locator priority |
| **Day 2** | Waits & Synchronization | `selenium/theory/03` + `examples/03` | Eliminate all uses of `time.sleep()`; write custom EC |
| **Day 3** | WebDriver API + Complex Elements | `selenium/theory/04`, `05` + `examples/04` | Handle iframes, windows, alerts confidently |
| **Day 4** | ActionChains + Exceptions | `selenium/theory/06`, `07` + `examples/05` | Drag-and-drop, hover menus, retry decorators |
| **Day 5** | Selenium 4.x & Framework Design | `selenium/theory/08`, `09` + `examples/06`, `07`, `08` | Use CDP; build a working POM framework |
| **Day 6** | Parallel Execution + Docker Grid | `selenium/theory/10`, `11` + `examples/09` | Run tests in parallel; understand Grid architecture |
| **Day 7** | Review + Practice | `selenium/theory/12` + `practice-questions/selenium/` | Attempt all coding challenges; review best practices |

### Week 2 — REST API Mastery

| Day | Focus | Files | Goal |
|-----|-------|-------|------|
| **Day 8** | HTTP Fundamentals + Headers | `rest-api/theory/01`, `02` + `examples/01` | Explain idempotency, status codes, content negotiation |
| **Day 9** | Authentication | `rest-api/theory/03` + `examples/02`, `06` | Implement OAuth2 flow; handle token refresh |
| **Day 10** | REST Principles + `requests` Library | `rest-api/theory/04`, `05` + `examples/03` | Session reuse, retry with backoff, timeouts |
| **Day 11** | Schema Validation + Test Design | `rest-api/theory/06`, `07` + `examples/04` | Write schema validators; design test suites |
| **Day 12** | Contract Testing + Framework Design | `rest-api/theory/08`, `09` + `examples/07` | Understand Pact; build a layered API framework |
| **Day 13** | Mocking + Performance + Security | `rest-api/theory/10`, `11` + `examples/05`, `08` | Mock HTTP calls; basic perf metrics; OWASP top API risks |
| **Day 14** | Review + Full Practice | `rest-api/theory/12` + `practice-questions/rest-api/` | All coding + scenario questions; mock interview drill |

---

## Interview Preparation Tips

1. **Know your framework cold** — be able to code a POM class from scratch in < 5 minutes
2. **Synchronization is everything** — interviewers love flaky test questions
3. **Always mention trade-offs** — no approach is universally best; show you can reason about them
4. **Scenario questions want process, not just answers** — walk through how you *investigate* before you fix
5. **Framework design = scalability** — think about multi-env, reporting, CI integration from day one

---

## Setup

```bash
# Clone and install dependencies
git clone <this-repo>
cd interview-prep
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# Run the REST API examples (no browser needed)
cd rest-api/examples
python 01_basic_requests.py

# Run the POM mini-framework tests
cd selenium/examples/08_pom_example
pip install -r requirements.txt
pytest tests/ -v
```

> **Note on Selenium examples:** Selenium 4.x with Selenium Manager downloads drivers automatically.  
> No ChromeDriver/geckodriver setup needed.
