import csv
import math
import os


def _filter_csv(filename, is_valid):
    if not os.path.exists(filename):
        return 0

    tmp_file = f"{filename}.tmp"
    kept = 0

    with (
        open(filename, "r", newline="", encoding="utf-8") as src,
        open(tmp_file, "w", newline="", encoding="utf-8") as dst,
    ):
        reader = csv.reader(src)
        writer = csv.writer(dst)

        header = next(reader, None)
        if header is not None:
            writer.writerow(header)

        for row in reader:
            if is_valid(row):
                writer.writerow(row)
                kept += 1

    os.replace(tmp_file, filename)
    return kept


def clean_temp_pressure(
    filename="temp_pressure.csv",
    temp_range=(-50.0, 100.0),
    pressure_range=(500, 1500),
):
    def is_valid(row):
        if len(row) != 3:
            return False
        try:
            ts = int(row[0])
            temp = float(row[1])
            pressure = int(row[2])
        except ValueError:
            return False

        return (
            ts > 0
            and math.isfinite(temp)
            and temp_range[0] <= temp <= temp_range[1]
            and pressure_range[0] <= pressure <= pressure_range[1]
        )

    return _filter_csv(filename, is_valid)


def clean_accel(filename="accel.csv", axis_range=(-1000, 1000)):
    def is_valid(row):
        if len(row) != 4:
            return False
        try:
            ts = int(row[0])
            x, y, z = int(row[1]), int(row[2]), int(row[3])
        except ValueError:
            return False

        low, high = axis_range
        return ts > 0 and low <= x <= high and low <= y <= high and low <= z <= high

    return _filter_csv(filename, is_valid)
