@echo off
rem Paquete render_pelo: crea un Python aparte (.venv) solo para esto, instala lo que hace falta y arma los datos.
cd /d "%~dp0"
set PYB=python
where py >nul 2>nul
if not errorlevel 1 set PYB=py -3
if not exist .venv\Scripts\python.exe (
  %PYB% -m venv .venv
  if errorlevel 1 ( echo No encontre Python 3. Instalalo desde python.org y volve a correr esto. & pause & exit /b 1 )
)
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r codigo\requisitos.txt
if errorlevel 1 ( echo Fallo la instalacion de paquetes. & pause & exit /b 1 )
.venv\Scripts\python codigo\unir.py
pause
