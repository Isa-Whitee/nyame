import os
import csv


def ingest(case_folder):
    for folder, subfolders, files in os.walk(case_folder):
        for file in files:
            file_path = os.path.join(folder, file)
            name = file.lower()

            if name.endswith((".txt", ".csv")):
                with open(file_path, "r") as f:
                    content = f.read()
                if content.strip() == "":
                    print(f"WARNING: {file_path} is empty")
                    continue
                print(f"Contents of {file_path}:")
                print(content)
                print("\n")

            elif name.endswith((".jpg", ".jpeg", ".png")):
                print(f"Image file found: {file_path}")


def read_records(file_path):
    with open(file_path, "r") as f:
        reader = csv.DictReader(f)
        records = []
        for row in reader:
            records.append(row)
    return records


# ingest("data/raw/case_MOCK-017_messy")
# ingest("data/raw/case_MOCK-017")

records = read_records("data/raw/case_MOCK-017/sightings.csv")
for record in records:
    print(record["datetime"], "|", record["location"], "|", record["clothing"])
