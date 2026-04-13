"""
Demonstrates: File upload patterns in REST API testing.

Topics covered:
- multipart/form-data uploads (single file, multiple files)
- Binary file uploads (Content-Type: application/octet-stream)
- Uploading file-like objects (BytesIO — no disk I/O needed)
- Sending files alongside JSON metadata
- Asserting on uploaded file content
- Streaming large file uploads
- Common pitfalls: forgetting to close files, wrong Content-Type

Expected behavior:
- Uses httpbin.org /post endpoint which echoes uploaded data
- All examples runnable standalone (no external file required)
"""

import io
import json
import os
import tempfile
import pytest
import requests
from pathlib import Path

BASE_URL = "https://httpbin.org"


# ─── Helpers ─────────────────────────────────────────────────────────────────

def make_temp_file(content: bytes, suffix: str = ".txt") -> Path:
    """Create a temporary file with given content. Returns Path."""
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(content)
    tmp.close()
    return Path(tmp.name)


# ─── 1. Single File Upload (multipart/form-data) ──────────────────────────────

def test_upload_single_file():
    """
    Upload a single text file as multipart/form-data.

    requests handles multipart encoding automatically when you pass files=.
    The tuple format: (filename, file_object, content_type)
    """
    file_content = b"Hello from test file\nLine 2\nLine 3\n"

    # Use BytesIO — avoids writing to disk at all
    file_obj = io.BytesIO(file_content)

    response = requests.post(
        f"{BASE_URL}/post",
        files={
            # key = form field name, value = (filename, file_obj, content_type)
            "upload": ("report.txt", file_obj, "text/plain")
        }
    )

    assert response.status_code == 200
    body = response.json()

    # httpbin echoes files in the "files" key
    assert "upload" in body["files"]
    assert body["files"]["upload"] == file_content.decode()

    # Content-Type header should be multipart/form-data (set by requests automatically)
    assert "multipart/form-data" in body["headers"]["Content-Type"]


def test_upload_file_from_disk():
    """
    Upload a real file from the filesystem.

    Always open files in binary mode ('rb') for uploads.
    Use context manager to ensure the file is closed.
    """
    tmp_path = make_temp_file(b"disk file content", suffix=".csv")

    try:
        with open(tmp_path, "rb") as f:
            response = requests.post(
                f"{BASE_URL}/post",
                files={"file": (tmp_path.name, f, "text/csv")}
            )

        assert response.status_code == 200
        body = response.json()
        assert "file" in body["files"]
        assert body["files"]["file"] == "disk file content"
    finally:
        tmp_path.unlink()  # Clean up temp file


# ─── 2. Multiple Files Upload ────────────────────────────────────────────────

def test_upload_multiple_files():
    """
    Upload multiple files in a single request.

    Use a list of tuples when multiple files share the same field name,
    or a dict when each file has a different field name.
    """
    file1 = io.BytesIO(b"Content of file 1")
    file2 = io.BytesIO(b"Content of file 2")
    file3 = io.BytesIO(b"Content of file 3")

    # Different field names
    response = requests.post(
        f"{BASE_URL}/post",
        files={
            "document": ("doc.txt", file1, "text/plain"),
            "image": ("photo.jpg", file2, "image/jpeg"),
            "spreadsheet": ("data.csv", file3, "text/csv"),
        }
    )

    assert response.status_code == 200
    body = response.json()

    # All three files should appear in the response
    assert "document" in body["files"]
    assert "image" in body["files"]
    assert "spreadsheet" in body["files"]


def test_upload_multiple_files_same_field():
    """
    Upload multiple files under the same form field name.

    Use a list of tuples (not dict) to allow duplicate keys.
    """
    files = [
        ("attachments", ("file1.txt", io.BytesIO(b"first"), "text/plain")),
        ("attachments", ("file2.txt", io.BytesIO(b"second"), "text/plain")),
        ("attachments", ("file3.txt", io.BytesIO(b"third"), "text/plain")),
    ]

    response = requests.post(f"{BASE_URL}/post", files=files)

    assert response.status_code == 200
    # httpbin will have all three under "files" or "form" depending on encoding


# ─── 3. File + Form Fields Together ──────────────────────────────────────────

def test_upload_file_with_form_fields():
    """
    Upload a file alongside non-file form fields.

    Mix files= and data= — requests encodes both in the same multipart body.
    This is the most common real-world pattern (e.g., upload avatar + username).
    """
    file_content = b"user avatar binary data"
    avatar = io.BytesIO(file_content)

    # Form fields go in data=, file in files=
    response = requests.post(
        f"{BASE_URL}/post",
        data={
            "user_id": "123",
            "description": "Profile picture",
            "public": "true",
        },
        files={
            "avatar": ("avatar.png", avatar, "image/png")
        }
    )

    assert response.status_code == 200
    body = response.json()

    # Form fields appear in "form", file in "files"
    assert body["form"]["user_id"] == "123"
    assert body["form"]["description"] == "Profile picture"
    assert "avatar" in body["files"]


