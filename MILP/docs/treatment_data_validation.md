# Plant-Specific Treatment Sequence Validation

## Purpose

This work supports Task 3 in the Optimisation stream by
providing representative treatment sequence fixtures and
automated checks for treatment input data.

## Test Fixtures

Two synthetic treatment plants are provided:

| Plant | Treatment sequence | Maximum removal fractions |
| --- | --- | --- |
| test_plant_1 | Sedimentation, filtration | 0.5, 0.6 |
| test_plant_2 | Filtration | 0.7 |

All coefficients and costs are illustrative assumptions.
They are not verified measurements from actual treatment plants.

## Validation Checks

- Unique plant identifiers
- Non-empty and unique process identifiers per plant
- Expected plant-specific process ordering
- Treatment data completeness
- Removal fractions between 0 and 1
- Non-negative treatment costs
- Explicit synthetic data identification

## Test Results

All eight automated tests passed successfully.

Seven tests validate the synthetic treatment fixtures.
An additional automated negative test confirms that
an invalid removal fraction of 1.5 is rejected.

Manual negative testing was also performed successfully.
The original fixture values were restored after testing.
## Running the Tests

From the repository root:

```bash
python3 -m unittest discover -s MILP/tests -p "test_treatment_sequence_data.py" -v
```

## Limitations and Next Steps

- Confirm actual plant-specific treatment sequences with
  the Data Engineering stream.
- Obtain sourced removal coefficients and identify estimates.
- Extend testing to include additional invalid data cases.
- Coordinate with existing loader validation work.
- Validate integration with the MILP pipeline.

The current tests validate standalone synthetic fixtures,
not actual treatment plant data or the complete MILP model.
