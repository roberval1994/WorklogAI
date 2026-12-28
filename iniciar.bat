@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

REM Titulo da janela com um icone (emoji de caderno)
title 📔 WorklogAI

REM Cores: fundo preto, texto verde claro
color 0A

echo.
echo   ╔══════════════════════════════════════════════╗
echo   ║                                              ║
echo   ║            📔    W O R K L O G   A I          ║
echo   ║                                              ║
echo   ║     Anotações do dia a dia + relatórios      ║
echo   ║            gerados com o Gemini              ║
echo   ║                                              ║
echo   ╚══════════════════════════════════════════════╝
echo.

REM --- Escolhe o Python: do .venv se existir, senao o do sistema ---
if exist ".venv\Scripts\python.exe" (
    set "PY=.venv\Scripts\python.exe"
) else (
    set "PY=python"
)

REM --- Garante que exista um .env (copia do exemplo na primeira vez) ---
if not exist ".env" (
    if exist ".env.example" (
        copy /y ".env.example" ".env" >nul
        echo   [i] Criei um arquivo .env a partir do modelo.
        echo       Abra o arquivo .env e cole a SUA chave do Gemini.
        echo       Crie a chave gratis em: https://aistudio.google.com/apikey
        echo.
    )
)

REM --- Avisa se a chave ainda nao foi configurada ---
findstr /c:"cole_sua_chave_aqui" ".env" >nul 2>&1
if not errorlevel 1 (
    echo   [!] Atencao: a chave do Gemini ainda nao foi configurada.
    echo       Edite o arquivo .env antes de gerar relatorios.
    echo.
)

REM --- Instala dependencias se o Flask nao estiver disponivel ---
"%PY%" -c "import flask" >nul 2>&1
if errorlevel 1 (
    echo   [i] Instalando dependencias ^(primeira execucao^)...
    "%PY%" -m pip install -r requirements.txt
    echo.
)

echo   ▶ Servidor iniciando em  http://127.0.0.1:5000
echo   ▶ Feche esta janela para encerrar o programa.
echo.

start "" "http://127.0.0.1:5000"
"%PY%" app.py

echo.
echo   ⏹ O servidor foi encerrado.
pause
