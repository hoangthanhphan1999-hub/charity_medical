# Docker Setup Guide for Windows + WSL

## Understanding the Setup

You now have:
- **WSL2** (Windows Subsystem for Linux) with **Ubuntu** installed
- This allows you to run Linux containers on Windows

## What is Docker Desktop?

**Docker Desktop for Windows** is the recommended way to use Docker on Windows because:

1. **Installs on Windows** - You download and install it like any Windows application
2. **Auto-integrates with WSL2** - Automatically works with your Ubuntu installation
3. **Works everywhere** - You can use `docker` commands from:
   - Windows PowerShell
   - Windows CMD
   - WSL Ubuntu terminal
4. **Easy management** - GUI interface to see containers, images, volumes

## Architecture

```
┌─────────────────────────────────────────────┐
│           Windows 10/11                      │
│                                              │
│  ┌────────────────────────────────────┐     │
│  │     Docker Desktop (Windows)        │     │
│  │  • Manages containers               │     │
│  │  • Provides GUI                     │     │
│  │  • Auto-integrates with WSL2       │     │
│  └────────────────┬───────────────────┘     │
│                   │                          │
│  ┌────────────────▼───────────────────┐     │
│  │         WSL2 + Ubuntu               │     │
│  │  • Linux environment                │     │
│  │  • Can run docker commands          │     │
│  │  • Shares Docker with Windows      │     │
│  └────────────────┬───────────────────┘     │
│                   │                          │
│  ┌────────────────▼───────────────────┐     │
│  │    PostgreSQL Container             │     │
│  │  • Runs in Docker                   │     │
│  │  • Accessible from Windows & WSL   │     │
│  │  • Port 5432 exposed                │     │
│  └─────────────────────────────────────┘     │
└─────────────────────────────────────────────┘
```

## Installation Steps

### 1. Install Docker Desktop

1. **Download Docker Desktop**
   - Go to: https://www.docker.com/products/docker-desktop
   - Click "Download for Windows"

2. **Run the installer**
   - Double-click `Docker Desktop Installer.exe`
   - Follow the installation wizard
   - **Important**: Make sure "Use WSL 2 instead of Hyper-V" is checked

3. **Restart your computer** when prompted

4. **Start Docker Desktop**
   - It will appear in your system tray
   - Wait for it to say "Docker Desktop is running"

### 2. Verify Installation

Open PowerShell or CMD and run:

```powershell
docker --version
# Should show: Docker version 24.x.x or newer

docker-compose --version
# Should show: Docker Compose version v2.x.x or newer

wsl --list --verbose
# Should show Ubuntu running with WSL version 2
```

### 3. Start Your PostgreSQL Database

From your project directory:

```bash
# Navigate to project
cd c:\Users\hoang\charity-medical-system

# Start PostgreSQL container
docker-compose up -d
```

This command:
- Downloads PostgreSQL image (first time only, ~80MB)
- Creates a container named `charity_medical_db`
- Automatically creates database and tables
- Loads sample data
- Runs in background (`-d` = detached mode)

### 4. Verify Database is Running

```bash
# Check running containers
docker ps

# You should see output like:
# CONTAINER ID   IMAGE              STATUS         PORTS                    NAMES
# abc123def456   postgres:15-alpine Up 2 minutes   0.0.0.0:5432->5432/tcp   charity_medical_db
```

### 5. Test Database Connection

```bash
# Connect to PostgreSQL CLI
docker exec -it charity_medical_db psql -U postgres -d charity_medical

# You should see PostgreSQL prompt:
# charity_medical=#

# Try a query:
\dt

# Should list all tables (patients, doctors, medicines, etc.)

# Exit:
\q
```

## Daily Usage

### Start Database (when you start working)
```bash
docker-compose up -d
```

### Stop Database (when you're done)
```bash
docker-compose down
```

### Check if it's running
```bash
docker ps
```

### View logs (if something goes wrong)
```bash
docker-compose logs -f
```

### Reset everything (nuclear option)
```bash
# WARNING: This deletes ALL data
docker-compose down -v
docker-compose up -d
```

## Where Can You Run Docker Commands?

**All of these work**:

1. **Windows PowerShell**
   ```powershell
   cd c:\Users\hoang\charity-medical-system
   docker-compose up -d
   ```

2. **Windows CMD**
   ```cmd
   cd c:\Users\hoang\charity-medical-system
   docker-compose up -d
   ```

3. **WSL Ubuntu Terminal**
   ```bash
   cd /mnt/c/Users/hoang/charity-medical-system
   docker-compose up -d
   ```

4. **VS Code Terminal** (any of the above)

## Docker Desktop vs Docker in WSL

### Docker Desktop (What we're using)
✅ Install once, works everywhere
✅ GUI for managing containers
✅ Easy to use
✅ Official support
✅ Auto-starts on Windows boot

### Docker inside WSL only
❌ More complex setup
❌ Only works in WSL terminal
❌ No GUI
❌ Manual management
⚠️ Not recommended for beginners

## Troubleshooting

### "docker: command not found"
- Make sure Docker Desktop is running (check system tray)
- Restart your terminal
- Restart Docker Desktop

### "Cannot connect to Docker daemon"
- Docker Desktop is not running
- Start Docker Desktop from Start Menu
- Wait for it to fully start (green icon in tray)

### "Port 5432 already in use"
- You might have native PostgreSQL installed
- Stop it: Open Services → Stop "PostgreSQL" service
- Or change port in `docker-compose.yml`

### Container won't start
```bash
# Check logs
docker-compose logs

# Remove and recreate
docker-compose down
docker-compose up -d
```

## File Locations

- **Project files**: `c:\Users\hoang\charity-medical-system`
- **Database data**: Stored in Docker volume `postgres_data`
- **Docker Desktop settings**: Docker Desktop → Settings (gear icon)

## Next Steps

Once Docker is running, continue with the main [QUICK_START.md](QUICK_START.md) guide from step 5 (create virtual environment).

---

**You're all set with Docker! 🐳**
