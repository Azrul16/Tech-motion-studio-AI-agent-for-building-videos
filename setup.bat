@echo off
REM TechMotion Studio V2 - Setup Batch Wrapper
REM Calls the PowerShell setup script

powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" %*
