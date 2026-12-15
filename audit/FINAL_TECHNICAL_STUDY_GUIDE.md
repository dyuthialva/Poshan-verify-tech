# Final Technical Study Guide

## Simple architecture

React calls Flask APIs. Flask services read SQLite through SQLAlchemy. Analytics convert measurement rows into centre profiles. Workflow services create visits and manage cases.

## Data

The synthetic dataset has 30 centres and 1,800 children. Hidden injected labels are separate from operational records.

## Frontend

The app has Overview, Verify, Prioritise, Act & Close and Evaluation views.

## Backend

Blueprints receive HTTP requests and delegate business logic to services.

## WHO calculations

LMS tables are interpolated by age or length/height. The output Z-score is non-diagnostic.

## Audit strategies

Random selects without ranking. Rule-based ranks by quality warnings. Combined takes 15 ranked plus 5 random for the experimental 20-centre budget.

## Confirmation

Confirmation is simulated independent remeasurement with the heuristic 2-of-8 threshold.

## Safety

Urgent care remains independent. No record is used to deny nutrition benefits or diagnose a child.
