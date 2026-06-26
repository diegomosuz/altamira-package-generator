"""Pruebas para el cálculo SHA-256 incremental."""

import hashlib

from altamira_gen.packaging.sha256 import calculate_sha256


def test_sha256_matches_hashlib(tmp_path):
    f = tmp_path / "data.bin"
    f.write_bytes(b"hello altamira" * 1000)
    expected = hashlib.sha256(f.read_bytes()).hexdigest()
    assert calculate_sha256(f) == expected


def test_sha256_empty_file(tmp_path):
    f = tmp_path / "empty.bin"
    f.write_bytes(b"")
    expected = hashlib.sha256(b"").hexdigest()
    assert calculate_sha256(f) == expected


def test_sha256_is_hex_string(tmp_path):
    f = tmp_path / "test.txt"
    f.write_text("test content", encoding="utf-8")
    result = calculate_sha256(f)
    assert len(result) == 64
    assert all(c in "0123456789abcdef" for c in result)


def test_sha256_different_files_different_hash(tmp_path):
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("content A", encoding="utf-8")
    f2.write_text("content B", encoding="utf-8")
    assert calculate_sha256(f1) != calculate_sha256(f2)
