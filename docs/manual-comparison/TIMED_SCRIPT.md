# SignFlow final demo: timed narration

Total runtime: 1:59.43. Architecture occupies exactly 30 seconds. The video is silent and ready for this voiceover. Aim for a conversational 140–160 words per minute, leaving the natural pauses shown below.

| Time | Picture | Narration |
|---|---|---|
| 0:00–0:10 | Professional SignFlow introduction | “SignFlow helps architectural signage estimators turn approved briefs into editable schedules and material plans, keeping people in control of the decisions that matter.” |
| 0:10–0:25 | Manual montage, source-time counter advancing to 20:27 | “For this twenty-item project, I built a spreadsheet, checked quantities and dimensions, then entered them again in OptiCutter. The timer shows over twenty minutes of manual processing, compressed here into fifteen seconds.” |
| 0:25–0:30 | Same package entered into SignFlow | “Here is the same package: twenty sign types, two hundred eleven panels, seven materials.” |
| 0:30–0:36 | Real Bedrock extraction and visible wait | “The agent extracts quantities, dimensions and materials. This processing wait runs at actual speed.” |
| 0:36–0:43 | Editable schedule and preserved rows | “The result is an editable schedule. Each sign keeps its own dimensions, quantity and requested material.” |
| 0:43–0:49 | Deliberate material conflict, then restore aluminum | “A material substitution is flagged for review. Here, I keep the aluminum specified in the brief.” |
| 0:49–0:55 | Final rows, save and gauge | “The remaining materials stay separate. Save the checked schedule, then calculate stock without entering every row again.” |
| 0:55–1:03 | Material summary and aluminum layout | “SignFlow calculates sheet counts and utilization. Rotation lets the sixty-inch aluminum panels fit four-by-eight stock.” |
| 1:03–1:09 | Larger stock layout and CSV export | “The feature panel uses five-by-ten stock. Export the material plan directly from this saved schedule.” |
| 1:09–1:14.43 | Final result hold | “This automated capture reached export in thirty-nine seconds. Estimator review time will vary.” |
| 1:14.43–1:24.43 | Overall architecture and nesting algorithm | “AWS Fargate hosts SignFlow, and DynamoDB stores projects. Genetic search tests part order and rotation; guillotine placement calculates layouts with margins and kerf.” |
| 1:24.43–1:34.43 | Two Strands agents | “Two Strands agents use Nova Lite: one extracts the schedule, while another filters larger-stock leads when standard sheets fail. People confirm changes.” |
| 1:34.43–1:44.43 | Animated workflow diagram | “The approved brief becomes an editable schedule. Human review comes before gauging, layouts and export. Oversized stock follows a separate research and confirmation path.” |
| 1:44.43–1:59.43 | Replacement slide with three charts | “Five controlled tests matched OptiCutter’s sheet counts. The recorded automated workflow took thirty-nine seconds, compared with about twenty-one minutes manually. The goal is more time for decisions that actually need people.” |

## Recording notes
- The manual counter maps the full 20:26.77 source recording onto the 15-second montage. “Source elapsed” distinguishes it from playback time.
- The 49.43-second app segment is unchanged and unsped. Its 38.995-second submit-to-export measurement includes scripted checks and demonstration pauses, but is not a timed professional estimator review.
- The workflow GIF is an original animated process diagram, not a recording.
- The closing sheet charts compare the five supplied exports on matched batches and stock with zero margins/kerf. They are not the app’s default 24-sheet output.
- The architecture slide shows the AWS deployment design. The app recording uses a local interface with real Bedrock and a large brief fix now deployed to both AWS application environments.
- AgentCore is optional; the active intake path calls Bedrock directly. Supplier retrieval runs in code, and the stock-research Strands agent filters relevance. Neither agent approves substitutions or stock purchases.
- The optimizer uses 40 candidates and 60 generations, fixed seed 42, part-order crossover, order/rotation mutation and two retained elites. It ranks fewer sheets before the largest remaining offcut. It uses best-fit guillotine placement with 0.25-inch margins and 0.125-inch kerf. It is a heuristic, and stock-size combinations are not jointly optimized.
