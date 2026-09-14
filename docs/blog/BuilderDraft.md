# Agents for Humans: How I Built SignFlow to Give Estimators Their Time Back

Until recently, I worked as a project manager in charge of architectural signage at S&D Corp. One recurring part of that work was turning project descriptions into a sign schedule and a material estimate.

The information was already there, but getting it into a usable form meant entering quantities, dimensions, and materials into a spreadsheet, checking the values, then entering them again into a cutting optimization tool.

I built SignFlow because that repeated entry takes time away from the work that needs experience: resolving design questions, coordinating production, and deciding what is appropriate for a project.

## Starting with a real workflow

For my demonstration, I recorded the manual process for a brief containing 20 sign types and 211 panels across seven materials. Creating the spreadsheet and working through the material calculations took 20 minutes and 27 seconds.

SignFlow brings those steps into one flow. A user provides the brief, reviews an editable schedule, calculates material requirements, inspects the sheet layouts, and exports the result.

The recorded automated workflow reached CSV export in approximately 39 seconds. That capture includes scripted checks and demonstration pauses. It is an observed demonstration, not a controlled study of professional estimator review time. The recording used a local interface with real Amazon Bedrock inference.

## The workflow

![SignFlow workflow with human review and conditional stock research](Workflow.png)

The intake agent extracts sign types, quantities, dimensions, and requested materials into structured rows. The interface lets the estimator correct those rows before material calculation.

A material substitution is a decision, not a spelling correction. If the selected material conflicts with the brief, SignFlow highlights the conflict and requires approval. Missing information remains visible instead of being silently invented.

After review, the estimator saves the schedule and requests material gauging. The application calculates stock requirements and provides layouts and a CSV export from the saved plan.

## How AWS fits together

SignFlow has a Next.js frontend and a FastAPI backend running on Amazon ECS Fargate. An Application Load Balancer provides the HTTPS entry point, with Amazon Cognito handling authentication. Amazon DynamoDB stores projects, revisions, and audit history.

Strands Agents and Amazon Bedrock Nova Lite handle language interpretation. The primary extraction path calls Bedrock from the API. Amazon Bedrock AgentCore is supported as an optional runtime rather than being required for that path.

The architecture separates three responsibilities: AI structures the description, calculation code builds material plans, and people approve consequential changes.

## Two agents with specific jobs

The intake agent turns the approved description into a typed sign schedule. It does not calculate nesting layouts or approve substitutions.

The stock research agent handles an exception: a panel cannot fit either standard sheet size. Application code retrieves search results and supplier evidence. The agent filters the results for relevance to the requested material.

Those results are supplier leads, not confirmed inventory. The estimator still confirms material, thickness, usable dimensions, and availability. Retrieved text is treated as evidence rather than as instructions for the agent.

The research path is available when standard stock fails and the user requests it. Ordinary fitting items do not need an online search.

## The sheet calculation algorithm

Material gauging uses dimensions, quantities, and material selections from the reviewed schedule. Standard stock options include 4 by 8 foot and 5 by 10 foot sheets. Fit checks consider rotation when permitted and account for usable dimensions.

A genetic algorithm explores different panel orders and rotations. A best fit guillotine placement algorithm turns each candidate into rectangular sheet layouts. The search uses 40 candidates and 60 generations with a fixed seed, and retains strong candidates alongside simple baseline arrangements.

The objective prioritizes fewer sheets, then a larger remaining offcut. Default calculations account for a 0.25 inch edge margin and a 0.125 inch cutting kerf.

This is a heuristic, not a guarantee of the mathematical optimum. The current stock selection also does not jointly optimize combinations of different stock sizes. Improving that is a useful next step.

## Checking the result against OptiCutter

I compared SignFlow with five supplied OptiCutter exports using the same exported batches, stock sizes, and zero cutting allowances. All five sheet counts matched. Utilization also matched under those same inputs because the part area and purchased sheet area were the same.

That does not mean the layouts were identical or that the two tools always produce equivalent results. The exports omitted the aluminum batch and combined some unlike materials. SignFlow's full demonstration with its default allowances and separate materials used 24 sheets, so I do not present the controlled comparison as its default overall result.

The comparison helped me check a specific implementation while keeping the limitations visible.

## What was harder than expected

The extraction contract mattered as much as the model. Requiring the model to fill every field created unnecessary repair work when information was absent. Allowing missing facts to stay missing and resolving exact catalog matches in code improved reliability.

Longer briefs exposed timeouts. For clearly separated sign paragraphs, I added bounded batching, preserved input order, and rejected incomplete extraction rather than silently dropping rows. That improvement was used in the local demonstration and is now included in the temporary reviewer deployment.

The nesting engine also needed simple baselines. One test originally used eight sheets, while a consistent rotated arrangement used seven. Including baseline arrangements helped the search avoid missing an obvious better answer.

## What I want to build next

I want to test SignFlow with more estimators and measure the review effort as well as the processing time. I also want to improve stock selection, material cost comparisons, and the use of reusable offcuts.

A larger next step is supporting three dimensional signage, including dimensional letters, cabinets, and freestanding assemblies. That requires representing assemblies and their components, not simply extending a rectangle packing calculation. Fabrication and structural decisions would still need appropriate human review.

SignFlow is my contribution to Agents for Humans: a practical assistant shaped by work I have done, focused on giving people more time for the decisions that need them.
