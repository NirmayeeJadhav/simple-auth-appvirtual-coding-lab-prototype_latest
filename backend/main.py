from fastapi import FastAPI, WebSocket, Body
from fastapi.middleware.cors import CORSMiddleware
import requests, json, subprocess, os, platform, tempfile
from pathlib import Path
from typing import Dict, Any

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

JUDGE0_URL = "https://judge0-ce.p.rapidapi.com/submissions?base64_encoded=false&wait=true"
headers = {
    "X-RapidAPI-Key": "96c5011434msh93d4bb8a0c1fb49p1f6adfjsnfe2481c43b2f",
    "X-RapidAPI-Host": "judge0-ce.p.rapidapi.com"
}

# In-memory state: {studentId: {"teachers": set(), "student": WebSocket, "registered": bool}}
student_sessions = {}

# In-memory virtual file system: {studentId: {filepath: content}}
virtual_filesystem = {}

@app.post("/run")
def run_code(code: str = Body(...), language: str = Body(...), input_data: str = Body("")):
    payload = {
        "source_code": code,
        "language_id": get_language_id(language),
        "stdin": input_data
    }
    try:
        r = requests.post(JUDGE0_URL, json=payload, headers=headers, timeout=10)
        data = r.json()
        output = data.get("stdout") or data.get("compile_output") or data.get("stderr") or data.get("message") or ""
        return {"stdout": output, **data}
    except requests.exceptions.RequestException as e:
        return {"error": str(e)}

def get_language_id(lang):
    return {"python":71,"c":50,"cpp":54,"java":62}.get(lang,71)

# Virtual file system management endpoint
@app.post("/file-operation")
def file_operation(operation: str = Body(...), file_path: str = Body(""), content: str = Body(""), student_id: str = Body("")):
    """
    Handle virtual file operations using in-memory storage
    """
    if not student_id:
        return {"success": False, "error": "Student ID required"}
    
    # Initialize student's virtual filesystem if it doesn't exist
    if student_id not in virtual_filesystem:
        virtual_filesystem[student_id] = {}
    
    student_files = virtual_filesystem[student_id]
    
    try:
        if operation == "save":
            student_files[file_path] = content
            return {"success": True, "message": f"File {file_path} saved successfully"}
            
        elif operation == "read":
            if file_path in student_files:
                return {"success": True, "content": student_files[file_path]}
            else:
                return {"success": False, "error": f"File {file_path} not found"}
                
        elif operation == "list":
            files = []
            for filepath, file_content in student_files.items():
                # Extract just the filename for display
                filename = filepath.split('/')[-1]
                files.append({
                    "name": filename,
                    "path": filepath,
                    "type": "file",
                    "size": len(file_content)
                })
            return {"success": True, "files": files}
            
        elif operation == "delete":
            if file_path in student_files:
                del student_files[file_path]
                return {"success": True, "message": f"Deleted {file_path}"}
            else:
                return {"success": False, "error": f"{file_path} not found"}
                
        elif operation == "exists":
            return {"success": True, "exists": file_path in student_files}
        
    except Exception as e:
        return {"success": False, "error": str(e)}

