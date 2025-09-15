from fastapi import FastAPI, WebSocket, Body, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import docker
import json
import uuid
import os
import asyncio
import threading
import time
from pathlib import Path
from typing import Dict, Set, Optional
import tempfile

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Docker client
docker_client = docker.from_env()

# In-memory storage for student sessions and connections
student_sessions: Dict[str, dict] = {}
session_updates: Dict[str, dict] = {}  # Store latest updates per session
client_sessions: Dict[str, str] = {}  # Track client to session mapping to prevent duplicates

# Base directory for student workspaces
WORKSPACE_BASE = "/tmp/virtual_labs_workspaces"
os.makedirs(WORKSPACE_BASE, exist_ok=True)

class StudentSession:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.workspace_path = Path(WORKSPACE_BASE) / session_id
        self.container = None
        self.last_update = time.time()
        
        # Create workspace directory
        self.workspace_path.mkdir(exist_ok=True)
        
        # Create initial files
        self.create_initial_files()
        
    def create_initial_files(self):
        """Create some initial files for the student workspace"""
        (self.workspace_path / "main.py").write_text("# Welcome to your coding environment!\nprint('Hello, World!')\n")
        (self.workspace_path / "index.html").write_text("<!DOCTYPE html>\n<html>\n<head>\n    <title>My Page</title>\n</head>\n<body>\n    <h1>Hello, World!</h1>\n</body>\n</html>\n")
        (self.workspace_path / "style.css").write_text("body {\n    font-family: Arial, sans-serif;\n    margin: 20px;\n}\n")
        (self.workspace_path / "script.js").write_text("// JavaScript code\nconsole.log('Hello, World!');\n")
        
    def start_container(self):
        """Start a Docker container for this student session"""
        try:
            print(f"Starting container for session {self.session_id}")
            self.container = docker_client.containers.run(
                "virtual-labs-student:latest",
                command="tail -f /dev/null",
                detach=True,
                name=f"student_{self.session_id}",
                volumes={
                    str(self.workspace_path): {
                        'bind': '/workspace',
                        'mode': 'rw'
                    }
                },
                working_dir="/workspace",
                mem_limit="256m",
                network_mode="none",
                remove=True,
            )
            print(f"Container started successfully: {self.container.name}")
        except Exception as e:
            print(f"Error starting container for session {self.session_id}: {e}")
            print(f"Error type: {type(e).__name__}")
            import traceback
            traceback.print_exc()
            
    def execute_code(self, code: str, language: str, input_data: str = ""):
        """Execute code in the student's container"""
        if not self.container:
            return {"error": "Container not available"}
            
        try:
            filename = self.get_filename_for_language(language)
            file_path = self.workspace_path / filename
            file_path.write_text(code)
            
            cmd = self.get_execution_command(language, filename)
            
            if input_data:
                result = self.container.exec_run(
                    f"bash -c 'echo \"{input_data}\" | {cmd}'",
                    workdir="/workspace"
                )
            else:
                result = self.container.exec_run(cmd, workdir="/workspace")
                
            return {
                "output": result.output.decode('utf-8'),
                "exit_code": result.exit_code
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def get_filename_for_language(self, language: str) -> str:
        extensions = {
            "python": "main.py",
            "javascript": "main.js", 
            "html": "index.html",
            "css": "style.css",
            "c": "main.c",
            "cpp": "main.cpp",
            "java": "Main.java"
        }
        return extensions.get(language, "main.txt")
    
    def get_execution_command(self, language: str, filename: str) -> str:
        commands = {
            "python": f"python3 {filename}",
            "javascript": f"node {filename}",
            "c": f"gcc {filename} -o main && ./main",
            "cpp": f"g++ {filename} -o main && ./main",
            "java": f"javac {filename} && java Main"
        }
        return commands.get(language, f"cat {filename}")
    
    def stop_container(self):
        if self.container:
            try:
                self.container.stop()
                self.container = None
            except Exception as e:
                print(f"Error stopping container: {e}")
    
    def cleanup(self):
        self.stop_container()

@app.post("/session/create")
def create_session(request: Request = None, data: dict = Body(None)):
    """Create a new student session with Docker container"""
    client_id = None
    if data and "client_id" in data:
        client_id = data["client_id"]
    
    print(f"Session creation request - client_id: {client_id}")
    
    # If client_id is provided and already has a session, return existing session
    if client_id and client_id in client_sessions:
        existing_session_id = client_sessions[client_id]
        if existing_session_id in student_sessions:
            print(f"Returning existing session {existing_session_id} for client {client_id}")
            return {"session_id": existing_session_id, "status": "existing"}
    
    session_id = str(uuid.uuid4())
    print(f"Creating new session: {session_id}")
    session = StudentSession(session_id)
    session.start_container()
    
    student_sessions[session_id] = {
        "session": session,
        "active": True
    }
    
    # Map client to session if client_id provided
    if client_id:
        client_sessions[client_id] = session_id
        print(f"Mapped client {client_id} to session {session_id}")
    
    print(f"Session {session_id} created successfully")
    return {"session_id": session_id, "status": "created"}

@app.post("/session/{session_id}/update")
def update_session_files(session_id: str, structure: list = Body(...)):
    """Update files in session and broadcast to teachers"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    session.last_update = time.time()
    
    # Sync files to container
    sync_files_to_container(session, structure)
    
    # Store update for broadcasting
    session_updates[session_id] = {
        "type": "update",
        "session_id": session_id,
        "structure": structure,
        "timestamp": time.time()
    }
    
    return {"status": "updated"}

@app.get("/session/{session_id}/files")
def get_session_files(session_id: str):
    """Get current files for a session"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    workspace_info = get_workspace_structure(session.workspace_path)
    
    return {
        "session_id": session_id,
        "structure": workspace_info,
        "last_update": session.last_update
    }

@app.post("/session/{session_id}/execute")
def execute_code(session_id: str, code: str = Body(...), language: str = Body(...), input_data: str = Body("")):
    """Execute code in student's container"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    result = session.execute_code(code, language, input_data)
    return result

@app.delete("/session/{session_id}")
def destroy_session(session_id: str):
    """Destroy a student session and clean up resources"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    session.cleanup()
    del student_sessions[session_id]
    
    if session_id in session_updates:
        del session_updates[session_id]
    
    return {"status": "destroyed"}

@app.get("/sessions")
def get_active_sessions():
    """Get list of active student sessions"""
    return {
        "sessions": [
            {
                "session_id": sid,
                "active": data["active"],
                "container_status": "running" if data["session"].container else "stopped",
                "last_update": data["session"].last_update
            }
            for sid, data in student_sessions.items()
        ]
    }

@app.get("/events")
async def stream_events():
    """Server-Sent Events endpoint for real-time updates"""
    async def event_generator():
        while True:
            # Send updates for all sessions
            for session_id, update in session_updates.items():
                event_data = json.dumps(update)
                yield f"data: {event_data}\n\n"
            
            # Send heartbeat
            yield f"data: {json.dumps({'type': 'heartbeat', 'timestamp': time.time()})}\n\n"
            
            await asyncio.sleep(0.5)  # Update every 500ms
    
    return StreamingResponse(
        event_generator(),
        media_type="text/plain",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Access-Control-Allow-Origin": "*"
        }
    )

