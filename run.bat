@echo off
chcp 65001 >nul
title 引语 · 一键启动（自动配置 + 运行）
setlocal enabledelayedexpansion
cd /d "%~dp0"

echo ============================================================
echo    引语 Yinyu · AI 提示词推荐系统
echo    一键启动：自动配置（数据生成 + 训练评测）+ 启动服务
echo ============================================================
echo.

rem ---------- 1. 定位 Python（自动检测，不写死路径） ----------
set "PY="
where python >nul 2>nul && set "PY=python"
if not defined PY (
  where py >nul 2>nul && set "PY=py"
)
if not defined PY (
  echo [X] 未找到 Python。请先安装 Python 3，安装时勾选 "Add python.exe to PATH"。
  echo     下载地址: https://www.python.org/downloads/
  echo.
  pause
  exit /b 1
)
echo [OK] 使用 Python: !PY!
!PY! --version

rem ---------- 2. 确保 NumPy ----------
!PY! -c "import numpy" >nul 2>nul
if errorlevel 1 (
  echo [..] 未检测到 NumPy，正在安装 ...
  !PY! -m pip install numpy
  if errorlevel 1 (
    echo [X] NumPy 安装失败，请检查网络后重试。
    pause
    exit /b 1
  )
) else (
  echo [OK] NumPy 已就绪
)

rem ---------- 3. 生成数据（仅当缺失；仓库已随附 data\） ----------
if not exist "data\prompts.csv" (
  echo.
  echo [..] 未检测到数据，生成数据: python src\data_gen.py
  !PY! src\data_gen.py
  if errorlevel 1 (
    echo [X] 数据生成失败。
    pause
    exit /b 1
  )
  echo [OK] 数据已生成
) else (
  echo [OK] 数据已存在（data\prompts.csv），跳过生成
)

rem ---------- 4. 训练 + 评测 ----------
echo.
echo [..] 训练与评测: python src\train.py
!PY! src\train.py
if errorlevel 1 (
  echo [X] 训练失败。
  pause
  exit /b 1
)
echo [OK] 训练与评测完成

rem ---------- 5. 启动服务 + 打开浏览器 ----------
echo.
echo [..] 启动服务: python src\service.py --port 8000
start "" /b cmd /c "ping -n 4 127.0.0.1 >nul & start http://127.0.0.1:8000/"
!PY! src\service.py --port 8000

pause
endlocal
