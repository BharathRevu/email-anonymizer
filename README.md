# email-anonymizer

The pinned spaCy English, Dutch, and French models are installed with
`pip install -r requirements.txt`.
To download any model separately for the installed spaCy version, run
`python -m spacy download en_core_web_sm`,
`python -m spacy download nl_core_news_sm`, or
`python -m spacy download fr_core_news_sm`.

## Known limitations

- The address recognizer is tuned for Belgian addresses; unusual formats and
  postal-code conventions from other countries may be missed.
- The small language-specific spaCy models may miss or split personal names,
  particularly Dutch or French names and names written in uppercase.
- spaCy may label a job title as an organization; the resolver prioritizes the
  JOB detection over ORG when their spans overlap.
- A capitalized currency word after a four-digit number, such as `2000 Euro`,
  can currently be mistaken for a postal code and city.
- A single-word name immediately followed by a colon may be treated as a field
  label and missed, which can affect chat-style text.