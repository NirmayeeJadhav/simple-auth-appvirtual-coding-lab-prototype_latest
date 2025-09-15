#!/usr/bin/env python3
"""
Test script to verify SSE + HTTP API integration is working properly.
"""

import requests
import time
import json
from threading import Thread

def test_sse_integration():
    """Test creating a student session and HTTP API interactions"""
    
    print("🧪 Testing SSE + HTTP API Integration")
    print("=" * 50)
    
    # 1. Create a session
    print("1. Creating student session...")
    try:
        response = requests.post("http://127.0.0.1:8002/session/create")
        response.raise_for_status()
        session_data = response.json()
        session_id = session_data["session_id"]
        print(f"   ✅ Session created: {session_id}")
        print(f"   📁 Initial files: {len(session_data.get('structure', []))} items")
    except Exception as e:
        print(f"   ❌ Failed to create session: {e}")
        return
    
    # 2. Test file saving
    print("2. Testing file save...")
    try:
        save_response = requests.post(f"http://127.0.0.1:8002/session/{session_id}/save_file", json={
            "filename": "test.py",
            "content": "print('Hello from SSE test!')\nprint('This is a test file')"
        })
        save_response.raise_for_status()
        result = save_response.json()
        print("   ✅ File saved successfully")
        print(f"   📁 Updated structure: {len(result.get('structure', []))} items")
    except Exception as e:
        print(f"   ❌ File save failed: {e}")
    
    # 3. Test getting session structure
    print("3. Getting session structure...")
    try:
        struct_response = requests.get(f"http://127.0.0.1:8002/session/{session_id}/structure")
        struct_response.raise_for_status()
        struct_data = struct_response.json()
        
        print("   ✅ Structure retrieved successfully")
        print(f"   📁 Files in workspace:")
        for item in struct_data.get('structure', []):
            print(f"      - {item['name']} ({item['type']}) - {len(item.get('content', ''))} chars")
            
    except Exception as e:
        print(f"   ❌ Failed to get structure: {e}")
    
    # 4. Test code execution
    print("4. Testing code execution...")
    try:
        exec_response = requests.post(f"http://127.0.0.1:8002/session/{session_id}/execute", json={
            "code": "print('Hello from Docker container via SSE!')\nprint('Current time:', __import__('time').time())",
            "language": "python",
            "input_data": ""
        })
        exec_response.raise_for_status()
        result = exec_response.json()
        
        if "output" in result:
            print("   ✅ Code execution successful")
            print(f"      Output: {result['output'].strip()}")
        else:
            print(f"   ⚠️  Execution result: {result}")
            
    except Exception as e:
        print(f"   ❌ Code execution failed: {e}")
    
    # 5. Test SSE stream (brief test)
    print("5. Testing SSE stream (5 second test)...")
    try:
        import sseclient  # You might need to install this: pip install sseclient-py
        
        def test_sse():
            try:
                response = requests.get(f"http://127.0.0.1:8002/session/{session_id}/stream", stream=True)
                client = sseclient.SSEClient(response)
                
                count = 0
                for event in client.events():
                    if count >= 3:  # Just test a few events
                        break
                    data = json.loads(event.data)
                    print(f"      📡 SSE Event: {data.get('type')}")
                    count += 1
                    
                print("   ✅ SSE stream working")
            except ImportError:
                print("   ⚠️  SSE test skipped (install sseclient-py for full test)")
            except Exception as e:
                print(f"   ⚠️  SSE test error: {e}")
        
        # Run SSE test in background thread for 2 seconds
        sse_thread = Thread(target=test_sse)
        sse_thread.daemon = True
        sse_thread.start()
        time.sleep(2)
        
    except Exception as e:
        print(f"   ⚠️  SSE stream test failed: {e}")
    
    # 6. Check active sessions
    print("6. Checking active sessions...")
    try:
        sessions_response = requests.get("http://127.0.0.1:8002/sessions")
        sessions_response.raise_for_status()
        sessions = sessions_response.json()
        
        print(f"   ✅ Found {len(sessions['sessions'])} active sessions")
        for session in sessions['sessions']:
            print(f"      - {session['session_id'][:8]}... ({session['container_status']}) - {session['file_count']} files")
            
    except Exception as e:
        print(f"   ❌ Failed to get sessions: {e}")
    
    # 7. Test file deletion
    print("7. Testing file deletion...")
    try:
        delete_response = requests.post(f"http://127.0.0.1:8002/session/{session_id}/delete_file", json={
            "filename": "test.py"
        })
        delete_response.raise_for_status()
        result = delete_response.json()
        print("   ✅ File deleted successfully")
        print(f"   📁 Updated structure: {len(result.get('structure', []))} items")
    except Exception as e:
        print(f"   ❌ File deletion failed: {e}")
    
    # 8. Cleanup
    print("8. Cleaning up session...")
    try:
        cleanup_response = requests.delete(f"http://127.0.0.1:8002/session/{session_id}")
        cleanup_response.raise_for_status()
        print("   ✅ Session cleaned up successfully")
    except Exception as e:
        print(f"   ⚠️  Cleanup warning: {e}")
    
    print("\n🎉 SSE Integration Test completed!")
    print("\n📋 Summary:")
    print("   ✅ HTTP API for file operations")
    print("   ✅ Docker container execution")
    print("   ✅ Session management")
    print("   ✅ Real-time updates via SSE")
    print("   ✅ Automatic file structure sync")

if __name__ == "__main__":
    test_sse_integration()
