@REM ----------------------------------------------------------------------------
@REM Apache Maven Wrapper startup script for Windows
@REM ----------------------------------------------------------------------------

@echo off
setlocal

set DIR=%~dp0
set PROPERTIES_FILE=%DIR%.mvn\wrapper\maven-wrapper.properties

if not exist "%PROPERTIES_FILE%" (
    echo Error: Could not find %PROPERTIES_FILE%
    exit /b 1
)

for /f "tokens=2 delims==" %%a in ('findstr "distributionUrl" "%PROPERTIES_FILE%"') do set MAVEN_URL=%%a

if "%MAVEN_URL%" == "" (
    echo Error: distributionUrl not found in %PROPERTIES_FILE%
    exit /b 1
)

:: Use powershell to download and extract if needed
powershell -Command "$url = '%MAVEN_URL%'; $dir = '%USERPROFILE%\.m2\wrapper\dists'; if (!(Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force }; $zip = Join-Path $dir 'maven.zip'; if (!(Test-Path $zip)) { Invoke-WebRequest -Uri $url -OutFile $zip }; $extracted = Join-Path $dir 'temp_extracted'; if (!(Test-Path $extracted)) { Expand-Archive -Path $zip -DestinationPath $extracted -Force }; $mvnDir = Get-ChildItem $extracted | Select-Object -First 1; $binPath = Join-Path $mvnDir.FullName 'bin\mvn.cmd'; & $binPath %*"

endlocal
