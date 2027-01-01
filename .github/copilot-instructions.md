# Instructions for GitHub Copilot

This repository is a proof of concept for an email anonymization service, built for a fictitious customer called Aurelius Support Services. Before generating or changing any code, read docs/SPEC.md. It is the single source of truth for requirements and design decisions. If a request conflicts with the spec, say so instead of silently deviating.

## What the project does
The service receives the plain-text body of an inbound email, plus optional subject, sender and timestamp. It detects personal and sensitive data and replaces each value with a typed placeholder such as PERSON_1 or IBAN_1. It returns the anonymized text and a structured list of detected entities with type, replacement, and start and end positions in the original text. The rest of the message must stay intact and readable, because the output is used by an external partner to detect abuse.

## Language and style
- Python 3.11 or newer. Use type hints everywhere and write a short docstring for every public function and class.
- Keep modules small, with one responsibility each, and keep functions short. Prefer clear names over comments.
- Prefer pure functions for detection, conflict resolution and replacement, so they are easy to test.
- Keep configuration (thresholds, type priorities, file paths, secrets) out of the logic and in a config module or environment variables.
- Do not add a new dependency without asking first, and explain why it is needed.
- Do not over-engineer. This is a four-hour PoC. Choose the simplest approach that satisfies the spec, and note production-grade alternatives in comments or in the README instead of building them.

## Privacy rules (never break these)
- Never log email text, entity values, subjects, sender addresses or any other personal data. Logs may contain only a request id, text length, entity counts per type, durations and error categories.
- Never print personal data in exception messages.
- Never send text to an external service or API. All models and rules run locally.
- Never hard-code secrets. Read them from environment variables and fail with a clear message if one is missing.
- Test data is synthetic, but write all code as if it were real customer data.

## Design rules to follow
- Detection is hybrid. Use deterministic patterns and validators for structured values (email, URL, IBAN, phone, national number, amount, date and time). Use the spaCy-based model for person, organization and location. Use data files for job titles and universities.
- A failed checksum, for example on an IBAN, lowers the confidence of a match but does not reject it. We prefer false positives over missed personal data.
- Overlaps and conflicting labels are resolved by one deterministic function using the order in the spec: longer span first, then type priority, then higher score, then alphabetical label. The result must not depend on input order.
- Placeholders are numbered per type in order of first appearance, and the same normalized value gets the same placeholder within one email.
- Replacement is done from the end of the text towards the start so earlier positions stay valid. The positions returned to clients always refer to the original text.
- Load models and compile patterns once at startup, never per request.

## Testing
- Write or update a pytest test for every new function or behavior. Include negative cases, for example a phone-like number inside an IBAN must not become a phone number.
- Use the example in Appendix A of the RFP, reproduced in docs/SPEC.md, as an end-to-end test. Also use the provided synthetic emails and expected outputs in tests/data.
- Tests must be deterministic and must not need network access.

## API rules
- Endpoints: POST /anonymize and GET /health, as specified in docs/SPEC.md.
- Validate input with pydantic, enforce a maximum text size, and return structured error responses that never echo the input text.
- Every response includes a request id and the configuration version.

## When you are unsure
Ask a short question or state your assumption in the answer. Do not invent library functions. If you are not sure an API exists, say so and point to the documentation.