# Real terminal execution endpoint
@app.post("/terminal")
def execute_terminal_command(command: str = Body(...), working_dir: str = Body(""), student_id: str = Body(""), input_data: str = Body("")):
    """
    Execute real terminal commands safely with restrictions
    """
    # Security: List of allowed commands
    allowed_commands = {
        # File operations
        "ls", "dir", "pwd", "cd", "cat", "type", "echo", "mkdir", "touch", "cp", "copy", "mv", "move", "rm", "del",
        # Text processing  
        "grep", "find", "findstr", "wc", "head", "tail", "sort", "uniq", "more", "less",
        # Programming
        "python", "python3", "node", "javac", "java", "gcc", "g++", "make", "npm", "pip", "pip3",
        # Git (if needed)
        "git",
        # System info
        "whoami", "date", "time", "uname", "systeminfo", "ver", "where", "which",
        # Windows specific
        "cls", "tasklist", "netstat"
    }
    
    # Parse command
    cmd_parts = command.strip().split()
    if not cmd_parts:
        return {"success": False, "output": "", "error": "Empty command"}
    
    base_cmd = cmd_parts[0].lower()
    
    # Security check: Only allow safe commands
    if base_cmd not in allowed_commands:
        return {"success": False, "output": "", "error": f"Command '{base_cmd}' not allowed for security reasons"}
    
    # Initialize student's virtual filesystem if it doesn't exist
    if student_id and student_id not in virtual_filesystem:
        virtual_filesystem[student_id] = {}
    
    # Create a temporary directory for actual command execution
    temp_dir = tempfile.mkdtemp(prefix=f"vlab_{student_id}_")
    work_dir = temp_dir
    
    # If student has virtual files, write them to temp directory for command execution
    if student_id and student_id in virtual_filesystem:
        for file_path, content in virtual_filesystem[student_id].items():
            temp_file_path = Path(temp_dir) / file_path
            temp_file_path.parent.mkdir(parents=True, exist_ok=True)
            temp_file_path.write_text(content, encoding='utf-8')
    
    try:
        # Handle different operating systems
        if platform.system() == "Windows":
            # Windows command translations
            if base_cmd == "ls":
                command = "dir"
            elif base_cmd == "cat":
                command = command.replace("cat", "type", 1)
            elif base_cmd == "pwd":
                command = "cd"
            elif base_cmd == "touch":
                # Windows doesn't have touch, create file using echo
                if len(cmd_parts) > 1:
                    filename = cmd_parts[1]
                    command = f'echo. > "{filename}"'
                else:
                    command = "echo Usage: touch filename"
            elif base_cmd == "cp":
                command = command.replace("cp", "copy", 1)
            elif base_cmd == "mv":
                command = command.replace("mv", "move", 1)
            elif base_cmd == "rm":
                command = command.replace("rm", "del", 1)
        
        # Execute command
        result = subprocess.run(
            command,
            shell=True,
            cwd=work_dir,
            capture_output=True,
            text=True,
            input=input_data if input_data else None,  # Provide input data to the process
            timeout=30,  # 30 second timeout
            encoding='utf-8',
            errors='replace'
        )
        
        output = result.stdout
        error = result.stderr
        
        # Combine output and error for display
        full_output = ""
        if output:
            full_output += output
        if error:
            full_output += f"\nError: {error}" if output else error
            
        # Sync any new/modified files back to virtual filesystem
        if student_id:
            temp_path = Path(temp_dir)
            for file_path in temp_path.rglob("*"):
                if file_path.is_file():
                    relative_path = str(file_path.relative_to(temp_path))
                    try:
                        content = file_path.read_text(encoding='utf-8')
                        virtual_filesystem[student_id][relative_path] = content
                    except UnicodeDecodeError:
                        # Skip binary files
                        pass
        
        # Cleanup temp directory
        try:
            import shutil
            shutil.rmtree(temp_dir)
        except:
            pass
            
        return {
            "success": result.returncode == 0,
            "output": full_output.strip(),
            "error": error.strip() if error else "",
            "return_code": result.returncode,
            "working_directory": f"/workspace/{student_id}/" if student_id else "/workspace/"
        }
        
    except subprocess.TimeoutExpired:
        # Cleanup temp directory
        try:
            import shutil
            shutil.rmtree(temp_dir)
        except:
            pass
        return {"success": False, "output": "", "error": "Command timed out (30s limit)"}
    except subprocess.SubprocessError as e:
        # Cleanup temp directory
        try:
            import shutil
            shutil.rmtree(temp_dir)
        except:
            pass
        return {"success": False, "output": "", "error": f"Subprocess error: {str(e)}"}
    except Exception as e:
        # Cleanup temp directory
        try:
            import shutil
            shutil.rmtree(temp_dir)
        except:
            pass
        return {"success": False, "output": "", "error": f"Execution error: {str(e)}"}

