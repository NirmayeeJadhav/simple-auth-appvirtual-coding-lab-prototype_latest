from fastapi import FastAPI, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
import docker
import json
import uuid
import os
import asyncio
import shutil
from pathlib import Path
from typing import Dict, Set
import tempfile
import time
from threading import Lock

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

# In-memory storage for student sessions
student_sessions: Dict[str, dict] = {}
session_lock = Lock()

# Base directory for student workspaces
WORKSPACE_BASE = "/tmp/virtual_labs_workspaces"
os.makedirs(WORKSPACE_BASE, exist_ok=True)

class StudentSession:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.workspace_path = Path(WORKSPACE_BASE) / session_id
        self.container = None
        self.last_activity = time.time()
        self.structure_cache = []
        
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
        
        # Update structure cache
        self.update_structure_cache()
        
    def update_structure_cache(self):
        """Update the cached structure"""
        self.structure_cache = self.get_workspace_structure()
        self.last_activity = time.time()
        
    def start_container(self):
        """Start a Docker container for this student session"""
        try:
            # Use the pre-built student image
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
            
        except Exception as e:
            print(f"Error starting container for session {self.session_id}: {e}")
            # Fallback: create container from base image if custom image not available
            try:
                self.container = docker_client.containers.run(
                    "python:3.9-slim",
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
            except Exception as e2:
                print(f"Fallback container creation also failed: {e2}")
    
    def execute_code(self, code: str, language: str, input_data: str = ""):
        """Execute code in the student's container"""
        if not self.container:
            return {"error": "Container not available"}
            
        try:
            # Write code to appropriate file
            filename = self.get_filename_for_language(language)
            file_path = self.workspace_path / filename
            file_path.write_text(code)
            
            # Execute based on language
            cmd = self.get_execution_command(language, filename)
            
            # Execute in container
            if input_data:
                result = self.container.exec_run(
                    f"bash -c 'echo \"{input_data}\" | {cmd}'",
                    workdir="/workspace"
                )
            else:
                result = self.container.exec_run(cmd, workdir="/workspace")
                
            self.last_activity = time.time()
            return {
                "output": result.output.decode('utf-8'),
                "exit_code": result.exit_code
            }
            
        except Exception as e:
            return {"error": str(e)}
    
    def get_filename_for_language(self, language: str) -> str:
        """Get appropriate filename for language"""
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
        """Get execution command for language"""
        commands = {
            "python": f"python3 {filename}",
            "javascript": f"node {filename}",
            "c": f"gcc {filename} -o main && ./main",
            "cpp": f"g++ {filename} -o main && ./main",
            "java": f"javac {filename} && java Main"
        }
        return commands.get(language, f"cat {filename}")
    
    def get_workspace_structure(self):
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
                            "path": str(item.relative_to(self.workspace_path))
                        })
                    elif item.is_dir():
                        items.append({
                            "name": item.name,
                            "type": "folder",
                            "children": build_tree(item),
                            "path": str(item.relative_to(self.workspace_path))
                        })
            except Exception as e:
                print(f"Error reading directory {path}: {e}")
            return items
        
        return build_tree(self.workspace_path)
    
    def save_file(self, filename: str, content: str):
        """Save file content and update cache"""
        file_path = self.workspace_path / filename
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(content)
        self.update_structure_cache()
    
    def delete_file(self, filename: str):
        """Delete file and update cache"""
        file_path = self.workspace_path / filename
        if file_path.exists():
            if file_path.is_file():
                file_path.unlink()
            else:
                shutil.rmtree(file_path)
            self.update_structure_cache()
    
    def stop_container(self):
        """Stop and clean up the container"""
        if self.container:
            try:
                self.container.stop()
                self.container = None
            except Exception as e:
                print(f"Error stopping container: {e}")
    
    def cleanup(self):
        """Clean up session resources"""
        self.stop_container()

@app.post("/session/create")
def create_session():
    """Create a new student session with Docker container"""
    session_id = str(uuid.uuid4())
    session = StudentSession(session_id)
    session.start_container()
    
    with session_lock:
        student_sessions[session_id] = {
            "session": session,
            "active": True,
            "created": time.time()
        }
    
    return {
        "session_id": session_id, 
        "status": "created",
        "structure": session.structure_cache
    }

@app.post("/session/{session_id}/save_file")
def save_file(session_id: str, filename: str = Body(...), content: str = Body(...)):
    """Save a file in the student's workspace"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    session.save_file(filename, content)
    
    return {
        "status": "saved",
        "structure": session.structure_cache
    }

@app.post("/session/{session_id}/delete_file")
def delete_file(session_id: str, filename: str = Body(...)):
    """Delete a file from the student's workspace"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    session.delete_file(filename)
    
    return {
        "status": "deleted",
        "structure": session.structure_cache
    }

@app.get("/session/{session_id}/structure")
def get_session_structure(session_id: str):
    """Get current file structure for a session"""
    if session_id not in student_sessions:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session = student_sessions[session_id]["session"]
    # Refresh structure cache
    session.update_structure_cache()
    
    return {
        "session_id": session_id,
        "structure": session.structure_cache,
        "last_activity": session.last_activity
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
    
    with session_lock:
        session = student_sessions[session_id]["session"]
        session.cleanup()
        del student_sessions[session_id]
    
    return {"status": "destroyed"}

@app.get("/sessions")
def get_active_sessions():
    """Get list of active student sessions"""
    with session_lock:
        sessions = []
        for sid, data in student_sessions.items():
            session = data["session"]
            sessions.append({
                "session_id": sid,
                "active": data["active"],
                "container_status": "running" if session.container else "stopped",
                "last_activity": session.last_activity,
                "file_count": len(session.structure_cache)
            })
    
    return {"sessions": sessions}

@app.get("/sessions/stream")
def stream_session_updates():
    """Server-Sent Events stream for real-time session updates"""
    def event_generator():
        while True:
            try:
                with session_lock:
                    updates = []
                    for sid, data in student_sessions.items():
                        session = data["session"]
                        updates.append({
                            "session_id": sid,
                            "structure": session.structure_cache,
                            "last_activity": session.last_activity,
                            "active": data["active"]
                        })
                
                if updates:
                    yield f"data: {json.dumps({'type': 'sessions_update', 'sessions': updates})}\n\n"
                
                time.sleep(1)  # Update every second
                
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
                break
    
    return StreamingResponse(event_generator(), media_type="text/plain")

@app.get("/session/{session_id}/stream")
def stream_session_structure(session_id: str):
    """Server-Sent Events stream for a specific session's structure updates"""
    def event_generator():
        last_update = 0
        
        while True:
            try:
                if session_id not in student_sessions:
                    yield f"data: {json.dumps({'type': 'session_ended'})}\n\n"
                    break
                
                session = student_sessions[session_id]["session"]
                
                # Check if structure has been updated
                if session.last_activity > last_update:
                    session.update_structure_cache()
                    yield f"data: {json.dumps({'type': 'structure_update', 'structure': session.structure_cache, 'timestamp': session.last_activity})}\n\n"
                    last_update = session.last_activity
                
                time.sleep(0.5)  # Check every 500ms for faster updates
                
            except Exception as e:
                yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"
                break
    
    return StreamingResponse(event_generator(), media_type="text/plain")

# Cleanup on shutdown
@app.on_event("shutdown")
def cleanup_on_shutdown():
    """Clean up all containers on server shutdown"""
    with session_lock:
        for session_data in student_sessions.values():
            session_data["session"].cleanup()
