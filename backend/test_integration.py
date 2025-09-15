#!/usr/bin/env python3
"""
Test script to verify Docker + WebSocket integration is working properly.
"""

import asyncio
import websockets
import json
import requests
import time

async def test_student_session():
    """Test creating a student session and WebSocket connection"""
    
    print("🧪 Testing Docker + WebSocket Integration")
    print("=" * 50)
    
    # 1. Create a session
    print("1. Creating student session...")
    try:
        response = requests.post("http://127.0.0.1:8001/session/create")
        response.raise_for_status()
        session_data = response.json()
        session_id = session_data["session_id"]
        print(f"   ✅ Session created: {session_id}")
    except Exception as e:
        print(f"   ❌ Failed to create session: {e}")
        return
    
    # 2. Connect to student WebSocket
    print("2. Connecting to student WebSocket...")
    try:
        async with websockets.connect(f"ws://127.0.0.1:8001/ws/student/{session_id}") as ws:
            print("   ✅ Student WebSocket connected")
            
            # Wait for initial structure
            initial_msg = await asyncio.wait_for(ws.recv(), timeout=5.0)
            data = json.loads(initial_msg)
            
            if data.get("type") == "initial_structure":
                print("   ✅ Received initial structure")
                print(f"      Files: {len(data.get('structure', []))} items")
                for item in data.get('structure', []):
                    print(f"      - {item['name']} ({item['type']})")
            
            # 3. Send a code update
            print("3. Sending code update...")
            update_msg = {
                "type": "update",
                "structure": [
                    {
                        "name": "test.py",
                        "type": "file",
                        "content": "print('Hello from test!')",
                        "path": "test.py"
                    }
                ],
                "timestamp": "2025-01-01T00:00:00Z"
            }
            
            await ws.send(json.dumps(update_msg))
            print("   ✅ Code update sent")
            
    except asyncio.TimeoutError:
        print("   ⚠️  Timeout waiting for initial structure")
    except Exception as e:
        print(f"   ❌ WebSocket error: {e}")
    
    # 4. Test code execution
    print("4. Testing code execution...")
    try:
        exec_response = requests.post(f"http://127.0.0.1:8001/session/{session_id}/execute", json={
            "code": "print('Hello from Docker container!')",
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
    
    # 5. Check active sessions
    print("5. Checking active sessions...")
    try:
        sessions_response = requests.get("http://127.0.0.1:8001/sessions")
        sessions_response.raise_for_status()
        sessions = sessions_response.json()
        
        print(f"   ✅ Found {len(sessions['sessions'])} active sessions")
        for session in sessions['sessions']:
            print(f"      - {session['session_id'][:8]}... ({session['container_status']})")
            
    except Exception as e:
        print(f"   ❌ Failed to get sessions: {e}")
    
    # 6. Cleanup
    print("6. Cleaning up session...")
    try:
        cleanup_response = requests.delete(f"http://127.0.0.1:8001/session/{session_id}")
        cleanup_response.raise_for_status()
        print("   ✅ Session cleaned up successfully")
    except Exception as e:
        print(f"   ⚠️  Cleanup warning: {e}")
    
    print("\n🎉 Test completed!")

if __name__ == "__main__":
    asyncio.run(test_student_session())
