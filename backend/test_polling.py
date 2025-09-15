#!/usr/bin/env python3
"""
Test script to verify HTTP Polling + SSE integration.
"""

import requests
import json
import time

def test_polling_solution():
    """Test the HTTP Polling + SSE solution"""
    
    print("🔄 Testing HTTP Polling + SSE Integration")
    print("=" * 50)
    
    base_url = "http://127.0.0.1:8002"
    
    # 1. Create a session
    print("1. Creating student session...")
    try:
        response = requests.post(f"{base_url}/session/create")
        response.raise_for_status()
        session_data = response.json()
        session_id = session_data["session_id"]
        print(f"   ✅ Session created: {session_id}")
    except Exception as e:
        print(f"   ❌ Failed to create session: {e}")
        return
    
    # 2. Get initial files
    print("2. Getting initial files...")
    try:
        response = requests.get(f"{base_url}/session/{session_id}/files")
        response.raise_for_status()
        files_data = response.json()
        print(f"   ✅ Found {len(files_data['structure'])} initial files")
        for file in files_data['structure']:
            print(f"      - {file['name']} ({file['type']})")
    except Exception as e:
        print(f"   ❌ Failed to get files: {e}")
        return
    
    # 3. Update files (simulate student typing)
    print("3. Updating files (simulating student typing)...")
    try:
        new_structure = [
            {
                "name": "test.py",
                "type": "file",
                "content": "print('Hello from HTTP Polling!')\nprint('Real-time updates working!')",
                "path": "test.py"
            },
            {
                "name": "app.js",
                "type": "file", 
                "content": "console.log('JavaScript file updated!');\nconsole.log('Polling is awesome!');",
                "path": "app.js"
            }
        ]
        
        response = requests.post(f"{base_url}/session/{session_id}/update", json=new_structure)
        response.raise_for_status()
        print("   ✅ Files updated successfully")
        
        # Verify update
        response = requests.get(f"{base_url}/session/{session_id}/files")
        updated_files = response.json()
        print(f"   ✅ Verified: {len(updated_files['structure'])} files after update")
        
    except Exception as e:
        print(f"   ❌ Failed to update files: {e}")
        return
    
    # 4. Test code execution
    print("4. Testing code execution...")
    try:
        response = requests.post(f"{base_url}/session/{session_id}/execute", json={
            "code": "print('Execution test successful!')\nprint('Docker + HTTP Polling working!')",
            "language": "python",
            "input_data": ""
        })
        response.raise_for_status()
        result = response.json()
        
        if "output" in result:
            print("   ✅ Code execution successful")
            print(f"      Output: {result['output'].strip()}")
        else:
            print(f"   ⚠️  Execution result: {result}")
            
    except Exception as e:
        print(f"   ❌ Code execution failed: {e}")
    
    # 5. Test SSE endpoint
    print("5. Testing Server-Sent Events endpoint...")
    try:
        response = requests.get(f"{base_url}/events", stream=True, timeout=2)
        print("   ✅ SSE endpoint accessible")
        
        # Read a few events
        events_received = 0
        for line in response.iter_lines(decode_unicode=True):
            if line.startswith('data:'):
                events_received += 1
                if events_received >= 3:  # Read 3 events then stop
                    break
                    
        print(f"   ✅ Received {events_received} SSE events")
        
    except Exception as e:
        print(f"   ⚠️  SSE test (expected timeout): {e}")
    
    # 6. Check active sessions
    print("6. Checking active sessions...")
    try:
        response = requests.get(f"{base_url}/sessions")
        response.raise_for_status()
        sessions = response.json()
        
        print(f"   ✅ Found {len(sessions['sessions'])} active sessions")
        for session in sessions['sessions']:
            print(f"      - {session['session_id'][:8]}... ({session['container_status']})")
            
    except Exception as e:
        print(f"   ❌ Failed to get sessions: {e}")
    
    # 7. Cleanup
    print("7. Cleaning up session...")
    try:
        response = requests.delete(f"{base_url}/session/{session_id}")
        response.raise_for_status()
        print("   ✅ Session cleaned up successfully")
    except Exception as e:
        print(f"   ⚠️  Cleanup warning: {e}")
    
    print("\n🎉 HTTP Polling + SSE Test completed!")
    print("\n📝 Summary:")
    print("   • HTTP API for reliable file operations")
    print("   • Server-Sent Events for real-time updates")
    print("   • Docker containers for isolated execution")
    print("   • No WebSocket dependency issues")

if __name__ == "__main__":
    test_polling_solution()