def sync_files_to_container(session: StudentSession, structure):
    """Sync file structure to container workspace"""
    try:
        def process_node(node, current_path=""):
            if node.get("type") == "file":
                file_path = session.workspace_path / (current_path + node["name"])
                file_path.parent.mkdir(parents=True, exist_ok=True)
                if "content" in node:
                    file_path.write_text(node["content"])
            elif node.get("type") == "folder":
                folder_path = session.workspace_path / (current_path + node["name"])
                folder_path.mkdir(exist_ok=True)
                if "children" in node:
                    for child in node["children"]:
                        process_node(child, current_path + node["name"] + "/")
        
        if isinstance(structure, list):
            for item in structure:
                process_node(item)
                
    except Exception as e:
        print(f"Error syncing files: {e}")

def get_workspace_structure(workspace_path: Path):
    """Get the current workspace file structure"""
    def build_tree(path: Path):
        items = []
        try:
            for item in sorted(path.iterdir()):
                if item.is_file():
                    items.append({
                        "name": item.name,
                        "type": "file",
                        "content": item.read_text(encoding='utf-8', errors='ignore'),
                        "path": str(item.relative_to(workspace_path))
                    })
                elif item.is_dir():
                    items.append({
                        "name": item.name,
                        "type": "folder",
                        "children": build_tree(item),
                        "path": str(item.relative_to(workspace_path))
                    })
        except Exception as e:
            print(f"Error reading directory {path}: {e}")
        return items
    
    return build_tree(workspace_path)

@app.on_event("shutdown")
def cleanup_on_shutdown():
    """Clean up all containers on server shutdown"""
    for session_data in student_sessions.values():
        session_data["session"].cleanup()
