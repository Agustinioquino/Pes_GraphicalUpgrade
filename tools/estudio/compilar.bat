@echo off
rem Arma Estudio.exe (ventana) y EstudioCmd.exe (por ordenes) con el compilador que ya trae Windows. No instala nada.
setlocal
set CSC=%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe
if not exist "%CSC%" (echo No esta %CSC% & exit /b 1)
set SALIDA=%~1
if "%SALIDA%"=="" set SALIDA=%~dp0
set REF=/r:System.Web.Extensions.dll /r:System.Windows.Forms.dll /r:System.Drawing.dll
"%CSC%" /nologo /optimize+ /warn:4 /target:exe /out:"%SALIDA%\EstudioCmd.exe" %REF% "%~dp0Estudio.cs" "%~dp0Juego.cs" "%~dp0Mod.cs" "%~dp0Pruebas.cs" || exit /b 1
"%CSC%" /nologo /optimize+ /warn:4 /target:winexe /out:"%SALIDA%\Estudio.exe" %REF% "%~dp0Estudio.cs" "%~dp0Juego.cs" "%~dp0Mod.cs" "%~dp0Pruebas.cs" || exit /b 1
echo Listo: %SALIDA%
