# 09 — Frontend UX Specification

## 1. Product experience

The interface should feel like a calm, professional incident-analysis workspace rather than a flashy AI chatbot. Use clear status, evidence provenance and uncertainty indicators.

## 2. Main navigation

- Overview
- Incidents
- Map
- Analysis
- AI Assessments
- Guidance Library
- Reports
- Settings (admin)

## 3. Screens

### A. Overview dashboard
Show:
- incident counts by status and hazard
- recently updated incidents
- processing jobs
- assessments awaiting review
- clear note that this is a decision-support prototype

Do not display invented live statistics. Empty states should be explicit.

### B. Incident list
- Search and filters by hazard, status and date.
- Incident title, location label, status and last update.
- Create incident action.

### C. Create/edit incident
Fields:
- title
- hazard type
- reported time
- description
- location label
- optional coordinates
- source/provenance
- location verification state

### D. Incident workspace
Suggested tabs:
1. Summary
2. Media
3. CV Analysis
4. Map
5. AI Assessment
6. Activity/Audit
7. Reports

### E. Media analysis
- Image preview.
- Model/task selector.
- Run analysis.
- Prediction overlay.
- Class legend.
- Confidence and model version.
- Review controls: confirm, incorrect, uncertain.
- Display model limitations.

### F. Map
- Incident point and verification state.
- Optional raster/mask overlays.
- Layer source and timestamp.
- No route-safety claims.
- Legend and layer visibility controls.

### G. AI assessment
Show each stage:
- Input validation
- Evidence summary
- Guidance retrieval
- Geospatial analysis
- Resource inventory
- Draft planning
- Validation
- Human review

Display source citations, assumptions, missing information and conflicts. Make agent traces inspectable.

### H. Report review
- Preview structured report.
- Edit draft.
- Approve/reject.
- Export PDF/Markdown.
- Show approver and report version.

## 4. Visual language

- Neutral background with high-contrast text.
- Restrained status colours.
- Red reserved for actual danger/severity indicators supported by evidence.
- Amber for uncertain/needs-review.
- Green for verified/completed, not for general decoration.
- Never use colour alone to communicate state.
- Avoid alarmist copy.

## 5. Responsive behaviour

- Desktop-first for analyst workflow.
- Tablet support for field review.
- Mobile view for basic incident review and media capture.
- Avoid placing dense agent traces on narrow screens without progressive disclosure.

## 6. Accessibility

- Keyboard navigation.
- Text alternatives for visual status.
- Sufficient contrast.
- Focus states.
- Labels for all form controls.
- Do not rely on colour alone.
- Provide textual prediction summaries alongside overlays.
