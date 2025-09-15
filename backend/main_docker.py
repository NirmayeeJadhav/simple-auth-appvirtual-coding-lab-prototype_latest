from fastapi import FastAPI, WebSocket, Body, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import docker
import json
import uuid
import os
import asyncio
import shutil
from pathlib import Path
from typing import Dict, Set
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
connected_students: Set[WebSocket] = set()
connected_teachers: Set[WebSocket] = set()
student_websockets: Dict[str, WebSocket] = {}

# Base directory for student workspaces
WORKSPACE_BASE = "/tmp/virtual_labs_workspaces"
os.makedirs(WORKSPACE_BASE, exist_ok=True)

class StudentSession:
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.workspace_path = Path(WORKSPACE_BASE) / session_id
        self.container = None
        self.websocket = None
        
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
            # Use a multi-language Docker image
            self.container = docker_client.containers.run(
                "python:3.9-slim",  # Base image - we'll enhance this
                command="tail -f /dev/null",  # Keep container running
                detach=True,
                name=f"student_{self.session_id}",
                volumes={
                    str(self.workspace_path): {
                        'bind': '/workspace',
                        'mode': 'rw'
                    }
                },
                working_dir="/workspace",
                mem_limit="256m",  # Memory limit for security
                network_mode="none",  # Isolated network
                remove=True,  # Auto-remove when stopped
            )
            
            # Install additional tools in the container
            self.setup_container()
            
        except Exception as e:
            print(f"Error starting container for session {self.session_id}: {e}")
            
    def setup_container(self):
        """Setup the container with necessary tools"""
        if self.container:
            # Install Node.js for JavaScript execution
            setup_commands = [
                "apt-get update",
                "apt-get install -y nodejs npm gcc g++",
                "npm install -g typescript"
            ]
            
            for cmd in setup_commands:
                try:
                    self.container.exec_run(cmd, workdir="/workspace")
                except Exception as e:
                    print(f"Setup command failed: {cmd}, error: {e}")
    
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
        # Optionally remove workspace directory
        # shutil.rmtree(self.workspace_path, ignore_errors=True)

@app.post("/session/create")
def create_session():
    """Create a new student session with Docker container"""
    session_id = str(uuid.uuid4())
    session = StudentSession(session_id)
    session.start_container()
    
    student_sessions[session_id] = {
        "session": session,
        "active": True
    }
    
    return {"session_id": session_id, "status": "created"}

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
    
    return {"status": "destroyed"}

@app.websocket("/ws/student/{session_id}")
async def student_ws(websocket: WebSocket, session_id: str):
    await websocket.accept()
    
    # Create session if it doesn't exist
    if session_id not in student_sessions:
        session = StudentSession(session_id)
        session.start_container()
        student_sessions[session_id] = {
            "session": session,
            "active": True
        }
    
    connected_students.add(websocket)
    student_websockets[session_id] = websocket
    
    # Send initial workspace structure to student
    session = student_sessions[session_id]["session"]
    initial_structure = get_workspace_structure(session.workspace_path)
    if initial_structure:
        await websocket.send_text(json.dumps({
            "type": "initial_structure",
            "structure": initial_structure
        }))
    
    try:
        while True:
            data = await websocket.receive_text()
            
            try:
                msg = json.loads(data)
                
                # Handle different message types
                if msg.get("type") == "update":
                    # Update file in container workspace
                    session = student_sessions[session_id]["session"]
                    if "structure" in msg:
                        await sync_files_to_container(session, msg["structure"])
                    
                    # Relay to teachers with session info
                    teacher_msg = {
                        "type": "update",
                        "session_id": session_id,
                        "structure": msg.get("structure"),
                        "timestamp": msg.get("timestamp")
                    }
                    
                    for teacher_ws in list(connected_teachers):
                        try:
                            await teacher_ws.send_text(json.dumps(teacher_msg))
                        except Exception:
                            connected_teachers.discard(teacher_ws)
                            
                elif msg.get("type") == "file_save":
                    # Save file to container
                    session = student_sessions[session_id]["session"]
                    file_path = session.workspace_path / msg["filename"]
                    file_path.write_text(msg["content"])
                    
                    # Notify teachers of file change
                    teacher_msg = {
                        "type": "file_changed",
                        "session_id": session_id,
                        "filename": msg["filename"],
                        "content": msg["content"],
                        "timestamp": msg.get("timestamp", "")
                    }
                    
                    for teacher_ws in list(connected_teachers):
                        try:
                            await teacher_ws.send_text(json.dumps(teacher_msg))
                        except Exception:
                            connected_teachers.discard(teacher_ws)
                    
            except Exception as e:
                print(f"Error processing message: {e}")
                
    except Exception:
        pass
    finally:
        connected_students.discard(websocket)
        if session_id in student_websockets:
            del student_websockets[session_id]

async def sync_files_to_container(session: StudentSession, structure):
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

@app.websocket("/ws/teacher")
async def teacher_ws(websocket: WebSocket):
    await websocket.accept()
    connected_teachers.add(websocket)
    
    # Send current active sessions to new teacher
    active_sessions = [
        {
            "session_id": sid,
            "status": "active"
        }
        for sid, data in student_sessions.items()
        if data["active"]
    ]
    
    welcome_msg = {
        "type": "teacher_connected",
        "active_sessions": active_sessions
    }
    
    try:
        await websocket.send_text(json.dumps(welcome_msg))
        
        while True:
            # Teachers can send commands
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
                if msg.get("type") == "get_session_info":
                    session_id = msg.get("session_id")
                    if session_id in student_sessions:
                        # Send current workspace state
                        session = student_sessions[session_id]["session"]
                        workspace_info = get_workspace_structure(session.workspace_path)
                        response = {
                            "type": "session_info",
                            "session_id": session_id,
                            "workspace": workspace_info
                        }
                        await websocket.send_text(json.dumps(response))
                        
                elif msg.get("type") == "subscribe_session":
                    # Subscribe to updates from a specific session
                    session_id = msg.get("session_id")
                    if session_id in student_sessions:
                        session = student_sessions[session_id]["session"]
                        workspace_info = get_workspace_structure(session.workspace_path)
                        response = {
                            "type": "update",
                            "session_id": session_id,
                            "structure": workspace_info,
                            "timestamp": msg.get("timestamp", "")
                        }
                        await websocket.send_text(json.dumps(response))
                        
            except Exception as e:
                print(f"Error processing teacher message: {e}")
                
    except Exception:
        pass
    finally:
        connected_teachers.discard(websocket)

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

@app.get("/sessions")
def get_active_sessions():
    """Get list of active student sessions"""
    return {
        "sessions": [
            {
                "session_id": sid,
                "active": data["active"],
                "container_status": "running" if data["session"].container else "stopped"
            }
            for sid, data in student_sessions.items()
        ]
    }

# Cleanup on shutdown
@app.on_event("shutdown")
def cleanup_on_shutdown():
    """Clean up all containers on server shutdown"""
    for session_data in student_sessions.values():
        session_data["session"].cleanup()