@app.websocket("/ws/{studentId}")
async def student_ws(websocket: WebSocket, studentId: str):
    await websocket.accept()
    if studentId not in student_sessions:
        student_sessions[studentId] = {"teachers": set(), "student": websocket, "registered": False}
    else:
        student_sessions[studentId]["student"] = websocket
    
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
            except Exception:
                msg = None
            
            # Handle student registration
            if msg and msg.get("event") == "register":
                # Check if teacher is already connected
                if student_sessions[studentId]["teachers"]:
                    student_sessions[studentId]["registered"] = True
                    # Send registration confirmation to student
                    await websocket.send_text(json.dumps({
                        "event": "registered",
                        "message": "Connected to teacher successfully"
                    }))
                    # Notify all teachers that student is registered
                    for teacher_ws in list(student_sessions[studentId]["teachers"]):
                        try:
                            await teacher_ws.send_text(json.dumps({
                                "event": "student_registered",
                                "studentId": studentId,
                                "message": f"Student {studentId} has registered"
                            }))
                        except Exception:
                            student_sessions[studentId]["teachers"].discard(teacher_ws)
                else:
                    # Teacher not connected yet, student waits
                    await websocket.send_text(json.dumps({
                        "event": "waiting_for_teacher",
                        "message": "Waiting for teacher to connect..."
                    }))
            
            # Broadcast to all teachers for this studentId
            for teacher_ws in list(student_sessions[studentId]["teachers"]):
                try:
                    if msg and msg.get("event") == "filelist":
                        await teacher_ws.send_text(json.dumps(msg))
                    else:
                        await teacher_ws.send_text(data)
                except Exception:
                    student_sessions[studentId]["teachers"].discard(teacher_ws)
    except Exception:
        pass
    finally:
        student_sessions[studentId]["student"] = None
        student_sessions[studentId]["registered"] = False

@app.websocket("/ws/teacher/{studentId}")
async def teacher_ws(websocket: WebSocket, studentId: str):
    await websocket.accept()
    if studentId not in student_sessions:
        student_sessions[studentId] = {"teachers": set(), "student": None, "registered": False}
    student_sessions[studentId]["teachers"].add(websocket)
    
    # If student is already waiting, complete the handshake
    student_ws = student_sessions[studentId].get("student")
    if student_ws and not student_sessions[studentId]["registered"]:
        student_sessions[studentId]["registered"] = True
        # Notify student that teacher is now connected
        try:
            await student_ws.send_text(json.dumps({
                "event": "registered",
                "message": "Connected to teacher successfully"
            }))
        except Exception:
            pass
        # Notify teacher that student is ready
        try:
            await websocket.send_text(json.dumps({
                "event": "student_ready",
                "studentId": studentId,
                "message": f"Student {studentId} is now connected and ready"
            }))
        except Exception:
            pass
    
    try:
        while True:
            data = await websocket.receive_text()
            try:
                msg = json.loads(data)
            except Exception:
                msg = None
            # If teacher sends a warning, forward to student
            if msg and msg.get("event") == "warn":
                target_id = msg.get("studentId")
                message = msg.get("message")
                target_session = student_sessions.get(target_id)
                target_ws = target_session["student"] if target_session else None
                if target_ws:
                    try:
                        await target_ws.send_text(json.dumps({
                            "event": "warn",
                            "message": message
                        }))
                    except Exception:
                        pass
            
            # If teacher terminates a student session, forward termination and clean up
            if msg and msg.get("event") == "terminate_session":
                target_id = msg.get("studentId")
                target_session = student_sessions.get(target_id)
                target_ws = target_session["student"] if target_session else None
                if target_ws:
                    try:
                        await target_ws.send_text(json.dumps({
                            "event": "session_terminated",
                            "message": "Your session has been terminated by the teacher"
                        }))
                        await target_ws.close()
                    except Exception:
                        pass
                # Clean up the session
                if target_id in student_sessions:
                    del student_sessions[target_id]
            # You can handle other teacher events here if needed
    except Exception:
        pass
    finally:
        student_sessions[studentId]["teachers"].discard(websocket)
