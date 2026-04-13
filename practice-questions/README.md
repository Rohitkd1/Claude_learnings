# Practice Questions — SDET Interview Prep

These questions are drawn from real SDET/Test Automation interviews at companies including Amazon, Google, Meta, Microsoft, Stripe, Shopify, Uber, and Airbnb.

## Structure

```
practice-questions/
├── selenium/
│   ├── coding-challenges.md     ← 25 coding problems (with expected answers hidden)
│   ├── framework-design.md      ← 10 open-ended system design questions
│   ├── scenario-based.md        ← 15 real interview dialogue scenarios
│   └── solutions/
│       ├── coding-solutions.md  ← Detailed solutions with explanations
│       └── framework-solutions.md
│
└── rest-api/
    ├── coding-challenges.md     ← 25 coding problems
    ├── framework-design.md      ← 10 system design questions
    ├── scenario-based.md        ← 15 scenario-based questions
    └── solutions/
        ├── coding-solutions.md
        └── framework-solutions.md
```

## Difficulty Tags

- `[Easy]` — Fundamental concepts, expected from all candidates
- `[Medium]` — Intermediate depth, the bulk of SDET interviews
- `[Hard]` — Advanced, distinguishes senior SDET candidates
- `[Design]` — Open-ended system design, no single right answer

## Concept Tags

Each question is tagged with the concept it tests, e.g., `[waits]`, `[POM]`, `[auth]`, `[schema]`.

## How to Use This

### Method 1: Active Recall
1. Read the question only (do not look at solutions)
2. Write your answer from memory — code or bullet points
3. Check solutions — note gaps

### Method 2: Timed Practice
- Easy: 3–5 minutes per question
- Medium: 10–15 minutes
- Hard: 20–30 minutes
- Design: 30–45 minutes (simulate a real interview)

### Method 3: Mock Interview
Pair with another person. One reads questions, the other answers verbally and codes on whiteboard/IDE. Reverse roles after each section.

## Study Schedule

| Day | Focus |
|-----|-------|
| 1–2 | Selenium coding challenges (Easy + Medium) |
| 3 | Selenium framework design |
| 4 | Selenium scenario-based |
| 5–6 | REST API coding challenges (Easy + Medium) |
| 7 | REST API framework design |
| 8 | REST API scenario-based |
| 9 | Hard questions across both sections |
| 10 | Full mock interview: pick 10 random questions |

## What Interviewers Are Actually Evaluating

Beyond whether you know the right answer:
1. **Communication**: Can you explain your thinking before you code?
2. **Trade-offs**: Do you mention limitations of your approach?
3. **Edge cases**: Do you think about failure modes unprompted?
4. **Debugging instinct**: When something's wrong, where do you look first?
5. **Production mindset**: Do you think about maintainability, not just correctness?
