@echo off
REM TechMotion Studio V2 - Start Batch Wrapper

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
