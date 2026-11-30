@echo off
chcp 65001 >nul
cd /d "%~dp0"
title Lanzador Grafico - sistema_horarios_pro (Python 3 + MySQL)

if exist "06_esquema_tablas_ddl.sql" del /f /q "06_esquema_tablas_ddl.sql"
if exist "06_actualizar_tablas_access.sql" del /f /q "06_actualizar_tablas_access.sql"
if exist "sincronizar_binarios.bat" del /f /q "sincronizar_binarios.bat"
if exist "09_gestor_horarios_pandas_numpy.py" del /f /q "09_gestor_horarios_pandas_numpy.py"

if exist "07_diagrama_entidad_relacion.png" if not exist "06_diagrama_entidad_relacion.png" ren "07_diagrama_entidad_relacion.png" "06_diagrama_entidad_relacion.png"
if exist "08_base_datos_access.accdb" if not exist "07_base_datos_access.accdb" ren "08_base_datos_access.accdb" "07_base_datos_access.accdb"
if exist "10_plano_fabrica_zonas.jpg" if not exist "09_plano_fabrica_zonas.jpg" ren "10_plano_fabrica_zonas.jpg" "09_plano_fabrica_zonas.jpg"
if not exist "09_plano_fabrica_zonas.jpg" if exist "C:\Users\theki\.gemini\antigravity\brain\ab06b380-36fe-48c8-a4e0-02e7f658f2f4\.user_uploaded\media_1794839849861_7ab576f4.jpg" copy /Y "C:\Users\theki\.gemini\antigravity\brain\ab06b380-36fe-48c8-a4e0-02e7f658f2f4\.user_uploaded\media_1794839849861_7ab576f4.jpg" "09_plano_fabrica_zonas.jpg" >nul

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 "08_gestor_horarios_pandas_numpy.py"
    goto FIN
)

where python >nul 2>nul
if %errorlevel%==0 (
    python "08_gestor_horarios_pandas_numpy.py"
    goto FIN
)

echo [ERROR] No se encontro Python 3 instalado en el PATH del sistema.
echo Instala Python 3 desde https://www.python.org/downloads/ marcando "Add Python to PATH".

:FIN
if %errorlevel% neq 0 (
    echo.
    echo [AVISO] La aplicacion termino con codigo de error %errorlevel%.
    pause
)
