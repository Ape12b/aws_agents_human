# Editable project sheet and material gauging

1. Enter the approved description. Intake extracts sign rows and saves a draft immediately; it does not nest parts or require all production fields.
2. Review the editable sheet. Update short sign names, quantity, dimensions in inches, selected material and optional production details. The originally requested material remains visible. Select materials by readable names, without entering internal SKUs.
3. If a selected material or thickness conflicts with the request, review the highlighted row and explicitly approve the change. Approval is scoped to that item and selection, recorded in the audit trail, and invalidated by a different selection.
4. Save the sheet. Saving invalidates old material calculations. Failed writes retain unsaved edits; stale project versions are rejected.
5. Click **Gauge materials**. Each material offers 48 x 96 and 60 x 120 inch planning stock. The calculation tries the smaller stock first, then the larger size when necessary. It includes 0.25 inch edge margins and 0.125 inch kerf and respects each row's rotation setting. Compatible parts with the same material and selected stock size are nested together.
6. If a row fits neither standard size, its own error identifies the item, dimensions and rotation setting. Other valid rows can still show results. **Research larger stock** is available only for this case; the server independently rechecks the gate before invoking the research subagent.
7. Research returns supplier leads, never approved stock. The public search feed is filtered for material and sheet relevance. Known supplier pages are a fallback for aluminum and polycarbonate; extracted dimensions must match thickness and fit the part. Nova Lite reviews retrieved leads when running on AWS. No project text or customer details are sent to web search. Network failures/no matches produce an explicit message, and supplier availability is not guaranteed.
8. Review the supplier page, then enter confirmed stock width, height and supplier confirmation/source. Saving records those values as a human edit. Gauging validates the custom stock geometrically. Changing material clears the old custom stock confirmation.

Catalog options currently include non-glare acrylic, clear acrylic, aluminum, expanded PVC, aluminum composite, polycarbonate and stainless steel at 1/8 inch. Both standard sheet sizes are planning options for every entry, not claims that a supplier has all variants in stock. Confirm grade and availability before purchasing.

Gauging needs dimensions, quantity and selected material, plus approval of any material conflicts. Sign-box faces and acrylic-letter envelopes require their additional dimensions/counts. Full production approval remains blocked until the other required production fields are resolved. A clarification updates the sheet and invalidates old calculations; it does not silently re-run material gauging.

## Verification

- Backend tests: `docker compose --profile test run --rm --no-deps -v "${PWD}/backend:/build" test`
- Frontend build: `docker build --target builder -t signflow-web-check frontend`
- Live Bedrock regression: from `backend`, run `python -m evals.live_intake_smoke` with AWS credentials. This incurs inference charges and does not save a project.
- Browser test: `frontend/tests/sheet.e2e.cjs` uses Playwright and Edge against an isolated preview, defaulting to `http://localhost:3001`.

Deployment is separate. From `infrastructure`, run `npx cdk deploy SignFlowStack --profile signflow`, then verify a new project on the authenticated site.


## Archive, restore, or delete projects

The dashboard has Active and Archived lists. Archive preserves the project, its production status, calculations and audit history; archived projects are read-only. Restore returns the project to Active at its previous production status. Archive and restore are recorded in the audit history.

Delete is available in either list. Enter the exact project name and select Permanently delete to remove the saved project document, including its sheet, calculations and history. This cannot be undone through the app. Both storage adapters check the project version before deleting; stale requests cannot delete newer work or recreate a deleted project. AWS backup retention is independent of deletion from the application.
