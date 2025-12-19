"""
Property-based tests for concurrent operation consistency.

Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
Validates: Requirements 9.4

Tests that concurrent file operations maintain data integrity through atomic writes.
"""

import pytest
import tempfile
import threading
import time
import json
from pathlib import Path
from typing import List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from hypothesis import given, strategies as st, settings, assume

from care.ner.server.infrastructure.storage.jsonl_storage import JSONLStorage
from care.ner.server.infrastructure.storage.filesystem import FileSystemAdapter
from care.ner.server.infrastructure.storage.file_lock import FileLock, file_lock
from care.ner.server.domain.exceptions import ConcurrencyError


# ============================================================
# Hypothesis Strategies
# ============================================================

@st.composite
def valid_metadata(draw):
    """Generate valid metadata dictionary for JSONL header."""
    source = draw(st.text(min_size=1, max_size=30).filter(lambda x: x.strip()))
    version = draw(st.text(min_size=1, max_size=20).filter(lambda x: x.strip()))
    
    return {
        "source": source,
        "version": version,
    }


@st.composite
def valid_annotation_record(draw):
    """Generate a valid annotation record."""
    line = draw(st.integers(min_value=1, max_value=10000))
    text = draw(st.text(min_size=1, max_size=100).filter(lambda x: x.strip()))
    
    return {
        "line": line,
        "text": text,
        "entities": []
    }


@st.composite
def json_data(draw):
    """Generate valid JSON-serializable data for file writes."""
    return draw(st.dictionaries(
        st.text(min_size=1, max_size=20).filter(lambda x: x.strip()),
        st.one_of(
            st.text(max_size=50),
            st.integers(min_value=-1000, max_value=1000),
            st.booleans(),
        ),
        min_size=1,
        max_size=5
    ))


# ============================================================
# Property Tests
# ============================================================

