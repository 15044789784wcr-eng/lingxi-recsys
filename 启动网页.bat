@echo off
chcp 65001 >nul
title 引语推荐服务
set "PROJ=%~dp0"
set "PY=C:\Users\15044\AppData\Local\Programs\Python\Python38\pythonw.exe"
cd /d "%PROJ%"

netstat -ano | findstr ":8022" | findstr /i "LISTENING" >nul 2>&1
if %errorlevel%==0 goto :up

echo 正在启动引语推荐服务（首次约需 10 秒）...
start "" "%PY%" "%PROJ%src\service.py" --port 8022

:wait
netstat -ano | findstr ":8022" | findstr /i "LISTENING" >nul 2>&1
if %errorlevel%==0 goto :up
timeout /t 1 /nobreak >nul
set /a n+=1
if %n% lss 25 goto :wait

echo 启动超时，请稍后手动刷新浏览器。
goto :open

:up
echo 服务已就绪: http://127.0.0.1:8022/

:open
start "" http://127.0.0.1:8022/
timeout /t 2 /nobreak >nul
