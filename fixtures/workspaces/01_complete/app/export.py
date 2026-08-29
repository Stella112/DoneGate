import csv
import io


def export_rows(rows, include_header=False):
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    if include_header:
        writer.writerow(["name", "value"])
    writer.writerows(rows)
    return output.getvalue()