class TestConcurrentOperationConsistencyProperties:
    """
    Property-based tests for concurrent operation consistency.
    
    Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
    Validates: Requirements 9.4
    """
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=1, max_size=10)
    )
    def test_property_37_atomic_write_produces_complete_file(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any atomic write operation, the resulting file should be complete
        and valid - never partially written.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            # Act: Perform atomic write
            storage.write_with_metadata(test_file, metadata, records)
            
            # Assert: File is complete and valid
            read_metadata, read_records = storage.read_with_metadata(test_file)
            
            assert read_metadata == metadata, (
                "Atomic write should produce complete metadata"
            )
            assert len(read_records) == len(records), (
                "Atomic write should produce all records"
            )
            for i, (original, read_back) in enumerate(zip(records, read_records)):
                assert read_back == original, (
                    f"Record {i} should be written completely"
                )
    
    @settings(max_examples=100)
    @given(data=json_data())
    def test_property_37_atomic_json_write_produces_valid_file(
        self,
        data: dict,
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any atomic JSON write operation, the resulting file should be
        valid JSON - never corrupted or partially written.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            fs = FileSystemAdapter(base_path=Path(tmpdir))
            test_file = Path(tmpdir) / "test.json"
            
            # Act: Perform atomic write
            fs.write_json(test_file, data)
            
            # Assert: File is valid JSON
            read_data = fs.read_json(test_file)
            assert read_data == data, (
                "Atomic JSON write should produce valid, complete file"
            )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records_list=st.lists(
            st.lists(valid_annotation_record(), min_size=1, max_size=5),
            min_size=2,
            max_size=5
        )
    )
    def test_property_37_sequential_writes_maintain_integrity(
        self,
        metadata: dict,
        records_list: list[list[dict]],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any sequence of write operations to the same file, each write
        should produce a complete, valid file state.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path("test.jsonl")
            
            for records in records_list:
                # Act: Perform sequential writes
                storage.write_with_metadata(test_file, metadata, records)
                
                # Assert: File is valid after each write
                read_metadata, read_records = storage.read_with_metadata(test_file)
                
                assert read_metadata == metadata, (
                    "Each write should produce valid metadata"
                )
                assert len(read_records) == len(records), (
                    "Each write should produce correct number of records"
                )
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=1, max_size=5)
    )
    def test_property_37_file_lock_prevents_concurrent_access(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any file with an active lock, concurrent non-blocking lock attempts
        should fail, preventing concurrent write conflicts.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create the file first
            storage = JSONLStorage(base_path=Path(tmpdir))
            storage.write_with_metadata(Path("test.jsonl"), metadata, records)
            
            # Acquire lock on the file
            lock1 = FileLock(test_file, timeout=1.0)
            acquired1 = lock1.acquire(blocking=False)
            
            try:
                assert acquired1, "First lock should be acquired"
                
                # Try to acquire second lock (non-blocking)
                lock2 = FileLock(test_file, timeout=1.0)
                acquired2 = lock2.acquire(blocking=False)
                
                # Assert: Second lock should fail
                assert not acquired2, (
                    "Second non-blocking lock should fail when file is already locked"
                )
                
            finally:
                lock1.release()
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=1, max_size=5)
    )
    def test_property_37_lock_release_allows_subsequent_access(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any file lock that is released, subsequent lock attempts should succeed.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create the file first
            storage = JSONLStorage(base_path=Path(tmpdir))
            storage.write_with_metadata(Path("test.jsonl"), metadata, records)
            
            # Acquire and release first lock
            lock1 = FileLock(test_file, timeout=1.0)
            lock1.acquire(blocking=False)
            lock1.release()
            
            # Try to acquire second lock
            lock2 = FileLock(test_file, timeout=1.0)
            acquired2 = lock2.acquire(blocking=False)
            
            try:
                # Assert: Second lock should succeed after first is released
                assert acquired2, (
                    "Lock should be acquirable after previous lock is released"
                )
            finally:
                lock2.release()
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=1, max_size=5)
    )
    def test_property_37_context_manager_lock_releases_on_exit(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any file lock used as context manager, the lock should be released
        when exiting the context, even on exceptions.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create the file first
            storage = JSONLStorage(base_path=Path(tmpdir))
            storage.write_with_metadata(Path("test.jsonl"), metadata, records)
            
            # Use context manager for lock
            with file_lock(test_file, timeout=1.0):
                # Lock is held here
                pass
            
            # After context exit, lock should be released
            lock2 = FileLock(test_file, timeout=1.0)
            acquired2 = lock2.acquire(blocking=False)
            
            try:
                assert acquired2, (
                    "Lock should be released after context manager exit"
                )
            finally:
                lock2.release()
    
    @settings(max_examples=100)
    @given(
        metadata=valid_metadata(),
        records=st.lists(valid_annotation_record(), min_size=1, max_size=5)
    )
    def test_property_37_context_manager_releases_on_exception(
        self,
        metadata: dict,
        records: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any file lock used as context manager, the lock should be released
        even when an exception occurs within the context.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create the file first
            storage = JSONLStorage(base_path=Path(tmpdir))
            storage.write_with_metadata(Path("test.jsonl"), metadata, records)
            
            # Use context manager with exception
            try:
                with file_lock(test_file, timeout=1.0):
                    raise ValueError("Test exception")
            except ValueError:
                pass
            
            # After exception, lock should still be released
            lock2 = FileLock(test_file, timeout=1.0)
            acquired2 = lock2.acquire(blocking=False)
            
            try:
                assert acquired2, (
                    "Lock should be released even after exception in context"
                )
            finally:
                lock2.release()


class TestConcurrentWriteIntegrity:
    """
    Integration tests for concurrent write operations.
    
    Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
    Validates: Requirements 9.4
    """
    
    @settings(max_examples=100, deadline=None)
    @given(
        num_writers=st.integers(min_value=2, max_value=5),
        data_items=st.lists(json_data(), min_size=2, max_size=5)
    )
    def test_property_37_concurrent_writes_with_locking_maintain_integrity(
        self,
        num_writers: int,
        data_items: list[dict],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any number of concurrent writers using file locking, the final
        file state should be valid and complete (one of the written values).
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            test_file = Path(tmpdir) / "test.json"
            fs = FileSystemAdapter(base_path=Path(tmpdir))
            
            # Ensure we have enough data items for writers
            assume(len(data_items) >= num_writers)
            
            results: List[Tuple[int, bool]] = []
            results_lock = threading.Lock()
            
            def write_with_lock(writer_id: int, data: dict) -> None:
                try:
                    with file_lock(test_file, timeout=5.0):
                        fs.write_json(test_file, data)
                        with results_lock:
                            results.append((writer_id, True))
                except Exception:
                    with results_lock:
                        results.append((writer_id, False))
            
            # Run concurrent writers
            with ThreadPoolExecutor(max_workers=num_writers) as executor:
                futures = [
                    executor.submit(write_with_lock, i, data_items[i % len(data_items)])
                    for i in range(num_writers)
                ]
                for future in as_completed(futures):
                    future.result()  # Raise any exceptions
            
            # Assert: All writes should succeed
            assert len(results) == num_writers, (
                f"All {num_writers} writers should complete"
            )
            assert all(success for _, success in results), (
                "All writes should succeed with proper locking"
            )
            
            # Assert: Final file is valid JSON (one of the written values)
            final_data = fs.read_json(test_file)
            assert final_data in data_items[:num_writers], (
                "Final file should contain one of the written values"
            )
    
    @settings(max_examples=100, deadline=None)
    @given(
        metadata=valid_metadata(),
        records_sets=st.lists(
            st.lists(valid_annotation_record(), min_size=1, max_size=3),
            min_size=2,
            max_size=4
        )
    )
    def test_property_37_concurrent_jsonl_writes_with_locking(
        self,
        metadata: dict,
        records_sets: list[list[dict]],
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any concurrent JSONL write operations using file locking,
        the final file should be valid and complete.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            storage = JSONLStorage(base_path=Path(tmpdir))
            test_file = Path(tmpdir) / "test.jsonl"
            
            # Create initial file
            storage.write_with_metadata(Path("test.jsonl"), metadata, [])
            
            results: List[bool] = []
            results_lock = threading.Lock()
            
            def write_with_lock(records: list[dict]) -> None:
                try:
                    with file_lock(test_file, timeout=5.0):
                        storage.write_with_metadata(Path("test.jsonl"), metadata, records)
                        with results_lock:
                            results.append(True)
                except Exception:
                    with results_lock:
                        results.append(False)
            
            # Run concurrent writers
            num_writers = len(records_sets)
            with ThreadPoolExecutor(max_workers=num_writers) as executor:
                futures = [
                    executor.submit(write_with_lock, records)
                    for records in records_sets
                ]
                for future in as_completed(futures):
                    future.result()
            
            # Assert: All writes should succeed
            assert len(results) == num_writers
            assert all(results), "All writes should succeed with proper locking"
            
            # Assert: Final file is valid JSONL
            read_metadata, read_records = storage.read_with_metadata(Path("test.jsonl"))
            assert read_metadata == metadata, "Metadata should be valid"
            
            # Final records should be one of the written sets
            assert read_records in records_sets, (
                "Final records should be one of the written record sets"
            )
    
    @settings(max_examples=100)
    @given(
        text_content=st.text(
            min_size=10, 
            max_size=100,
            # Exclude carriage returns (normalized to newlines) and surrogates (not valid UTF-8)
            alphabet=st.characters(
                blacklist_characters='\r',
                blacklist_categories=('Cs',)  # Exclude surrogate characters
            )
        ).filter(lambda x: x.strip())
    )
    def test_property_37_atomic_text_write_no_partial_content(
        self,
        text_content: str,
    ):
        """
        Feature: ner-backoffice-api, Property 37: Concurrent operation consistency
        
        For any atomic text write operation, the file should never contain
        partial content - it's either the old content or the new content.
        
        Validates: Requirements 9.4
        """
        with tempfile.TemporaryDirectory() as tmpdir:
            fs = FileSystemAdapter(base_path=Path(tmpdir))
            test_file = Path(tmpdir) / "test.txt"
            
            # Write initial content
            initial_content = "Initial content"
            fs.write_text(test_file, initial_content)
            
            # Perform atomic write
            fs.write_text(test_file, text_content)
            
            # Read back
            read_content = fs.read_text(test_file)
            
            # Assert: Content is either initial or new, never partial
            assert read_content == text_content, (
                "Atomic write should produce complete new content"
            )
            assert read_content != initial_content[:len(text_content)], (
                "Content should not be partial mix of old and new"
            )

