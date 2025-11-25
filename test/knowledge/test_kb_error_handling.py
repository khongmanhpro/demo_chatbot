#!/usr/bin/env python3
"""
Test script for Knowledge Base Error Handling.
Mocks KnowledgeBase and tests error wrapping and retry logic.
"""

import os
import shutil
import sys
import tempfile
from unittest.mock import MagicMock, patch

sys.path.insert(0, '.')

from src.knowledge.base import KnowledgeBase
from src.utils.exceptions import KnowledgeBaseException, KnowledgeBaseNotFoundError


class MockKB(KnowledgeBase):
    """Mock KB for testing."""
    
    @property
    def kb_type(self) -> str:
        return "mock"
        
    async def _create_kb_instance(self, db_id, config):
        pass
        
    async def _initialize_kb_instance(self, instance):
        pass
        
    async def add_content(self, db_id, items, params=None):
        pass
        
    async def update_content(self, db_id, file_ids, params=None):
        pass
        
    async def aquery(self, query_text, db_id, **kwargs):
        pass
        
    async def delete_file(self, db_id, file_id):
        pass
        
    async def get_file_basic_info(self, db_id, file_id):
        pass
        
    async def get_file_content(self, db_id, file_id):
        pass
        
    async def get_file_info(self, db_id, file_id):
        pass


def test_kb_error_handling():
    """Test KB error handling."""
    print("🧪 Testing Knowledge Base Error Handling...\n")
    
    tests_passed = 0
    tests_failed = 0
    
    # Create temp dir
    work_dir = tempfile.mkdtemp()
    
    try:
        kb = MockKB(work_dir)
        
        # Test 1: create_database raises KnowledgeBaseException if exists
        print("1. Testing create_database duplicate check...")
        try:
            # First create
            kb.create_database(
                "test_db", "description", 
                embed_info={"model": "test"}, 
                llm_info={"model": "test"}
            )
            
            # Second create (should fail)
            try:
                kb.create_database(
                    "test_db", "description", 
                    embed_info={"model": "test"}, 
                    llm_info={"model": "test"}
                )
                print("   ❌ Should have raised KnowledgeBaseException")
                tests_failed += 1
            except KnowledgeBaseException as e:
                assert e.code == "KB_ALREADY_EXISTS"
                print("   ✅ Duplicate database creation handled!")
                tests_passed += 1
                
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            tests_failed += 1
            
        # Test 2: delete_database raises KnowledgeBaseNotFoundError
        print("\n2. Testing delete_database not found...")
        try:
            try:
                kb.delete_database("non_existent_id")
                print("   ❌ Should have raised KnowledgeBaseNotFoundError")
                tests_failed += 1
            except KnowledgeBaseNotFoundError as e:
                assert e.code == "KB_NOT_FOUND"
                print("   ✅ Non-existent database deletion handled!")
                tests_passed += 1
                
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            tests_failed += 1
            
        # Test 3: update_database raises KnowledgeBaseNotFoundError
        print("\n3. Testing update_database not found...")
        try:
            try:
                kb.update_database("non_existent_id", "new_name", "new_desc")
                print("   ❌ Should have raised KnowledgeBaseNotFoundError")
                tests_failed += 1
            except KnowledgeBaseNotFoundError as e:
                assert e.code == "KB_NOT_FOUND"
                print("   ✅ Non-existent database update handled!")
                tests_passed += 1
                
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            tests_failed += 1
            
        # Test 4: _save_metadata retry logic
        print("\n4. Testing _save_metadata retry logic...")
        try:
            # Mock open to raise IOError twice then succeed
            # Note: _save_metadata uses tempfile.NamedTemporaryFile then os.replace
            # We'll mock os.replace to fail
            
            call_count = [0]
            original_replace = os.replace
            
            def side_effect(src, dst):
                call_count[0] += 1
                if call_count[0] < 3:
                    raise OSError("Disk full")
                return original_replace(src, dst)
                
            with patch('os.replace', side_effect=side_effect):
                # We also need to patch time.sleep to speed up test
                with patch('time.sleep'):
                    kb._save_metadata()
            
            assert call_count[0] == 3
            print("   ✅ Metadata save retries on error!")
            tests_passed += 1
                
        except Exception as e:
            print(f"   ❌ Failed: {e}")
            tests_failed += 1
            
    finally:
        shutil.rmtree(work_dir)
    
    # Summary
    print("\n" + "="*60)
    print(f"📊 Test Results:")
    print(f"   ✅ Passed: {tests_passed}")
    print(f"   ❌ Failed: {tests_failed}")
    print(f"   📈 Success Rate: {tests_passed/(tests_passed+tests_failed)*100:.1f}%")
    print("="*60)
    
    if tests_failed == 0:
        print("\n🎉 All tests passed! KB error handling is working!")
        return 0
    else:
        print(f"\n⚠️  {tests_failed} test(s) failed!")
        return 1


if __name__ == "__main__":
    test_kb_error_handling()
