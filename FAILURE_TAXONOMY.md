# Failure Taxonomy

No task failures have been recorded because no dev-set run has been executed.

## Categories (from ple_agent/failure_taxonomy.py)

wrong_task_interpretation, missed_source_document, incorrect_revision_selection, missing_engineering_input, incorrect_assumption, mathematical_error, unit_conversion_error, incorrect_standard, tool_failure, cad_bim_failure, missing_deliverable, formatting_failure, safety_violation, incomplete_verification, time_management_failure.

## Status

All categories: 0 records.

## Next step

After the first dev run, classify every failed or low-scoring task into one of the 15 categories using `FailureTaxonomy.classify`. Report the top categories by count in this file and in `BENCHMARK_RESULTS.md`.