def test_upload_file_with_json_metadata():
    """
    Upload a file with JSON metadata.

    Some APIs accept JSON metadata as a separate multipart part.
    Send JSON as a text part alongside the binary file.
    """
    metadata = {
        "name": "quarterly-report",
        "tags": ["finance", "Q1"],
        "visibility": "private"
    }

    file_content = b"%PDF-1.4 fake pdf content"
    pdf_file = io.BytesIO(file_content)

    response = requests.post(
        f"{BASE_URL}/post",
        files={
            # File part — binary
            "file": ("report.pdf", pdf_file, "application/pdf"),
            # JSON part — send as text/plain or application/json
            "metadata": ("metadata.json", io.BytesIO(json.dumps(metadata).encode()), "application/json"),
        }
    )

    assert response.status_code == 200
    body = response.json()
    assert "file" in body["files"]
    assert "metadata" in body["files"]

    # Parse the echoed metadata back to verify it
    echoed_metadata = json.loads(body["files"]["metadata"])
    assert echoed_metadata["name"] == "quarterly-report"
    assert "finance" in echoed_metadata["tags"]


# ─── 4. Binary File Upload (Content-Type: application/octet-stream) ──────────

def test_binary_upload_raw_body():
    """
    Upload binary data as raw request body (not multipart).

    Used when the API expects the binary content directly in the body,
    not wrapped in multipart form data. Set Content-Type manually.

    Example: PUT /storage/files/{filename} — REST-style binary upload.
    """
    binary_content = bytes(range(256))  # All byte values 0–255

    response = requests.post(
        f"{BASE_URL}/post",
        data=binary_content,
        headers={"Content-Type": "application/octet-stream"}
    )

    assert response.status_code == 200
    # httpbin echoes raw body in "data" field as base64 for binary
    body = response.json()
    # data field will contain the raw body representation
    assert body is not None


# ─── 5. Simulating Image Upload ───────────────────────────────────────────────

def test_upload_fake_image():
    """
    Upload a minimal valid PNG (1×1 pixel) as a binary file.

    In real tests: use actual test images from a fixtures directory.
    Here we use the smallest valid PNG binary to avoid external dependencies.
    """
    # Minimal valid 1×1 white PNG (67 bytes) — a real PNG header
    minimal_png = bytes([
        0x89, 0x50, 0x4E, 0x47, 0x0D, 0x0A, 0x1A, 0x0A,  # PNG signature
        0x00, 0x00, 0x00, 0x0D, 0x49, 0x48, 0x44, 0x52,  # IHDR chunk
        0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01,  # width=1, height=1
        0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53,  # 8-bit RGB
        0xDE, 0x00, 0x00, 0x00, 0x0C, 0x49, 0x44, 0x41,  # IDAT chunk
        0x54, 0x08, 0xD7, 0x63, 0xF8, 0xCF, 0xC0, 0x00,  # compressed pixel data
        0x00, 0x00, 0x02, 0x00, 0x01, 0xE2, 0x21, 0xBC,
        0x33, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4E,  # IEND chunk
        0x44, 0xAE, 0x42, 0x60, 0x82
    ])

    response = requests.post(
        f"{BASE_URL}/post",
        files={"image": ("test.png", io.BytesIO(minimal_png), "image/png")}
    )

    assert response.status_code == 200
    # For binary files, httpbin stores in "files" field
    assert "image" in response.json()["files"]


# ─── 6. Upload with Progress Tracking ────────────────────────────────────────

class ProgressTracker:
    """
    Wraps a file object to track upload progress.

    In production: use tqdm or a progress callback.
    Here: demonstrates the pattern for large file uploads.
    """

    def __init__(self, file_obj: io.IOBase, total_size: int, callback=None):
        self._file = file_obj
        self._total = total_size
        self._uploaded = 0
        self._callback = callback or (lambda pct: None)

    def read(self, size: int = -1) -> bytes:
        chunk = self._file.read(size)
        self._uploaded += len(chunk)
        if self._total > 0:
            pct = (self._uploaded / self._total) * 100
            self._callback(pct)
        return chunk

    def seek(self, *args):
        return self._file.seek(*args)


def test_upload_with_progress_tracking():
    """Demonstrate progress-tracked upload using a wrapper."""
    large_content = b"x" * 10_000  # 10KB of data
    progress_readings = []

    tracker = ProgressTracker(
        io.BytesIO(large_content),
        total_size=len(large_content),
        callback=lambda pct: progress_readings.append(pct),
    )

    response = requests.post(
        f"{BASE_URL}/post",
        files={"file": ("large.bin", tracker, "application/octet-stream")}
    )

    assert response.status_code == 200
    # Progress was tracked
    assert len(progress_readings) > 0
    # Final reading should be ~100%
    assert progress_readings[-1] > 90


