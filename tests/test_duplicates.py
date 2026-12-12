import sys
from pathlib import Path

from lynk import cli
from lynk.catalog import DocumentCatalog
from lynk.ingestion import DocumentIngestor


def run_ingest(monkeypatch, capsys, source: Path, data_directory: Path) -> str:
    monkeypatch.setattr(sys, "argv", ["lynk", "ingest", str(source), "--data-dir", str(data_directory)])
    cli.main()
    return capsys.readouterr().out


def test_fingerprint_matches_ingested_hash(tmp_path: Path) -> None:
    source = tmp_path / "note.md"
    source.write_text("least privilege", encoding="utf-8")

    document = DocumentIngestor(tmp_path / "data").ingest(source)

    assert DocumentIngestor.fingerprint(source) == document.content_hash


def test_catalog_finds_document_by_hash(tmp_path: Path) -> None:
    source = tmp_path / "note.md"
    source.write_text("least privilege", encoding="utf-8")
    data_directory = tmp_path / "data"
    document = DocumentIngestor(data_directory).ingest(source)
    catalog = DocumentCatalog(data_directory / "lynk.sqlite3")

    assert catalog.find_by_hash(document.content_hash) is None
    catalog.add(document)

    found = catalog.find_by_hash(document.content_hash)
    assert found is not None
    assert found["id"] == document.document_id


def test_cli_refuses_duplicate_and_copies_nothing(monkeypatch, capsys, tmp_path: Path) -> None:
    source = tmp_path / "note.md"
    source.write_text("least privilege", encoding="utf-8")
    data_directory = tmp_path / "data"

    first = run_ingest(monkeypatch, capsys, source, data_directory)
    second = run_ingest(monkeypatch, capsys, source, data_directory)

    assert first.startswith("Ingested note.md")
    assert second.startswith("Already ingested")
    assert "Nothing was copied" in second
    assert len(DocumentCatalog(data_directory / "lynk.sqlite3").list_documents()) == 1
    assert len(list((data_directory / "raw").iterdir())) == 1


def test_same_content_under_another_name_is_a_duplicate(monkeypatch, capsys, tmp_path: Path) -> None:
    original = tmp_path / "note.md"
    original.write_text("least privilege", encoding="utf-8")
    renamed = tmp_path / "renamed-copy.md"
    renamed.write_text("least privilege", encoding="utf-8")
    data_directory = tmp_path / "data"

    run_ingest(monkeypatch, capsys, original, data_directory)
    output = run_ingest(monkeypatch, capsys, renamed, data_directory)

    assert output.startswith("Already ingested: renamed-copy.md has the same content as note.md")
    assert len(DocumentCatalog(data_directory / "lynk.sqlite3").list_documents()) == 1


def test_different_content_is_still_ingested(monkeypatch, capsys, tmp_path: Path) -> None:
    first = tmp_path / "a.md"
    first.write_text("least privilege", encoding="utf-8")
    second = tmp_path / "b.md"
    second.write_text("defense in depth", encoding="utf-8")
    data_directory = tmp_path / "data"

    run_ingest(monkeypatch, capsys, first, data_directory)
    output = run_ingest(monkeypatch, capsys, second, data_directory)

    assert output.startswith("Ingested b.md")
    assert len(DocumentCatalog(data_directory / "lynk.sqlite3").list_documents()) == 2
