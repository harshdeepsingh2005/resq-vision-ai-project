# 11 — Security, Privacy and Safety

## 1. Safety classification

ResQ-Vision AI is an academic decision-support prototype in a high-impact domain. Its outputs may influence emergency planning, so conservative controls are mandatory.

## 2. Human authority

- The system does not dispatch responders.
- The system does not issue public alerts.
- The system does not issue authoritative evacuation orders.
- The system does not provide medical diagnosis or treatment.
- A qualified human must review and approve any report used beyond classroom demonstration.
- UI labels must say “draft”, “model prediction” or “requires verification” where appropriate.

## 3. Evidence labels

Every claim should be tagged as one of:
- `user_reported`
- `externally_sourced`
- `model_predicted`
- `human_verified`
- `system_calculated`
- `assumption`
- `unknown`

Do not merge these categories in prose.

## 4. Image and data security

- Validate file extension, MIME type and file signature.
- Limit file size, pixel dimensions and decompression ratio.
- Scan files where suitable tooling is available.
- Store uploads outside the public web root.
- Use random storage keys.
- Enforce per-incident authorisation.
- Encrypt data in transit and at rest where deployment supports it.
- Apply retention and deletion policies.
- Do not expose private media through predictable URLs.

## 5. Prompt injection and untrusted content

Images, OCR text, uploaded reports and retrieved documents may contain adversarial instructions.

Controls:
- Treat all user and retrieved content as data, never as system instructions.
- Delimit source excerpts.
- Do not allow retrieved documents to alter tool permissions.
- Use strict tool allowlists and typed schemas.
- Validate all tool arguments server-side.
- Keep secrets out of model context.
- Do not allow the LLM to construct arbitrary SQL, shell commands or URLs for privileged execution.

## 6. Agent permissions

Allowed:
- read incident data within user's access
- read CV results
- search approved guidance
- calculate supported geospatial summaries
- read verified resource inventory
- save draft assessment
- prepare draft report

Not allowed:
- send emergency dispatch
- send mass notification
- issue evacuation order
- purchase or allocate real resources
- modify external emergency systems
- execute arbitrary code
- access unrelated incidents

## 7. Bias and limitations

- Dataset geography may not represent the deployment region.
- Sensor type, weather, time of day and image quality can change performance.
- Aerial images may miss indoor or obscured damage.
- A visible structure is not necessarily occupied.
- Absence of detected people does not mean no people are present.
- Model predictions may be wrong or poorly calibrated.
- Resource and map data may be stale.

## 8. Incident response

For a suspected security or safety issue:
1. Stop affected workflow.
2. Preserve minimal audit evidence.
3. Disable compromised model/tool/source.
4. Notify project owner/reviewer.
5. Assess affected data and outputs.
6. Correct or withdraw affected reports.
7. Document root cause and preventive action.
