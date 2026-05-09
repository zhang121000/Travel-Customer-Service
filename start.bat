@echo off
chcp 65001 >nul
title Travel Platform Launcher
echo ============================================
echo   Travel Platform - 一站式启动
echo ============================================
echo.

:: 检查依赖是否已安装
where uv >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到 uv，请先安装：pip install uv
    pause
    exit /b 1
)

:: 检查前端依赖
if not exist "frontend\node_modules" (
    echo [信息] 安装前端依赖...
    cd frontend && npm install && cd ..
)

:: 释放可能被上次残留进程占用的端口
echo [清理] 释放端口 8000、8001...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8000 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :8001 ^| findstr LISTENING') do taskkill /PID %%a /F >nul 2>&1
timeout /t 1 /nobreak >nul

echo [启动] 数据 API (端口 8000)...
start "Data API" cmd /c "uv run python -m app.main"

:: 等 2 秒让数据 API 先启动
timeout /t 2 /nobreak >nul

echo [启动] AI 客服服务 (端口 8001)...
start "AI Service" cmd /c "uv run python -m uvicorn ai.api.app:app --host 0.0.0.0 --port 8001"

echo [启动] 前端开发服务器 (端口 5173)...
start "Frontend" cmd /c "cd frontend && npm run dev"

echo.
echo ============================================
echo   所有服务已启动！
echo.
echo   数据 API:    http://localhost:8000/docs
echo   AI 客服:     http://localhost:8001/docs
echo   前端:        http://localhost:5173
echo.
echo   关闭窗口即可停止对应服务。
echo   [注意] 如 AI 服务无法连接，检查 8001 端口
echo          是否有旧进程占用：netstat -ano ^| findstr 8001
echo ============================================
