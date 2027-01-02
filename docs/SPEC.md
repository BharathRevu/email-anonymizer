# Specification: Email Anonymization Service (PoC)

## 1. Purpose and context
Aurelius Support Services is a European customer support provider. It wants to share inbound support emails with an external Monitoring Partner who helps detect abuse such as harassment, threats, spam and fraud. For GDPR and contractual reasons, no raw personal data may leave Aurelius-controlled systems. This service anonymizes email content before it is shared, while keeping the text readable so that the partner can still judge intent and tone.

This repository is the proof of concept. It demonstrates the core anonymization logic, a REST API, a small demo interface, tests and a benchmark, and describes the path to production.

## 2. Scope
In scope: plain-text email body, optional subject, sender and timestamp, the entity types listed in section 4, a REST API with two endpoints, a demo interface, automated tests, a performance benchmark, Docker packaging and documentation.

Out of scope for the PoC: reading mail from Exchange Online or the ticketing system, attachments, HTML parsing, quoted reply chains, authentication, and a production-grade key vault. These are described as the path to production in the proposal deck.

## 3. Assumptions
- The NER recognizer supports English, Dutch and French using language-specific small spaCy models. Model errors and less complete language coverage in other recognizers remain possible; production should evaluate the full detection pipeline across all supported languages.
- Synthetic test data is acceptable, and plain text is acceptable.
- The service runs inside the customer environment, so all models run locally and nothing is sent to external services.
- Belgium is the default region for phone number and national number formats.

## 4. Entity types
The service must detect and replace at least these categories. The label is also the placeholder prefix.

- PERSON: individual names in free text.
- ORG: company or client names.
- JOB: profession or job title, for example Data Scientist or Nurse.
- EMAIL_ADDRESS: addresses such as user@domain.
- LOCATION: country, city, street and postal code. A complete address written in one place, such as a street, house number, postal code and city, becomes a single LOCATION entity.
- AMOUNT: monetary values with currency symbols or codes, decimals and both European and US separators.
- DATE_TIME: date-only values and timestamps, including fractional seconds.
- UNIVERSITY: universities and other educational institutions.
- PHONE_NUMBER: local and international formats.
- URL: links and bare domains.
- IBAN: European IBAN formats, with or without spaces.
- SSN: national identification numbers, for example formatted with dots and dashes.

The placeholder label for EMAIL_ADDRESS is EMAIL. PHONE_NUMBER keeps its full label; it is not shortened to PHONE.

## 5. Detection approach
Detection is hybrid, because the entity types differ in nature.

Structured values (email, URL, IBAN, phone, national number, amount, date and time) are found with patterns plus validation. IBANs use the standard checksum, phone numbers use a phone number library with Belgium as default region, and Belgian national numbers use their format and checksum. Validation only raises the confidence score. A failed checksum never rejects a match, because synthetic data or typos can contain invalid values, and missing personal data is worse than a false alarm.

Names, organizations and locations come from a spaCy language model wrapped as a Presidio recognizer. The model is loaded once at startup. Geopolitical entities, locations and facilities all map to LOCATION. A small address pattern supplements the model for street addresses and postal codes, and adjacent location parts are merged into one entity.

Job titles and universities have no good ready-made model, so they are detected from data files of known titles and institutions, matched case-insensitively on word boundaries, plus context patterns such as a title followed by the word at and an organization, or the phrase University of followed by a name. Confidence is higher when the context pattern matches. This is a known limitation: unseen titles will be missed.

Presidio provides the recognizer framework and the analysis step only. Replacement is implemented in our own code so we control numbering, consistency and positions.

### Customer-name allowlist
Maintain an explicit allowlist of the customer's own organization names and approved aliases, including Aurelius Support and Aurelius Support Services. After overlap resolution, remove any detection whose source span exactly matches an allowlist entry after lowercasing and collapsing whitespace. This applies regardless of the detected label, since entity labels may be unreliable; longer names such as Aurelius Support Services NV are not removed unless listed as exact entries.

## 6. Overlaps, conflicts and the error trade-off
Different detectors can mark overlapping text or give different labels to the same text. A single deterministic function sorts detections by span length (longest first), type priority, confidence score (highest first), then alphabetically by label. It keeps a detection only if it does not overlap one already kept.

1. A longer span wins over a shorter span it contains. For example, an email address wins over the person name inside it, so no part of the address leaks.
2. When spans overlap partially, the longer span wins too, then priority, then score, then alphabetical label.
3. The priority list, from highest, is: EMAIL, URL, IBAN, SSN, PHONE_NUMBER, DATE_TIME, AMOUNT, UNIVERSITY, JOB, ORG, LOCATION, PERSON. For example, Harvard University is labeled UNIVERSITY, not ORG.
4. If still tied, start, end, original value, and replacement decide the result, so it never depends on input order.

The service favors recall over precision. A missed personal value is a privacy incident, while an unnecessary replacement only costs a little readability. Thresholds are configurable per entity type, and the default thresholds are set low.

## 7. Placeholders and consistency
Each detected value is replaced by its label and a number, such as PERSON_1. Numbers start at 1 for each type and increase in order of first appearance in the email.

