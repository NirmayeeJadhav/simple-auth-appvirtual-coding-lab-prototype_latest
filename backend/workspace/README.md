# Virtual Terminal with Browser Storage - Virtual Coding Lab

## 🚀 Features Added

### Browser-Based File System
Files are now stored in **browser localStorage** instead of server disk, providing:
- **No server-side folders**: Clean server with no workspace clutter  
- **Persistent sessions**: Files saved between browser sessions
- **Student isolation**: Each student has their own localStorage space
- **Real command execution**: Commands still run on actual system using temporary files

### Virtual Terminal Mode  
The terminal executes **actual system commands** but uses a virtual file system.

### Supported Commands

#### File Operations
- `ls` / `dir` - List files and directories
- `cat` / `type <file>` - Display file contents  
- `pwd` / `cd` - Show/change current directory
- `mkdir <dir>` - Create directories
- `touch <file>` - Create empty files
- `cp` / `copy <src> <dest>` - Copy files
- `mv` / `move <src> <dest>` - Move files
- `rm` / `del <file>` - Delete files

#### Programming
- `python <file>` - Execute Python scripts
- `node <file>` - Run JavaScript files
- `javac <file>` - Compile Java files
- `java <class>` - Run Java classes
- `gcc <file> -o <output>` - Compile C programs

#### Development Tools  
- `git <commands>` - Git version control
- `npm <commands>` - Node package management
- `pip <commands>` - Python package management

#### System Commands
- `whoami` - Current user
- `date` / `time` - Date and time
- `grep <pattern> <file>` - Search in files
- `wc <file>` - Count lines/words/characters

### Windows Command Mapping
The system automatically translates Unix commands to Windows equivalents:

| Unix Command | Windows Command | Description |
|--------------|-----------------|-------------|
| `ls` | `dir` | List files |
| `cat file.txt` | `type file.txt` | Show file contents |
| `touch file.txt` | `echo. > file.txt` | Create empty file |
| `cp src dest` | `copy src dest` | Copy files |
| `mv src dest` | `move src dest` | Move files |
| `rm file.txt` | `del file.txt` | Delete files |
| `pwd` | `cd` | Show current directory |

### Browser Storage Architecture
1. **Frontend**: Files stored in `localStorage` with key `vlab_files_{studentId}`
2. **Backend**: In-memory virtual filesystem synced from browser
3. **Command Execution**: Temporary directories created for real commands
4. **Cleanup**: Temp files automatically deleted after command execution
5. **Persistence**: Files survive browser refresh and session restart

### Security Features
- Command whitelist for safety
- No permanent server-side file creation
- Student-specific virtual workspace isolation: `/workspace/{studentId}/`
- 30-second timeout for long-running commands
- Automatic cleanup of temporary execution directories

### Example Usage

```bash
# Create a Python program (Windows)
echo. > hello.py
echo print('Hello from real terminal!') > hello.py

# Create a Python program (Unix/Linux)  
touch hello.py
echo "print('Hello from real terminal!')" > hello.py

# Run it  
python hello.py

# List files (Windows)
dir

# List files (Unix/Linux)
ls -la

# Use Git
git init
git add .
git commit -m "First commit"

# Install packages
pip install requests
npm install express

# System info
whoami
date
pwd
```

### How It Works

1. **Student edits file** → Saved to `localStorage` + synced to backend virtual FS
2. **Student types command** → `python hello.py`  
3. **Frontend validates** → Checks against allowed commands
4. **Backend creates temp dir** → Writes virtual files to temporary location
5. **Command executes** → `subprocess.run()` in temp directory with real files  
6. **Results sync back** → Any new/modified files update virtual FS
7. **Cleanup** → Temp directory automatically deleted
8. **Teacher monitoring** → Commands and results sent via WebSocket

This provides a **hybrid approach**: 
- ✅ **Real command execution** with actual files
- ✅ **Browser-based persistence** with no server storage
- ✅ **Clean server environment** with automatic cleanup
- ✅ **Student file isolation** via localStorage namespacing