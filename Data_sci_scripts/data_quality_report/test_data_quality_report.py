"""Tests for data_quality_report.py.

Run from the repository root:
    python -m pytest Data_sci_scripts/data_quality_report -q
"""
import pandas as pd

from data_quality_report import add_flags, normalise_timestamps


def rows(*records):
    df = pd.DataFrame(records, columns=["record_id", "source_id", "raw", "ph", "turbidity", "temperature"])
    df["source_name"] = "Test"
    df["alkalinity"] = None
    df["measurement_datetime"], df["has_timezone"] = normalise_timestamps(df["raw"])
    return add_flags(df)


def test_same_moment_in_different_formats_is_one_timestamp():
    parsed, has_tz = normalise_timestamps(pd.Series([
        "2024-01-01 00:00:00",
        "2024-01-01T00:00:00Z",
        "2024-01-01T11:00:00+11:00",
    ]))
    assert parsed.nunique() == 1
    assert has_tz.tolist() == [False, True, True]


def test_duplicates_are_found_across_formats():
    df = rows(
        (1, "225103", "2024-01-01 00:00:00", 7.1, 2.0, 15.0),
        (2, "225103", "2024-01-01T00:00:00Z", 7.3, 2.1, 15.2),
        (3, "225103", "2024-01-02 00:00:00", 7.0, 2.0, 15.0),
    )
    assert df["duplicate_timestamp"].tolist() == [True, True, False]


def test_same_time_at_another_station_is_not_a_duplicate():
    df = rows(
        (1, "225103", "2024-01-01 00:00:00", 7.1, 2.0, 15.0),
        (2, "229421", "2024-01-01T00:00:00Z", 7.2, 1.0, 14.0),
    )
    assert not df["duplicate_timestamp"].any()


def test_unreadable_timestamp_is_not_flagged_as_duplicate():
    df = rows(
        (1, "225103", "not a date", 7.1, 2.0, 15.0),
        (2, "225103", "not a date", 7.1, 2.0, 15.0),
    )
    assert df["measurement_datetime"].isna().all()
    assert not df["duplicate_timestamp"].any()