Within one request, the same value always receives the same placeholder across the body and metadata. Values are compared after lowercasing, collapsing whitespace and removing leading or trailing punctuation, so repeated spellings map to the same placeholder. Numbering starts at 1 per placeholder label in order of first appearance. Linking a first name to a later full name is optional and documented as a limitation if not done.

Cross-email consistency is optional and off by default. When enabled, the placeholder is built from a keyed hash of the normalized value, using a secret from an environment variable, for example PERSON_a3f9c2. The service refuses to start in this mode if the secret is missing. Risks are documented: values with little variety, such as phone numbers, can be guessed if the key leaks, so production needs a key vault, access control and key rotation. Pseudonymized data remains personal data under GDPR, which is why per-email numbering without any stored mapping is the default.

Replacement is applied from the end of the text towards the start so earlier positions remain valid. The rest of the message is left unchanged.

## 8. Metadata
If subject and sender are provided, they go through the same detection, resolution and allowlist steps as the body, using the same pseudonymizer state so repeated values share placeholders. They are returned as anonymized metadata, while the entity list contains body entities only. A parseable timestamp is rounded down to the hour in ISO 8601 form while preserving its timezone offset; a date-only value remains a date. An unparseable timestamp is omitted.

## 9. API contract
POST /anonymize accepts a JSON body with a required text field and optional subject, sender, timestamp and options. Options include switching on cross-email pseudonymization and including original values in the entity list.

The response contains the anonymized text, optional `anonymized_subject` and `anonymized_sender`, the generalized timestamp, a body-only list of entities, the configuration version and a request id. Each entity has an `entity_type`, `replacement`, `start`, `end`, and `confidence` field, plus `original_value` only when requested and allowed in the PoC.

GET /health returns the service status and the loaded model and configuration versions.

Errors are returned as structured JSON with a code and a message. Messages never contain any part of the input. Requests above a configured maximum size are rejected.

## 10. Security and privacy requirements
- The service runs inside the customer-controlled environment, and all models run locally.
- Raw personal data is never logged. Logs contain only the request id, text length, entity counts per type, durations and error categories. If debugging is ever needed, the proposed approach is sampling with redaction and restricted access.
- Secrets are read from environment variables in the PoC and from a key vault in production.
- GDPR principles supported: data minimization (only anonymized content leaves), purpose limitation (the output is for abuse monitoring), and confidentiality (local processing, no raw text in logs).

## 11. Auditability and versioning
Every response includes the configuration version. The configuration version covers the model version, the pattern rules, the data files for job titles and universities, the priority list and the thresholds. Any change to one of them changes the version, so each anonymization decision can be traced back. Updates are released through the normal review and test process and validated against the evaluation set before rollout.

## 12. Performance targets
Production target: emails of 2 to 8 KB, peak 10 to 20 emails per second, under 500 ms per email. The PoC may be slower. The benchmark reports median, 95th and 99th percentile latency and throughput on the provided test emails, and the path to the target is described: small model, models loaded once, batch processing, several worker processes and replicas, and compiled patterns.

## 13. Quality and testing
- Unit tests for each entity type, including negative cases.
- Unit tests for the resolver, including a check that shuffling the input never changes the output.
- Unit tests for the placeholder and consistency logic.
- An end-to-end test using the example below and the provided synthetic emails with expected outputs.
- An evaluation script reporting precision and recall per entity type against the expected outputs.
- API tests for both endpoints, including invalid input and oversized input.

## 14. Deployment and demo
The service is packaged with Docker and starts with one command, together with the demo interface. The demo interface is a small web app with a text input, the anonymized output and an entity table. A README explains local run, Docker run, API examples, configuration, tests, the benchmark, known limitations and the path to production.

## 15. Reference example (Appendix A of the RFP)
Input:
Hello, I'm John Doe, Data Scientist at Ordina.
Email: john.doe@ordina.be, Phone: 015 29 58 58
Address: Blarenberglaan 3b, 2800 Mechelen
Website: https://www.ordina.com/
Studied at Harvard University
Invoice 50.000 euro (written with the euro sign) on 2022-12-27 08:26:49.21 to BE68 5390 0754 7034
SSN: 82.05.30-025.56

Expected output style:
Hello, I'm PERSON_1, JOB_1 at ORG_1.
Email: EMAIL_1, Phone: PHONE_NUMBER_1
Address: LOCATION_1
Website: URL_1
Studied at UNIVERSITY_1
Invoice AMOUNT_1 on DATE_TIME_1 to IBAN_1
SSN: SSN_1

Points this example tests: the person name inside the email address must not leak, the full address is one location, Harvard University is a university and not an organization, the amount uses a European separator and a currency symbol, the timestamp has fractional seconds, the IBAN contains spaces, and the national number uses dots and a dash.

## 16. Known limitations (to state openly)
English only, job titles limited to the data file, addresses partly pattern-based, no attachments or HTML, first name to full name linking not guaranteed, and re-identification through context (such as a rare job in a small town) is reduced but not eliminated. A single-word name immediately followed by a colon may be treated as a field label and missed; this is more likely in chat-style text than in email.