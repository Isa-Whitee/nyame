"""
Layer 1: ingest.
Finds and reads every file in a case folder.
"""
import os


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


if __name__ == "__main__":
    ingest("data/raw/case_MOCK-017_messy")
