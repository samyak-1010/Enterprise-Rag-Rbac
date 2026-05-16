from src.ingest import ingest_all
from src.retrieval import build_index


if __name__ == "__main__":
    records = ingest_all()
    build_index(records)
    print("Index built.")
