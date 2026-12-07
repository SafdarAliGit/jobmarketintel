# Running on Windows through WSL2 (optional)

The native Windows installer is the recommended path. WSL2 is useful only for running the
server/Docker deployment on a Windows machine:

1. `wsl --install -d Ubuntu-24.04` (once, as administrator) and reboot.
2. Inside Ubuntu: install Docker Engine, clone or copy the project, then
   `PG_PASSWORD=... JMI_ADMIN_PASSWORD=... docker compose -f deployment/docker/compose.yml up -d`.
3. Open http://localhost:8740 in the Windows browser (WSL2 forwards localhost).

Alternatively run the Linux AppImage inside WSLg (Windows 11) — it behaves like a Linux desktop install.
