# Reproduce the safety boundary

The point of SignFlow is not that the model writes a production plan. It is that a draft can be inspected and corrected before deterministic calculation, and no agent can authorize a release.

## Review sequence (fictional labels only)

1. Start the local rule-based Compose demo from [the README](../README.md). No AWS account is needed.
2. Enter a synthetic brief for 20 rectangular 30 × 40 inch aluminum blanks. Inspect quantities and dimensions in the editable sheet. If material thickness or a production detail remains unspecified, stop and resolve it rather than relying on the inferred answer.
3. Choose a conflicting material temporarily. Check the warning and approval gate. Restore the requested material or record an explicit human approval. A new selection invalidates the old material approval.
4. Save, gauge, and inspect the layout. After changing a dimension, save again and verify that the old calculation is invalidated rather than shown as a current result.
5. Review the work order, confirm remaining fields with a human, and never authorize a real production release from this synthetic test.

Use the [editable sheet notes](EDITABLE_SHEET.md) for details, the [state machine](../backend/app/domain/state_machine.py) for permitted transitions, and the [historical verification record](VERIFICATION.md) for evidence. The archived record measured specific runs, not a general estimate of extraction accuracy, material savings, or current infrastructure uptime. A model can be fast and still wrong.

## New regression contract

The new backend test checks all eight lifecycle states × eight targets × four actor classes against an explicit matrix. It allows only the specified transitions, including human approval and release. Run in the configured test environment with the documented backend test command, not against a live customer project. This is deliberately separate from live Bedrock tests or deployment.
