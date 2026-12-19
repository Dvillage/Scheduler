@echo off
setlocal
for /f "tokens=2 delims=:" %%C in ('chcp') do set "SCHEDULER_CODEPAGE=%%C"
chcp 65001 >nul
pushd "%~dp0"

REM 配布に必要な祝日ファイルを先に確認する
if not exist "setting\syukujitsu.csv" (
    echo setting\syukujitsu.csv がありません。readme.mdを参照してください。
    goto :error
)
if not exist "setting\holiday_coverage.csv" (
    echo setting\holiday_coverage.csv がありません。readme.mdを参照してください。
    goto :error
)
if not exist "setting\workplace_holidays.csv" (
    echo setting\workplace_holidays.csv がありません。readme.mdを参照してください。
    goto :error
)

REM PyInstallerのキャッシュと配布ファイルをプロジェクト内に作成する
set "PYINSTALLER_CONFIG_DIR=%CD%uild\pyinstaller-cache"
python -m PyInstaller script\main.py --onefile --name Scheduler --icon=setting\scheduler.ico
if errorlevel 1 goto :error
if not exist "dist\Scheduler.exe" goto :error

REM 配布用の同梱ファイルをコピーする
if not exist "dist\setting" mkdir "dist\setting"
for %%F in (syukujitsu.csv holiday_coverage.csv workplace_holidays.csv scheduler.ico) do (
    copy /y "setting\%%F" "dist\setting\%%F" >nul
    if errorlevel 1 goto :error
)
copy /y "readme.md" "dist\readme.md" >nul
if errorlevel 1 goto :error

REM 配布する実行ファイルに含まれる第三者コンポーネントのライセンスをコピーする
if not exist "dist\licenses" mkdir "dist\licenses"
copy /y "licenses\*.txt" "dist\licenses\" >nul
if errorlevel 1 goto :error
python -c "from importlib.metadata import distribution; from pathlib import Path; from shutil import copyfile; import sys; out = Path('dist/licenses'); copyfile(Path(sys.base_prefix) / 'LICENSE.txt', out / 'Python-Windows.txt'); package = distribution('PyInstaller'); license_file = next(path for path in package.files if path.name == 'COPYING.txt' and '.dist-info' in path.parts[0]); copyfile(package.locate_file(license_file), out / 'PyInstaller.txt')"
if errorlevel 1 goto :error

echo distフォルダに配布ファイルを作成しました。
popd
pause
if defined SCHEDULER_CODEPAGE chcp %SCHEDULER_CODEPAGE% >nul
exit /b 0

:error
echo 配布ファイルの作成に失敗しました。
popd
pause
if defined SCHEDULER_CODEPAGE chcp %SCHEDULER_CODEPAGE% >nul
exit /b 1
