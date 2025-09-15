# Virtual Coding Lab - Docker + WebSocket Solution

This enhanced version combines **Docker containers** for isolated student environments with **WebSocket** communication for real-time code synchronization.

## 🏗️ Architecture

### Original (WebSocket Only)
- Student types code → WebSocket → Teacher sees changes
- Code execution via external Judge0 API
- No isolation between students

### Enhanced (Docker + WebSocket)
- Student gets dedicated Docker container
- Real-time code sync via WebSocket
- Isolated, secure execution environment
- File system persistence in containers

## 🚀 Features

### For Students
- **Isolated Environment**: Each student gets their own Docker container
- **Multi-language Support**: Python, JavaScript, C/C++, Java, HTML/CSS
- **Real-time Sync**: Code changes are instantly visible to teachers
- **Secure Execution**: Code runs in isolated containers with resource limits
- **File Management**: Create, edit, delete files and folders

### For Teachers
- **Live Monitoring**: See all student code changes in real-time
- **Session Management**: Monitor multiple student sessions
- **Container Status**: View active/idle container states
- **File Explorer**: Browse student file structures
- **Activity Tracking**: See timestamps of last student activity

## 🐳 Docker Benefits

1. **Security**: Students can't access host system or other students' work
2. **Isolation**: Each student has their own file system and environment
3. **Consistency**: Same environment for all students regardless of their local setup
4. **Resource Control**: Memory and CPU limits prevent abuse
5. **Easy Cleanup**: Containers are automatically removed when sessions end

## 📁 Project Structure

```
virtual-coding-lab-prototype/
├── backend/
│   ├── main.py                 # Original WebSocket-only backend
│   ├── main_docker.py          # Enhanced Docker + WebSocket backend
│   ├── Dockerfile.student      # Multi-language student environment
│   ├── Dockerfile.backend      # Backend API container
│   ├── requirements.txt        # Python dependencies
│   └── start-docker.sh         # Quick start script
├── frontend/
│   ├── src/
│   │   ├── Student.js          # Original student component
│   │   ├── Teacher.js          # Original teacher component
│   │   ├── StudentDocker.js    # Enhanced student component
│   │   ├── TeacherDocker.js    # Enhanced teacher component
│   │   └── App.js              # Updated with new routes
│   └── package.json
└── docker-compose.yml          # Complete stack deployment
```

## 🛠️ Setup & Running

### Quick Start (Recommended)
```bash
# Navigate to project directory
cd virtual-coding-lab-prototype

# Run the start script
./start-docker.sh
```

### Manual Setup
```bash
# Install backend dependencies
cd backend
pip install -r requirements.txt

# Build student environment image
docker build -f Dockerfile.student -t virtual-labs-student:latest .

# Start the Docker backend
python -m uvicorn main_docker:app --host 0.0.0.0 --port 8000 --reload

# In another terminal, start frontend
cd ../frontend
npm install
npm start
```

### Using Docker Compose
```bash
# Start the entire stack
docker-compose up --build

# Or run in background
docker-compose up -d --build
```

## 🌐 Access Points

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **Student Panel (Docker)**: http://localhost:3000/student-docker
- **Teacher Panel (Docker)**: http://localhost:3000/teacher-docker

## 🔧 API Endpoints

### Session Management
- `POST /session/create` - Create new student session with Docker container
- `DELETE /session/{session_id}` - Destroy session and cleanup container
- `GET /sessions` - List all active sessions

### Code Execution
- `POST /session/{session_id}/execute` - Execute code in student's container

### WebSocket Endpoints
- `ws://localhost:8000/ws/student/{session_id}` - Student WebSocket with session ID
- `ws://localhost:8000/ws/teacher` - Teacher WebSocket for monitoring all sessions

## 📝 Usage Flow

### For Students
1. Open http://localhost:3000/student-docker
2. System automatically creates a Docker container session
3. Start coding in the Monaco editor
4. Code changes are synced in real-time to teachers
5. Use "Run Code" to execute in the isolated container

### For Teachers
1. Open http://localhost:3000/teacher-docker
2. See list of active student sessions
3. Click on a session to monitor that student
4. View their file structure and code changes in real-time
5. Monitor activity timestamps and container status

## 🔒 Security Features

- **Network Isolation**: Student containers have no network access
- **Resource Limits**: Memory and CPU constraints prevent resource abuse
- **File System Isolation**: Students can't access host system or other containers
- **Automatic Cleanup**: Containers are removed when sessions end
- **Non-root Execution**: Code runs as non-privileged user in containers

## 🚀 Scaling Considerations

- **Container Management**: Automatically creates/destroys containers per session
- **Resource Monitoring**: Track memory/CPU usage per student
- **Session Cleanup**: Inactive sessions are cleaned up automatically
- **Horizontal Scaling**: Can be deployed across multiple backend instances

## 🔄 Real-time Communication

The system uses WebSocket connections for real-time updates:

1. **Student → Teacher**: Code changes, file operations, activity
2. **Teacher → Student**: Commands, session management
3. **Bidirectional**: Connection status, error handling

## 🐛 Troubleshooting

### Docker Issues
- Ensure Docker is running: `docker info`
- Check container status: `docker ps`
- View logs: `docker logs <container_name>`

### WebSocket Issues
- Check browser console for connection errors
- Verify backend is running on port 8000
- Ensure WebSocket URLs are correct

### Performance Issues
- Monitor Docker resource usage
- Limit number of concurrent sessions
- Clean up inactive containers regularly

## 🎯 Next Steps

1. **Authentication**: Add user login and session management
2. **Persistence**: Save student work to permanent storage
3. **Collaboration**: Enable multiple students per project
4. **Assignment System**: Teacher-created coding assignments
5. **Grading Integration**: Automated code evaluation
6. **Language Extensions**: Add more programming languages
7. **IDE Features**: Debugging, IntelliSense, git integration