# ─── 7. Streaming Upload (generator-based) ───────────────────────────────────

def file_chunk_generator(content: bytes, chunk_size: int = 1024):
    """
    Generator that yields file content in chunks.

    Use for very large files — avoids loading entire file into memory.
    Pass to data= parameter (not files=) for streaming.
    """
    offset = 0
    while offset < len(content):
        yield content[offset:offset + chunk_size]
        offset += chunk_size


def test_streaming_upload():
    """
    Stream a file to the server in chunks.

    For files > 100MB: use streaming to avoid memory exhaustion.
    Note: httpbin may not handle chunked Transfer-Encoding perfectly,
    so we use a regular post with a generator for demo.
    """
    large_content = b"chunk_data\n" * 500  # ~5.5KB

    response = requests.post(
        f"{BASE_URL}/post",
        data=file_chunk_generator(large_content, chunk_size=512),
        headers={"Content-Type": "application/octet-stream"}
    )

    assert response.status_code == 200


# ─── 8. Upload Validation Tests ──────────────────────────────────────────────

class TestUploadValidation:
    """
    Tests for upload validation scenarios.

    In real APIs: test file size limits, allowed types, content validation.
    These examples show the assertion pattern against httpbin's echoed data.
    """

    def test_file_size_is_within_limit(self):
        """Verify the uploaded file doesn't exceed size limit."""
        MAX_SIZE_BYTES = 10 * 1024 * 1024  # 10MB limit (hypothetical)

        file_content = b"A" * 1000  # 1KB — well within limit
        assert len(file_content) <= MAX_SIZE_BYTES

        response = requests.post(
            f"{BASE_URL}/post",
            files={"file": ("small.txt", io.BytesIO(file_content), "text/plain")}
        )
        assert response.status_code == 200

    def test_content_type_is_set_correctly(self):
        """Verify Content-Type is multipart/form-data for file uploads."""
        response = requests.post(
            f"{BASE_URL}/post",
            files={"file": ("test.txt", io.BytesIO(b"content"), "text/plain")}
        )

        content_type = response.json()["headers"]["Content-Type"]
        assert "multipart/form-data" in content_type
        assert "boundary=" in content_type  # Boundary is required for multipart


# ─── 9. Common Pitfalls ───────────────────────────────────────────────────────

def test_wrong_content_type_pitfall():
    """
    PITFALL: Sending JSON header with files= causes Content-Type conflict.

    Setting Content-Type: application/json manually while using files=
    overrides the multipart boundary — the server can't parse the request.

    Lesson: Never set Content-Type manually when using files=.
    """
    file_obj = io.BytesIO(b"some content")

    # WRONG: manually setting Content-Type breaks multipart encoding
    # Don't do this — shown for educational purposes
    response_wrong = requests.post(
        f"{BASE_URL}/post",
        files={"file": ("test.txt", file_obj, "text/plain")},
        # headers={"Content-Type": "application/json"}  # ← would break multipart!
    )
    assert response_wrong.status_code == 200  # Correct because we left it out


def test_empty_file_upload():
    """
    Test uploading an empty file — some APIs reject this.
    """
    empty_file = io.BytesIO(b"")

    response = requests.post(
        f"{BASE_URL}/post",
        files={"file": ("empty.txt", empty_file, "text/plain")}
    )

    # httpbin accepts empty files; real APIs might return 400
    assert response.status_code == 200
    body = response.json()
    # Empty file results in empty string in files dict
    assert body["files"].get("file", "") == ""


# ─── Standalone run ───────────────────────────────────────────────────────────

if __name__ == "__main__":
    print("=== File Upload Demo ===")

    # In-memory file upload
    print("\n1. Single file upload (BytesIO):")
    content = b"Hello from test file\n"
    r = requests.post(
        f"{BASE_URL}/post",
        files={"upload": ("test.txt", io.BytesIO(content), "text/plain")}
    )
    body = r.json()
    print(f"   Status: {r.status_code}")
    print(f"   Uploaded: {body['files'].get('upload', 'NOT FOUND')!r}")

    # File + metadata
    print("\n2. File with form metadata:")
    r = requests.post(
        f"{BASE_URL}/post",
        data={"user_id": "42", "description": "Test upload"},
        files={"doc": ("doc.pdf", io.BytesIO(b"%PDF fake"), "application/pdf")}
    )
    body = r.json()
    print(f"   Form data: {body['form']}")
    print(f"   File uploaded: {'doc' in body['files']}")

    print("\n=== Done ===")
